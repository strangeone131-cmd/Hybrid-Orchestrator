r"""stepwise_child_trial.py - the LEVEL 3 TEST "one branch -> its children", STEP BY STEP: the writer model makes one
small decision per call and code does the bookkeeping, as stepwise_branch_trial does for level 2 (roadmap 39.3: every
node has one shape at every level, so the same steps serve every level below 2; a child marked "split" goes through
them again - leaves end at different depths).

VERSION 1.4.0  (2026-12-19, CR 174)

The test file (data\level_tests\branch_to_children_<name>.json) holds level 2's frozen pin of level 1, the chapter,
and ONE branch copied from a level 2 result (its name, job with the covered requirement texts, checks, uses,
provides, open point), plus the step texts. Every call sends the system text, the design-document block (Shared +
the chapter) and THE BRANCH block first - the same prefix in every call - and the one decision last.

The steps:
    D. DESIGN      only when the branch holds an open point: the model decides it as numbered rules (at most 8), each a
                   rule a test can check. Code numbers them D1, D2 ... and they become requirements of the branch next
                   to level 1's. The ONLY place below level 1 where the model's own words become requirements; the
                   runnable tests at the end (level 1's acceptance) decide whether they work.
    P. PLAN        the children: names and one-sentence jobs.
    A. ASSIGN      one call per requirement (level 1's and D's): which child(ren) build it.
    K. CHECKS      one call per check of the branch: which child's test decides it.
    O. OUT         one call per thing the branch provides to others: which child gives it.
    I. IN          one call per thing the branch takes from outside (not Shared): which child takes it.
    B. CHILD       one call per child: what it uses from a sibling child or a Shared number the branch relies on,
                   and leaf or split. A use that closes a circle is refused and sent back.
  Code: provides of sibling uses; texts and checks copied word for word into the children (each child's job carries
  its requirements' texts); a child with nothing is dropped; after step D the branch block shows the rules (decided);
  the CODE CHECKS: every requirement and every check of the branch lands in a child, every thing the branch provides
  is given by a child and every thing it takes from outside is taken by a child (contracts flow down), names are one
  word, unique, and not the branch's or a level-2 sibling's name (refused already at step P, with a repair try).

Usage (from C:\AI\Orchestrator\code):
    python stepwise_child_trial.py --show-prompt                       the texts of each step; sends nothing
    python stepwise_child_trial.py --writer qwen4-llama-32k --runs 3 --setting think=true --setting think_budget=4096
                                   --setting temperature=0.1
Results: data\level_tests\results\<test>_<profile>_children_<stamp>.json / .md / _prompts.jsonl

CHANGELOG
---------
1.4.0  2026-12-19  (CR 174, backlog A50) no circles: step B refuses a use of a child that already needs this one (directly
                   or through others) and sends it back; step U offers only children the unused child does not need
                   itself (in the chain of 2026-12-18 21:04 it gave WaitFallback to SafeStepPicker, which WaitFallback
                   uses); the code checks refuse any circle left. The step texts are unchanged.
1.3.0  2026-12-18  (CR 168, the user's plan: Claude solves the odd hard puzzle, qwen splits it) the branch of a test
                   may carry "given_rules" (1-8 rule texts, a known method checked elsewhere, e.g. by the C4 referee):
                   step D is skipped, the rules become D1, D2 ... exactly as designed rules do, and THE BRANCH block
                   reads them as "given, not to be changed"; the result marks decisions.design_given. Tests without
                   given_rules run as before. New test branch_to_children_low_letters_v3 (Claude's run 3 method).
1.2.0  2026-12-17  (CR 161, from the content read of the first level 3 runs) a number the model writes in front of
                   a rule ("R1 Order: ...", "1. ...") is taken off (it read "D1 R1 ..."); NEW step U (tests with a
                   "used" text, v2 on): a child that gives to no one after step B is shown to the model, which picks
                   the child that uses what it makes (seed 3's EscapeStep was built for no one); such a child is also
                   refused by the code checks; default test v2.
1.1.0  2026-12-17  (CR 159, from the cold run of the level 3 test) after the design step THE BRANCH block shows the
                   rules with their texts and the open point as decided (1.0.0 left it reading "open" for every later
                   step); step P names the taken names and refuses them at once (a repair try); NEW step I: per thing
                   the branch takes from outside, which child takes it (the uses half of the contract, now checked);
                   step B offers only the Shared numbers the branch relies on and no outside places.
1.0.0  2026-12-17  new (CR 158).
"""

import sys
import json
import re
import time
import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import branch_trial as BT                               # noqa: E402
import stepwise_branch_trial as SW                      # noqa: E402
from local_planner_client import PlannerError           # noqa: E402

TRIAL_VERSION = "1.4.0"
DEFAULT_TEST = "branch_to_children_low_letters_v2"
MAX_RULES = 8
STEP_KEYS = ("branch_block", "design", "plan", "assign", "check", "out", "in", "child", "repair_head")
OPTIONAL_KEYS = ("used",)          # v2 on: step U (a child that gives to no one); absent = skipped (v1)
_RULE_NO = re.compile(r"^\s*(?:rule\s*[RD]?\d+\s*[.):-]?|[RD]\d+\s*[.):-]?|\d+\s*[.):])\s+", re.I)


def clean_rule(rule: str) -> str:
    """Code numbers the rules D1, D2 ...: a number the model wrote in front ('R1 ', '1. ') is taken off."""
    return _RULE_NO.sub("", rule.strip(), count=1).strip()


# ====================================================================================== the test
def load(name: str) -> Dict[str, Any]:
    test = BT.load_test(name)
    for k in ("branch", "steps", "source"):
        if k not in test:
            raise BT.TrialError(f"The level 3 test {name} lacks '{k}'.")
    missing = [k for k in STEP_KEYS if not str(test["steps"].get(k) or "").strip()]
    if missing:
        raise BT.TrialError(f"The level 3 test {name}: 'steps' lacks {', '.join(missing)}.")
    b = test["branch"]
    for k in ("name", "job", "covers", "uses", "provides", "acceptance", "open_point"):
        if k not in b:
            raise BT.TrialError(f"The level 3 test {name}: the branch lacks '{k}'.")
    if len(test["chapters_tested"]) != 1:
        raise BT.TrialError(f"The level 3 test {name} must name exactly one chapter (the branch's).")
    if "given_rules" in b:
        g = b["given_rules"]
        if (not isinstance(g, list) or not 1 <= len(g) <= MAX_RULES
                or not all(isinstance(r, str) and r.strip() for r in g)):
            raise BT.TrialError(f"The level 3 test {name}: the branch's 'given_rules' must be a list of 1 to "
                                f"{MAX_RULES} rule texts.")
    return test


def given_rules(test: Dict[str, Any]) -> List[str]:
    """A known method handed in by the test (checked elsewhere, e.g. by the C4 referee): no design step."""
    return [clean_rule(r) for r in test["branch"].get("given_rules") or []]


def _lines(items, fmt) -> str:
    return "\n".join(fmt(x) for x in items) or "- none"


def branch_block(test: Dict[str, Any], rules: List[str] = (), given: bool = False) -> str:
    """THE BRANCH block; once the design step has run, its open point reads as decided, with the rules' texts.
    given=True: the rules came with the test (a known method), so they read as given, not to be changed."""
    b = test["branch"]
    op = str(b.get("open_point") or "").strip()
    if rules:
        op = (("DECIDED already: a known method, checked by the C4 referee; given, not to be changed. These rules "
               "(they are requirements of the branch):\n") if given else
              "DECIDED in the step before, as these rules (they are requirements of the branch now):\n") \
            + "\n".join(f"- D{i} {r.strip()}" for i, r in enumerate(rules, 1))
    return test["steps"]["branch_block"].format(
        chapter=test["chapters_tested"][0], name=b["name"], job=b["job"],
        checks=_lines(b["acceptance"], lambda a: f"- {a}"),
        uses=_lines(b["uses"], lambda u: f"- {u['what']} (from {u['where']})"),
        provides=_lines(b["provides"], lambda p: f"- {p['what']} (to {p['where']})"),
        open_point=op or "none")


def taken_names(test: Dict[str, Any]) -> List[str]:
    return [test["branch"]["name"]] + list(test.get("level2_siblings") or [])


def shared_used(test: Dict[str, Any]) -> List[str]:
    """The Shared numbers the branch itself relies on (all of them if it lists none)."""
    own = [u["where"] for u in test["branch"]["uses"] if BT._SHARED_NO.match(u["where"])]
    return list(dict.fromkeys(own)) or list(test["level1"]["shared_ids"])


def outside_sources(test: Dict[str, Any]) -> List[str]:
    """The places the branch itself takes things from (its uses), other than Shared numbers."""
    return [w for w in dict.fromkeys(u["where"] for u in test["branch"]["uses"]) if not BT._SHARED_NO.match(w)]


# ====================================================================================== the forms
def form_design() -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": ["rules"], "title": "design",
            "properties": {"rules": {"type": "array", "minItems": 1, "maxItems": MAX_RULES,
                                     "items": {"type": "string", "minLength": 1}}}}


def orphans(kids: List[Dict[str, Any]]) -> List[str]:
    """Children that give nothing to a sibling and nothing to an outside place: built for no one."""
    return [k["name"] for k in kids if not k["provides"]]


def check_children(answer: Dict[str, Any], test: Dict[str, Any], req_ids: List[str]) -> List[str]:
    """The level 3 code checks on the assembled children."""
    b = test["branch"]
    kids = answer["branches"]
    names = [k["name"] for k in kids]
    taken = {b["name"]} | set(test.get("level2_siblings") or [])
    p: List[str] = []
    for n in sorted(set(x for x in names if names.count(x) > 1)):
        p.append(f"two children are named {n!r}")
    for n in names:
        if not BT._NAME.match(n) or BT._CHAPTER_NO.match(n):
            p.append(f"child name {n!r} is not one word of letters and digits (and not a chapter number)")
        elif n in taken:
            p.append(f"child name {n!r} is the branch's own or a level 2 sibling's name")
    left = [r for r in req_ids if not any(r in k["covers"] for k in kids)]
    if left:
        p.append(f"requirements in no child: {', '.join(left)}")
    for a in b["acceptance"]:
        if not any(a in k["acceptance"] for k in kids):
            p.append(f"a check of the branch in no child: {a[:80]}")
    if "used" in test["steps"]:
        for n in orphans(kids):
            p.append(f"child {n} gives to no one (no sibling uses it and it gives nothing outside)")
    for pr in b["provides"]:
        if not any(x["what"] == pr["what"] and x["where"] == pr["where"] for k in kids for x in k["provides"]):
            p.append(f"the branch provides {pr['what']!r} to {pr['where']}, but no child does")
    for u in b["uses"]:
        if not BT._SHARED_NO.match(u["where"]) and not any(
                x["what"] == u["what"] and x["where"] == u["where"] for k in kids for x in k["uses"]):
            p.append(f"the branch takes {u['what'][:60]!r} from {u['where']}, but no child does")
    ring = SW.circles(kids)
    if ring:
        p.append(f"a circle: {', '.join(ring)} need each other (directly or through others)")
    by = {k["name"]: k for k in kids}
    for k in kids:
        for u in k["uses"]:
            src = by.get(u["where"])
            if src is not None and not any(x["where"] == k["name"] for x in src["provides"]):
                p.append(f"{k['name']} uses {u['what']!r} from {src['name']}, which provides nothing to it")
    return p


# ====================================================================================== one run
def run_branch(client, test: Dict[str, Any], seed: int, repairs: int) -> Dict[str, Any]:
    chapter = test["chapters_tested"][0]
    b = test["branch"]
    steps = test["steps"]
    texts = test["_texts"]
    shared = list(test["level1"]["shared_ids"])
    calls: List[Dict[str, Any]] = []
    run: Dict[str, Any] = {"chapter": chapter, "branch": b["name"], "seed": seed, "kind": "refused", "problems": [],
                           "reply": None, "calls": calls, "dropped": [], "decisions": {}}
    head = [branch_block(test)]
    t0 = time.time()
    a = lambda step, text, form, chk=None: SW.ask(client, test, chapter, seed, step, head[0] + "\n\n" + text, form,
                                                  chk, repairs, calls)
    taken = taken_names(test)

    def plan_check(answer) -> List[str]:
        bad = [x["name"] for x in answer.get("branches") or [] if x.get("name") in taken]
        return SW._check_plan(answer) + [f"the name {n!r} is taken (the branch's own or a branch of the step before)"
                                         for n in bad]
    req_ids = list(b["covers"])
    req_text = {r: texts[r] for r in req_ids}
    try:
        op = str(b.get("open_point") or "").strip()
        known = given_rules(test)
        if known:
            for i, r in enumerate(known, 1):
                req_ids.append(f"D{i}")
                req_text[f"D{i}"] = r
            run["decisions"]["design"] = known
            run["decisions"]["design_given"] = True
            head[0] = branch_block(test, known, given=True)
        elif op:
            rules = a("design", steps["design"].format(name=b["name"], open_point=op, max_rules=MAX_RULES),
                      form_design())["rules"]
            rules = [clean_rule(r) for r in rules]
            for i, r in enumerate(rules, 1):
                req_ids.append(f"D{i}")
                req_text[f"D{i}"] = r
            run["decisions"]["design"] = rules
            head[0] = branch_block(test, rules)
        plan = a("plan", steps["plan"].format(name=b["name"], taken=", ".join(taken)), SW.form_plan(), plan_check)
        if plan.get("questions"):
            run.update(kind="questions", reply={"branches": [], "questions": plan["questions"]})
            return run
        plan = plan["branches"]
        names = [k["name"] for k in plan]
        run["decisions"]["plan"] = plan
        covers: Dict[str, List[str]] = {n: [] for n in names}
        for rid in req_ids:
            pick = a(f"assign {rid}", steps["assign"].format(name=b["name"], child_list=SW._branch_list(plan),
                                                             req=f"{rid} {req_text[rid]}"), SW.form_pick(names))
            for n in dict.fromkeys(pick["branches"]):
                covers[n].append(rid)
        run["dropped"] = [n for n in names if not covers[n]]
        plan = [k for k in plan if covers[k["name"]]]
        names = [k["name"] for k in plan]
        covers = {n: covers[n] for n in names}
        cl = SW._branch_list(plan, covers)
        checks: Dict[str, List[str]] = {n: [] for n in names}
        for i, chk in enumerate(b["acceptance"], 1):
            pick = a(f"check {i}", steps["check"].format(name=b["name"], child_list=cl, check=chk),
                     SW.form_pick(names))
            for n in dict.fromkeys(pick["branches"]):
                checks[n].append(chk)
        gives: Dict[str, List[Dict[str, str]]] = {n: [] for n in names}
        for i, pr in enumerate(b["provides"], 1):
            pick = a(f"out {i}", steps["out"].format(name=b["name"], child_list=cl, what=pr["what"], where=pr["where"]),
                     SW.form_pick(names))
            for n in dict.fromkeys(pick["branches"]):
                gives[n].append({"what": pr["what"], "where": pr["where"]})
        takes: Dict[str, List[Dict[str, str]]] = {n: [] for n in names}
        ins = [u for u in b["uses"] if not BT._SHARED_NO.match(u["where"])]
        for i, u in enumerate(ins, 1):
            pick = a(f"in {i}", steps["in"].format(name=b["name"], child_list=cl, what=u["what"], where=u["where"]),
                     SW.form_pick(names))
            for n in dict.fromkeys(pick["branches"]):
                takes[n].append({"what": u["what"], "where": u["where"]})
        shared_ok = shared_used(test)
        uses: Dict[str, List[Dict[str, str]]] = {}
        size: Dict[str, str] = {}
        for k in plan:
            n = k["name"]
            reqs = "\n".join(f"- {r} {req_text[r]}" for r in covers[n])
            ans = a(f"child {n}", steps["child"].format(
                name=b["name"], child_list=cl, child=n, job=k["job"], reqs=reqs, shared=", ".join(shared_ok)),
                SW.form_branch([x for x in names if x != n], shared_ok), SW.no_circle(n, uses))
            seen = {(u["where"], u["what"].strip().lower()) for u in takes[n]}
            uses[n] = list(takes[n])
            for u in ans["uses"]:
                key = (u["where"], u["what"].strip().lower())
                if u["where"] != n and key not in seen:
                    seen.add(key)
                    uses[n].append({"what": u["what"], "where": u["where"]})
            size[n] = ans["size"]
        if "used" in steps:
            given = {u["where"] for m in names for u in uses[m]} | {m for m in names if gives[m]}
            for k in plan:
                n = k["name"]
                able = [x for x in names if x != n and not SW.reaches(uses, n, x)]
                if n in given or not able:           # nobody can take it without a circle: the code checks refuse it
                    continue
                pick = a(f"used {n}", steps["used"].format(name=b["name"], child_list=cl, child=n, job=k["job"]),
                         SW.form_pick(able))
                made = f"what {n} makes: {k['job'].strip()}"
                for m in dict.fromkeys(pick["branches"]):
                    uses[m].append({"what": made, "where": n})
    except SW.StepFailed as e:
        run["problems"] = [f"step {e}"]
        run["seconds"] = round(time.time() - t0, 1)
        return run
    kids = []
    for k in plan:
        n = k["name"]
        provides = [{"what": u["what"], "where": m} for m in names if m != n for u in uses[m] if u["where"] == n]
        job = k["job"].strip() + " It builds, word for word: " + " ".join(f"{r} {req_text[r]}" for r in covers[n])
        acc = checks[n] or [f"{r} holds exactly as written: {req_text[r]}" for r in covers[n]]
        kids.append({"name": n, "job": job, "covers": covers[n], "uses": uses[n], "provides": provides + gives[n],
                     "acceptance": acc, "open_point": "", "size": size[n]})
    reply = {"branches": kids, "questions": []}
    run["reply"], run["requirements"] = reply, req_text
    run["problems"] = check_children(reply, test, req_ids)
    run["kind"] = "refused" if run["problems"] else "branches"
    run["seconds"] = round(time.time() - t0, 1)
    return run


# ====================================================================================== a whole trial
def readable(result: Dict[str, Any]) -> str:
    out = [f"# {result['test']} - {result['profile']} ({result['time']})", "",
           f"The branch: {result['branch']} (chapter {result['chapter']})", ""]
    for r in result["runs"]:
        out.append(f"## Seed {r['seed']}: {r['kind'].upper()}" + (f" - {'; '.join(r['problems'])}" if r["problems"] else ""))
        for i, d in enumerate((r.get("decisions") or {}).get("design") or [], 1):
            out.append(f"- D{i} {d}")
        for k in (r.get("reply") or {}).get("branches") or []:
            out += ["", f"### {k['name']} ({k['size']})", f"Job: {k['job']}",
                    f"Uses: {BT._links(k['uses'])}", f"Provides: {BT._links(k['provides'])}", "Acceptance:"]
            out += [f"- {x}" for x in k["acceptance"]]
        out.append("")
    return "\n".join(out) + "\n"


def run_trial(test, profile, changes, seeds, repairs, transport=None, client=None, say=print):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    part = f"{BT._CH.file_part(profile.name)}_children"
    log = BT.RESULTS_DIR / f"{test['name']}_{part}_{stamp}_prompts.jsonl"
    if client is None:
        client = BT._CH.make_client(profile, log, transport=transport, say=say)
    runs, stopped = [], ""
    for seed in seeds:
        say(f"\n--- branch {test['branch']['name']}, seed {seed}")
        try:
            run = run_branch(client, test, seed, repairs)
        except PlannerError as e:
            stopped = f"{e.kind}: {e.message}"
            break
        runs.append(run)
        say(f"    {run['kind']}: {len(run['calls'])} calls, {run.get('seconds', 0):.0f} s"
            + (f"; {'; '.join(run['problems'])}" if run["problems"] else ""))
    result = {"format": BT.RESULT_FORMAT, "trial_version": f"children {TRIAL_VERSION}", "test": test["name"],
              "test_sha256": test["_sha256"], "level1_sha256": test["level1"]["sha256"],
              "time": datetime.datetime.now().isoformat(timespec="seconds"), "profile": profile.name,
              "model": profile.model, "profile_settings": BT._CH._CT.recorded_settings(profile),
              "settings_set": changes, "chapter": test["chapters_tested"][0], "branch": test["branch"]["name"],
              "seeds": seeds, "repairs": repairs, "runs": runs, "stopped": stopped}
    BT.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = BT.RESULTS_DIR / f"{test['name']}_{part}_{stamp}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    path.with_suffix(".md").write_text(readable(result), encoding="utf-8")
    return result, path


def show_steps(test) -> None:
    b, s = test["branch"], test["steps"]
    print(f"===== SYSTEM\n{test['task']['system'].strip()}\n\n===== EVERY CALL STARTS WITH\nTHE DESIGN DOCUMENT (the "
          f"Shared section and one chapter)\n{BT.chapter_text(test, test['chapters_tested'][0])}\n\n{branch_block(test)}")
    if given_rules(test):
        print("\n===== D DESIGN: skipped, the test gives the rules. EVERY CALL'S BRANCH BLOCK ENDS WITH\nIts open "
              "point: " + branch_block(test, given_rules(test), given=True).split("Its open point: ")[1])
    elif str(b.get("open_point") or "").strip():
        print("\n===== D DESIGN\n" + s["design"].format(name=b["name"], open_point=b["open_point"], max_rules=MAX_RULES))
        print("\n===== AFTER D, EVERY CALL'S BRANCH BLOCK ENDS WITH\nIts open point: " + branch_block(
            test, ["(rule one)", "(rule two)"]).split("Its open point: ")[1])
    print("\n===== P PLAN\n" + s["plan"].format(name=b["name"], taken=", ".join(taken_names(test))))
    plan = [{"name": "ChildOne", "job": "(a job from step P)"}, {"name": "ChildTwo", "job": "(a job)"}]
    print("\n===== A ASSIGN (one call per requirement; the first)\n" + s["assign"].format(
        name=b["name"], child_list=SW._branch_list(plan), req=f"{b['covers'][0]} {test['_texts'][b['covers'][0]]}"))
    cl = SW._branch_list(plan, {"ChildOne": b["covers"][:1], "ChildTwo": b["covers"][1:]})
    print("\n===== K CHECK (one call per check; the first)\n" + s["check"].format(name=b["name"], child_list=cl,
                                                                               check=b["acceptance"][0]))
    if b["provides"]:
        pr = b["provides"][0]
        print("\n===== O OUT (one call per thing provided; the first)\n" + s["out"].format(
            name=b["name"], child_list=cl, what=pr["what"], where=pr["where"]))
    ins = [u for u in b["uses"] if not BT._SHARED_NO.match(u["where"])]
    if ins:
        print("\n===== I IN (one call per thing taken from outside; the first)\n" + s["in"].format(
            name=b["name"], child_list=cl, what=ins[0]["what"], where=ins[0]["where"]))
    print("\n===== B CHILD (one call per child; the first)\n" + s["child"].format(
        name=b["name"], child_list=cl, child="ChildOne", job="(a job)", reqs="- (its requirements, word for word)",
        shared=", ".join(shared_used(test))))
    if "used" in s:
        print("\n===== U USED (only for a child that gives to no one)\n" + s["used"].format(
            name=b["name"], child_list=cl, child="ChildOne", job="(a job)"))


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="The level 3 test, step by step (one branch -> its children).")
    ap.add_argument("--test", default=DEFAULT_TEST)
    ap.add_argument("--writer", default="")
    ap.add_argument("--setting", dest="set_values", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--repairs", type=int, default=SW.DEFAULT_REPAIRS)
    ap.add_argument("--show-prompt", action="store_true")
    args = ap.parse_args(argv[1:] if argv else None)
    print(f"stepwise_child_trial {TRIAL_VERSION} (stepwise_branch_trial {SW.TRIAL_VERSION})")
    try:
        test = load(args.test)
        if args.show_prompt:
            show_steps(test)
            return 0
        if not args.writer.strip():
            print("[STOP] Name the writer: --writer PROFILE (a llamacpp profile).")
            return 1
        if not 1 <= args.runs <= 10 or args.first_seed < 1 or not 0 <= args.repairs <= SW.MAX_REPAIRS:
            print(f"[STOP] --runs must be 1-10, --first-seed at least 1, --repairs 0-{SW.MAX_REPAIRS}.")
            return 1
        profile, changes = BT._CH.pick_profile(args.writer.strip(), args.set_values)
    except BT.TrialError as e:
        print(f"[STOP] {e}")
        return 1
    seeds = list(range(args.first_seed, args.first_seed + args.runs))
    print(f"Writer: {profile.one_line()}\nBranch {test['branch']['name']} of {test['chapters_tested'][0]}; seeds "
          f"{seeds[0]} to {seeds[-1]}; up to {args.repairs} repair(s) per step")
    try:
        result, path = run_trial(test, profile, changes, seeds, args.repairs)
    except (BT.TrialError, PlannerError) as e:
        print(f"[STOP] {e}")
        return 1
    print(f"\nSCORECARD (level 3, step by step)  {result['test']}  writer {result['profile']}")
    for r in result["runs"]:
        print(f"  seed {r['seed']}: {r['kind']:<9} {len((r.get('reply') or {}).get('branches') or [])} children, "
              f"{len(r['calls'])} calls, {r.get('seconds', 0):.0f} s" + (f"  {'; '.join(r['problems'])}" if r["problems"] else ""))
    print(f"\nSaved: {path}\nReadable: {path.with_suffix('.md')}")
    if result["stopped"]:
        print(f"[STOP] The trial stopped: {result['stopped']}.")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BT.TrialError as e:
        print(f"[STOP] {e}")
        sys.exit(1)

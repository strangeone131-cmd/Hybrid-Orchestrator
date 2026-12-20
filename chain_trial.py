r"""chain_trial.py - ONE CLEAN CHAIN RUN from the frozen level 1 document down to leaves (the user, 2026-12-18:
"a full clean run ... so we have a clean point from 1 to 3", backlog A48). It calls the proven trial programs'
own functions and changes none of them:
    level 2   stepwise_branch_trial.run_chapter on the FROZEN test chapter_to_branches_low_letters_stepwise_v6,
              every chapter, one seed
    escalate  a level 2 branch whose open point has a REFEREE (a method file in data\escalation names the chapter and
              the requirements the branch must cover): qwen gets DESIGN_TRIES tries (rules + code, earlier failures
              shown, no hint), each judged by the referee. One passes -> its rules are the branch's given rules.
              All fail -> "ESCALATED": the stored method (Claude's, referee-proven; no live call) is used, after the
              referee has passed its stored code once more. An open point with no referee is designed by qwen in
              level 3's step D, as before, and listed as "designed, not proven".
    level 3+  stepwise_child_trial.run_branch on every branch marked "split", one level 3 test per branch BUILT
              from the level 2 result and the FROZEN template branch_to_children_low_letters_template (written
              into the chain folder, found by its full path); a child marked "split" goes round again, until every
              node is a leaf. A child's design rules (D1 ...) travel down as given rules (renumbered; the map kept).
Everything is written into ONE folder, data\level_tests\results\chain_<stamp>\: chain.json (the tree), chain.md,
pins.json (every fingerprint), escalation.json, level2.json, tests\ (the generated level 3 tests), nodes\ (every
level 3+ run), judgements.json (one empty entry per note to judge) and the prompt logs. Nothing else is written.

THE RESULT is ONE word, decided by check_chain_compliance.verdict on the finished tree (the user, 2026-12-19): NOT CLEAN,
REVIEW (no failure, but notes not judged yet) or CLEAN. chain.json and chain.md hold the word at the END OF THE RUN; after
the notes are judged, check_chain_compliance.py on the folder gives the word that counts.

VERSION 1.1.0  (2026-12-19, CR 174)

STOP RULES: level 1 changed (the test's own check); a level 2 chapter not passed after its repairs (the chain cannot
be clean); a machine problem (Pinky away); the stored method failing the referee. A level 3+ node that is refused,
asks questions, splits into ONE child or goes deeper than MAX_LEVEL is marked and the run goes on with the other
nodes; the chain is then reported NOT CLEAN with the list.

Usage (from C:\AI\Orchestrator\code):
    python chain_trial.py --writer qwen4-llama-32k            the whole chain (about 1.5-2 hours on Pinky)
    python chain_trial.py --writer qwen4-llama-32k --chapter C4   one chapter only (a partial chain, marked so)
Settings: levels 2 and down as all earlier runs (think, cap 4096, temperature 0.1); the design tries as the
2026-12-18 explore runs (think, cap 8192, temperature 1.0, num_predict 4096). All are printed and stored.

CHANGELOG
---------
1.0.0  2026-12-18  new (CR 170).
1.0.1  2026-12-18  the level 2 test is stepwise_v5 (one requirement, one builder; CR 172).
1.1.0  2026-12-19  (CR 174, backlog A51) the whole-tree check runs at the end and gives the one result NOT CLEAN / REVIEW /
                   CLEAN (1.0.1 said CLEAN when every step had passed on its own); judgements.json; exit 2 for REVIEW;
                   the level 2 test is stepwise_v6 (the PARTS step).
"""

import sys
import copy
import json
import time
import datetime
import importlib.util
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import branch_trial as BT                               # noqa: E402
import stepwise_branch_trial as SW                      # noqa: E402
import stepwise_child_trial as CT                       # noqa: E402
import check_chain_compliance as CC                     # noqa: E402
from local_planner_client import PlannerError, _strip_fences   # noqa: E402

CHAIN_VERSION = "1.1.0"
L2_TEST = "chapter_to_branches_low_letters_stepwise_v6"
L3_TEMPLATE = "branch_to_children_low_letters_template"
METHODS_DIR = "data\\escalation"
REFEREE_FILE = "data\\level_tests\\results\\2026-12-17_design_referee_scratchpad\\design_referee_trial.py"
DESIGN_TRIES = 5
KEEP = 6                       # earlier design tries shown in full; older ones by verdict only
MAX_LEVEL = 6
SEED = 1
LEVEL_SETTINGS = ["think=true", "think_budget=4096", "temperature=0.1"]
DESIGN_SETTINGS = ["think=true", "think_budget=8192", "temperature=1.0", "num_predict=4096"]


# ====================================================================================== small helpers
def sha(path: Path) -> str:
    return BT._CH.sha256_bytes(Path(path).read_bytes())


def load_referee(path: Path):
    spec = importlib.util.spec_from_file_location("chain_referee", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_methods(folder: Path) -> List[Dict[str, Any]]:
    out = []
    for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        m = json.loads(p.read_text(encoding="utf-8"))
        a = m.get("applies_to") or {}
        if not (isinstance(m.get("rules"), list) and 1 <= len(m["rules"]) <= CT.MAX_RULES and m.get("code")
                and a.get("chapter") and a.get("covers_all")):
            raise BT.TrialError(f"The method file {p} lacks rules (1-{CT.MAX_RULES}), code or applies_to.")
        m["_path"], m["_sha256"] = p, sha(p)
        out.append(m)
    return out


def method_for(methods: List[Dict[str, Any]], chapter: str, branch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The stored method (and so a referee) for a branch that holds an open point and covers what the method needs."""
    if not str(branch.get("open_point") or "").strip():
        return None
    for m in methods:
        a = m["applies_to"]
        if a["chapter"] == chapter and set(a["covers_all"]) <= set(branch.get("covers") or []):
            return m
    return None


# ====================================================================================== the design tries
def design_tries(client, test, chapter: str, ref, tries: int, say=print) -> Dict[str, Any]:
    """Qwen designs the open point as rules + code, judged by the referee. Returns {passed, rules, tries}."""
    system = test["task"]["system"].strip()
    head = "THE DESIGN DOCUMENT (the Shared section and one chapter)\n" + BT.chapter_text(test, chapter)
    job = ref.JOB.replace("{hint}", "")
    done: List[Dict[str, Any]] = []
    for n in range(1, tries + 1):
        failed = [t for t in done if not t["ok"]]
        past = ""
        if failed:
            lines = [f"Attempt {t['n']}: {t['verdict']}" for t in failed[:-KEEP]]
            for t in failed[-KEEP:]:
                rules = "\n".join(f"   - {r}" for r in t.get("rules") or []) or "   (no rules)"
                lines.append(f"Attempt {t['n']}:\n{rules}\n   REFEREE: {t['verdict']}")
            past = ("\n\nEARLIER ATTEMPTS AT THIS SAME JOB, ALL REFUSED BY THE REFEREE. Do NOT do exactly any of these "
                    "again: find a DIFFERENT method.\n" + "\n".join(lines))
        client.options["seed"] = SEED * 100 + n
        t0 = time.time()
        rec: Dict[str, Any] = {"n": n, "ok": False}
        try:
            r = client.generate(system, head + "\n\n" + job + past, purpose=f"chain design {chapter} try {n}",
                                json_mode=True, form=ref.FORM)
            ans = json.loads(_strip_fences(r.get("text") or ""))
            res = ref.referee(ans["code"])
            rec.update(rules=[CT.clean_rule(x) for x in ans["rules"]], code=ans["code"], ok=bool(res.get("ok")),
                       verdict=(res.get("note") or res.get("summary") or "")[:500], output_tokens=r.get("output_tokens"))
        except PlannerError as e:
            if e.kind in SW.MACHINE_KINDS:
                raise
            rec["verdict"] = f"no usable answer: {e.kind}: {e.message}"[:500]
        except Exception as e:
            rec["verdict"] = f"no usable answer: {str(e)[:300]}"
        rec["seconds"] = round(time.time() - t0)
        done.append(rec)
        say(f"    design try {n} ({rec['seconds']} s): {'PASS' if rec['ok'] else 'FAIL'} - {rec['verdict'][:160]}")
        if rec["ok"]:
            return {"passed": True, "rules": rec["rules"], "tries": done}
    return {"passed": False, "rules": [], "tries": done}


# ====================================================================================== level 3+ tests
def make_node_test(template_raw: Dict[str, Any], l2_test: Dict[str, Any], chapter: str, branch: Dict[str, Any],
                   taken: List[str], given: List[str], source: Dict[str, Any], folder: Path) -> Dict[str, Any]:
    """One level 3+ test for one node, written into the chain folder and loaded by the level 3 program itself."""
    t = copy.deepcopy(template_raw)
    if t["level1"]["sha256"] != l2_test["level1"]["sha256"]:
        raise BT.TrialError("The level 3 template pins another level 1 document than the level 2 test: not one chain.")
    name = f"node_{chapter}_{branch['name']}"
    t.update(name=name, created=datetime.date.today().isoformat(), chapters_tested=[chapter],
             level2_siblings=[x for x in taken if x != branch["name"]], source=source)
    t.pop("template_note", None)
    b = {k: branch[k] for k in ("name", "job", "covers", "uses", "provides", "acceptance", "open_point")}
    if given:
        b["given_rules"] = list(given)
    t["branch"] = b
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    path.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    return CT.load(str(path))


def child_as_branch(child: Dict[str, Any], rule_text: Dict[str, str], texts: Dict[str, str]) -> Tuple[Dict[str, Any], List[str], Dict[str, str]]:
    """A child marked split becomes the next node: its design rules (not level 1 numbers) travel as given rules,
    renumbered D1, D2 ...; returns (branch, given rules, map new id -> parent's id)."""
    covers = [c for c in child["covers"] if c in texts]
    drules = [c for c in child["covers"] if c not in texts]
    given = [rule_text[c] for c in drules]
    if len(given) > CT.MAX_RULES:
        raise BT.TrialError(f"child {child['name']} carries {len(given)} rules, more than {CT.MAX_RULES}.")
    b = dict(child, covers=covers, open_point="")
    return b, given, {f"D{i}": d for i, d in enumerate(drules, 1)}


# ====================================================================================== the chain
def run_chain(writer: str, chapters: List[str] = (), say=print, out_root: Optional[Path] = None,
              level_client=None, design_client=None, referee=None, methods=None) -> Tuple[Dict[str, Any], Path]:
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    base = (out_root or BT.RESULTS_DIR) / f"chain_{stamp}"
    out, n = base, 2
    while out.exists():                       # two runs in the same second never share a folder
        out, n = Path(f"{base}_{n}"), n + 1
    out.mkdir(parents=True, exist_ok=False)
    l2 = BT.load_test(L2_TEST)
    if not str(l2.get("frozen", "")).startswith("FROZEN"):
        raise BT.TrialError(f"{L2_TEST} is not frozen: a clean chain runs on frozen tests only.")
    tpl_path = BT._CH.find_file(L3_TEMPLATE, BT.TESTS_DIR, "test file")
    tpl = json.loads(tpl_path.read_text(encoding="utf-8"))
    if not str(tpl.get("frozen", "")).startswith("FROZEN"):
        raise BT.TrialError(f"{L3_TEMPLATE} is not frozen: a clean chain runs on frozen tests only.")
    texts = l2["_texts"]
    chapters = list(chapters) or list(l2["chapters_tested"])
    ref_path = BT._CH.data_path(REFEREE_FILE)
    ref = referee or load_referee(ref_path)
    methods = load_methods(BT._CH.data_path(METHODS_DIR)) if methods is None else methods
    lp = dp = None
    if level_client is None or design_client is None:
        lp, lch = BT._CH.pick_profile(writer, LEVEL_SETTINGS)
        dp, dch = BT._CH.pick_profile(writer, DESIGN_SETTINGS)
        level_client = level_client or BT._CH.make_client(lp, out / "prompts_levels.jsonl", say=say)
        design_client = design_client or BT._CH.make_client(dp, out / "prompts_design.jsonl", say=say)
    pins = {"chain_trial": CHAIN_VERSION, "stepwise_branch_trial": SW.TRIAL_VERSION,
            "stepwise_child_trial": CT.TRIAL_VERSION,
            "level1": {"file": l2["level1"]["file"], "sha256": l2["level1"]["sha256"]},
            "level2_test": {"name": l2["name"], "sha256": l2["_sha256"], "frozen": l2["frozen"]},
            "level3_template": {"name": L3_TEMPLATE, "sha256": sha(tpl_path)},
            "referee": {"file": REFEREE_FILE, "sha256": sha(ref_path) if ref_path.is_file() else None},
            "methods": [{"file": str(m["_path"]), "sha256": m["_sha256"]} for m in methods] if methods else [],
            "settings": {"levels": LEVEL_SETTINGS, "design": DESIGN_SETTINGS, "seed": SEED, "writer": writer,
                         "design_tries": DESIGN_TRIES, "max_level": MAX_LEVEL, "repairs": SW.DEFAULT_REPAIRS},
            "chapters": chapters, "partial": chapters != list(l2["chapters_tested"])}
    (out / "pins.json").write_text(json.dumps(pins, ensure_ascii=False, indent=1), encoding="utf-8")
    nodes: List[Dict[str, Any]] = []
    escal: List[Dict[str, Any]] = []
    problems: List[str] = []
    l2_runs: List[Dict[str, Any]] = []
    t_start = time.time()

    def save_all(stopped: str = "") -> Dict[str, Any]:
        result = {"chain_version": CHAIN_VERSION, "time": datetime.datetime.now().isoformat(timespec="seconds"),
                  "minutes": round((time.time() - t_start) / 60, 1), "pins": pins, "nodes": nodes,
                  "problems": problems, "stopped": stopped,
                  "verdict": CC.NOT_CLEAN, "why": [], "clean": False,
                  "leaves": sum(1 for n in nodes if n["status"] == "leaf")}
        (out / "chain.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "level2.json").write_text(json.dumps(l2_runs, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "escalation.json").write_text(json.dumps(escal, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            word, why, R = CC.verdict(out)
            CC.write_judgements(out, R.out["NOTE"])
        except Exception as e:                   # the run is saved; a check that breaks off never makes it clean
            word = CC.NOT_CLEAN
            why = CC.run_reasons(result) + [f"the whole-tree check could not run: {type(e).__name__}: {e}"]
        result.update(verdict=word, why=why, clean=word == CC.CLEAN)
        (out / "chain.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "chain.md").write_text(readable(result, escal), encoding="utf-8")
        return result

    def expand(node: Dict[str, Any], branch: Dict[str, Any], given: List[str], rule_map: Dict[str, str],
               taken: List[str], source: Dict[str, Any], level: int) -> None:
        """Level 3 and down for one node marked split; its split children go round again."""
        ch = node["chapter"]
        if level > MAX_LEVEL:
            node["status"] = "too deep"
            problems.append(f"{ch} {node['id']}: still split below level {MAX_LEVEL}")
            return
        say(f"\n=== LEVEL {level}: {ch} {branch['name']}" + (f" ({len(given)} given rules)" if given else ""))
        test = make_node_test(tpl, l2, ch, branch, taken, given, source, out / "tests")
        r = CT.run_branch(level_client, test, SEED, SW.DEFAULT_REPAIRS)
        (out / "nodes").mkdir(exist_ok=True)
        (out / "nodes" / f"{test['name']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1),
                                                            encoding="utf-8")
        node["test"], node["rule_map"] = f"tests\\{test['name']}.json", rule_map
        say(f"    {r['kind']}: {len((r.get('reply') or {}).get('branches') or [])} children, {len(r['calls'])} calls, "
            f"{r.get('seconds', 0):.0f} s" + (f"; {'; '.join(r['problems'])}" if r["problems"] else ""))
        if r["kind"] != "branches":
            node["status"] = r["kind"]
            problems.append(f"{ch} {node['id']} (level {level}): {r['kind']} {r['problems']}")
            return
        kids = r["reply"]["branches"]
        if len(kids) == 1:
            node["status"] = "split into one child"
            problems.append(f"{ch} {node['id']} (level {level}): split into a single child - no progress")
            return
        node["status"] = "split"
        rule_text = dict(r.get("requirements") or {})
        names = taken + [k["name"] for k in kids]
        for k in kids:
            kn = {"id": k["name"], "chapter": ch, "level": level, "parent": node["id"], "status": k["size"],
                  "covers": k["covers"], "uses": k["uses"], "provides": k["provides"], "acceptance": k["acceptance"]}
            nodes.append(kn)
            if k["size"] != "split":
                kn["status"] = "leaf"
                continue
            b2, g2, m2 = child_as_branch(k, rule_text, texts)
            if g2:
                kn["given_rules"], kn["given_by"] = g2, f"the rules of {node['id']}"
            expand(kn, b2, g2, m2, names, {"parent_test": f"tests\\{test['name']}.json", "child": k["name"],
                                           "seed": SEED}, level + 1)

    try:
        # ---------------------------------------------------------------- level 2, every chapter
        for ch in chapters:
            nodes.append({"id": ch, "chapter": ch, "level": 1, "parent": None, "status": "chapter",
                          "covers": list(l2["level1"]["chapter_ids"][ch])})
            say(f"\n=== LEVEL 2: chapter {ch}")
            run = SW.run_chapter(level_client, l2, ch, SEED, SW.DEFAULT_REPAIRS)
            l2_runs.append(run)
            say(f"    {run['kind']}: {len(run['calls'])} calls, {run.get('seconds', 0):.0f} s"
                + (f"; {'; '.join(run['problems'])}" if run["problems"] else ""))
            if run["kind"] != "branches":
                return save_all(f"level 2 chapter {ch}: {run['kind']} {run['problems']}"), out
        # ---------------------------------------------------------------- level 3 and down
        for run in l2_runs:
            ch = run["chapter"]
            branches = run["reply"]["branches"]
            taken = [b["name"] for b in branches]
            for b in branches:
                node = {"id": b["name"], "chapter": ch, "level": 2, "parent": ch, "status": b["size"],
                        "covers": b["covers"], "uses": b["uses"], "provides": b["provides"],
                        "acceptance": b["acceptance"], "open_point": b["open_point"]}
                nodes.append(node)
                if b["size"] != "split":
                    node["status"] = "leaf"
                    continue
                given: List[str] = []
                m = method_for(methods, ch, b)
                if m is not None:
                    say(f"\n=== ESCALATION CHECK: {ch} {b['name']} (open point with a referee; {DESIGN_TRIES} tries)")
                    d = design_tries(design_client, l2, ch, ref, DESIGN_TRIES, say)
                    e = {"chapter": ch, "branch": b["name"], "method_file": str(m["_path"]), "tries": d["tries"]}
                    if d["passed"]:
                        given, e["outcome"] = d["rules"], "qwen passed the referee; its rules are used"
                    else:
                        guard = ref.referee(m["code"])
                        e["guard"] = guard
                        if not guard.get("ok"):
                            escal.append(e)
                            return save_all(f"the stored method {m['_path']} FAILED the referee: {guard}"), out
                        given, e["outcome"] = list(m["rules"]), "ESCALATED: the stored method is used (referee passed it again)"
                    escal.append(e)
                    node["given_rules"] = given
                    node["given_by"] = "qwen (referee passed)" if d["passed"] else "stored method (escalated)"
                    say(f"    -> {e['outcome']}")
                elif str(b.get("open_point") or "").strip():
                    node["open_point_note"] = "designed by qwen at step D, NOT proven (no referee)"
                source = {"level2": "level2.json", "chapter": ch, "branch": b["name"], "seed": SEED}
                expand(node, b, given, {}, taken, source, 3)
        return save_all(), out
    except PlannerError as e:
        return save_all(f"machine problem: {e.kind}: {e.message}"), out


def readable(result: Dict[str, Any], escal: List[Dict[str, Any]]) -> str:
    p = result["pins"]
    lines = [f"# Chain run {result['time']} ({result['minutes']} min) - "
             + f"{result['verdict']} at the end of the run", "",
             f"- level 1: {p['level1']['file']} ({p['level1']['sha256'][:12]}...)",
             f"- level 2 test: {p['level2_test']['name']} ({p['level2_test']['sha256'][:12]}...), frozen",
             f"- level 3 template: {p['level3_template']['name']} ({p['level3_template']['sha256'][:12]}...)",
             f"- chapters: {', '.join(p['chapters'])}" + (" (PARTIAL)" if p["partial"] else ""),
             f"- leaves: {result['leaves']}", ""]
    if result["stopped"]:
        lines += [f"**STOPPED:** {result['stopped']}", ""]
    if result["problems"]:
        lines += ["## Problems"] + [f"- {x}" for x in result["problems"]] + [""]
    if result["why"]:
        lines += [f"## Why {result['verdict']}"] + [f"- {x}" for x in result["why"]] + [""]
    if result["verdict"] == CC.REVIEW:
        lines += [f"Fill in {CC.JUDGEMENTS}, then run check_chain_compliance.py on this folder: its result counts.", ""]
    lines.append("## Escalation")
    for e in escal:
        ok = sum(1 for t in e["tries"] if t["ok"])
        lines.append(f"- {e['chapter']} {e['branch']}: {len(e['tries'])} tries, {ok} passed -> {e.get('outcome', '?')}")
    if not escal:
        lines.append("- none")
    lines += ["", "## The tree"]
    for n in result["nodes"]:
        ind = "  " * (n["level"] - 1)
        extra = f" (given rules: {n['given_by']})" if n.get("given_by") else ""
        extra += f" [{n['open_point_note']}]" if n.get("open_point_note") else ""
        lines.append(f"{ind}- L{n['level']} {n['id']}: {n['status']}{extra} - covers {', '.join(n.get('covers') or []) or '-'}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="One clean chain run: frozen level 1 down to leaves.")
    ap.add_argument("--writer", default="")
    ap.add_argument("--chapter", dest="chapters", action="append", default=[], metavar="C4")
    args = ap.parse_args(argv[1:] if argv else None)
    print(f"chain_trial {CHAIN_VERSION} (stepwise_branch_trial {SW.TRIAL_VERSION}, stepwise_child_trial "
          f"{CT.TRIAL_VERSION})")
    if not args.writer.strip():
        print("[STOP] Name the writer: --writer PROFILE (a llamacpp profile).")
        return 1
    try:
        result, out = run_chain(args.writer.strip(), args.chapters)
    except (BT.TrialError, PlannerError) as e:
        print(f"[STOP] {e}")
        return 1
    print(f"\nCHAIN {result['verdict']}: {result['leaves']} leaves, {len(result['nodes'])} "
          f"nodes, {result['minutes']} min")
    for x in result["why"]:
        print(f"  {x}")
    if result["stopped"]:
        print(f"[STOP] {result['stopped']}")
    if result["verdict"] == CC.REVIEW:
        print(f"Judge the notes in {out / CC.JUDGEMENTS}, then: python check_chain_compliance.py {out.name}")
    print(f"Folder: {out}\nReadable: {out / 'chain.md'}")
    return {CC.CLEAN: 0, CC.NOT_CLEAN: 1, CC.REVIEW: 2}[result["verdict"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv))

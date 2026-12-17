r"""branch_trial.py - the LEVEL 2 TEST "one chapter -> branches": a writer model splits ONE chapter of the frozen level 1
document into branches; code checks every reply; Claude judges what code cannot (roadmap 40, LEVEL 1 BY CLAUDE).

VERSION 1.1.0  (2026-12-12, CR 140)

What it does
  The test is DATA, frozen before any run (data\level_tests\<name>.json): the level 1 document (pinned by its SHA-256
  and its requirement numbers), the task texts, the answer form, the reference branches and the criteria. This
  program only RUNS it and checks what code can check:
    1. It reads the test and REFUSES to run when the level 1 document's SHA-256 differs from the frozen one, or when
       its sections (S, C1, C2 ...) hold other requirement numbers than the frozen ones (a change = a new version).
    2. Per chapter it sends the writer: the system text; then the task, the Shared section and that ONE chapter
       (every source tag such as [R4.4, Q9] removed by code; the header lines above Shared are never sent), and the
       closing line with the chapter's number and its first and last requirement. Through Pinky's llama.cpp door
       (the card check and the one-model rule as in every trial); the reply must fit the answer form.
    3. CODE CHECKS every reply. Refused (a failed run): not the form; both or neither of "branches" and "questions"
       filled; a requirement number not the chapter's own; two branches with one name; a name that is not one word
       of letters and digits, or looks like a chapter (C1) or a Shared number; a "where" that points nowhere (uses:
       a branch of this chapter, S.1 ..., another chapter; provides: a branch of this chapter or another chapter) or
       at the branch itself. Then the pass checks B1 (every requirement covered), B2 (every chapter of the test's
       chapter_links appears in a uses or provides) and B3 (a branch that uses something from a sibling X: X
       provides something to it). A reply with questions is kept as "questions": there is no question round (the
       user, 2026-12-12 21:15) - Claude judges whether level 1 really leaves a gap.
    4. It saves every run (reply, code checks, time, tokens, thinking length) to data\level_tests\results\, and a
       readable .md beside it: each branch with the TEXT of the requirements it covers (copied by code), its uses,
       provides, acceptance, open point (when the test's form has one) and size. B4-B9 are judged by Claude from these, against the frozen criteria.
  It writes nothing else: no tree, no database, no code.

Usage (from C:\AI\Orchestrator\code):
    python branch_trial.py --list                                   the test, its chapters and checks; sends nothing
    python branch_trial.py --writer PROFILE --chapter C4 --show-prompt   the exact texts sent; sends nothing
    python branch_trial.py --writer qwen36-llama-plan-64k --runs 1 --setting temperature=0.1 --setting think=true
                           --setting think_budget=2048              every chapter of the test, seed 1
    python branch_trial.py --writer PROFILE --chapter C4 --chapter C1 --runs 3 --first-seed 4
    python branch_trial.py --test NAME ...                          another test file in data\level_tests\

CHANGELOG
---------
1.1.0  2026-12-12  (CR 140) the readable .md shows a branch's open point; default test v2 (after the cold run, R57).
1.0.0  2026-12-12  new (CR 138): the level 2 test (backlog A36; the user's design, 2026-12-12 20:03-21:23).
"""

import re
import sys
import copy
import json
import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import chapter_trial as _CH                            # noqa: E402   (test files, profiles, the client, saving)
from engine import schemas                             # noqa: E402
from local_planner_client import PlannerError, _strip_fences   # noqa: E402
from tree.planner import MACHINE_KINDS                 # noqa: E402

TRIAL_VERSION = "1.1.0"
TEST_FORMAT = 1
RESULT_FORMAT = "orchestrator branch trial result 1"
TESTS_DIR = _CH.TESTS_DIR
RESULTS_DIR = _CH.RESULTS_DIR
DEFAULT_TEST = "chapter_to_branches_low_letters_v2"
TEST_KEYS = ("format", "name", "level1", "chapters_tested", "task", "answer_form", "reference_branches", "criteria")
TrialError = _CH.TrialError

_TAG_ITEM = r"(?:R\d+\.\d+(?:-R\d+\.\d+)?|Q\d+|P|C\d+\.\d+)"
_TAG = re.compile(r"[ \t]*\[\s*" + _TAG_ITEM + r"(?:\s*,\s*" + _TAG_ITEM + r")*\s*\]")
_REQ = re.compile(r"^((?:S|C\d+)\.\d+) ")
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")
_SHARED_NO = re.compile(r"^S\.\d+$")
_CHAPTER_NO = re.compile(r"^C\d+$")


# ====================================================================================== the level 1 document
def strip_tags(text: str) -> str:
    """Every source tag ([R4.4, Q9], [P], [R1.1-R1.6], [C3.1]) taken out; other brackets stay."""
    return _TAG.sub("", text)


def sections(text: str) -> Tuple[str, Dict[str, str]]:
    """(header, {'S': text, 'C1': text, ...}) - each section from its '## ' line to the next one."""
    parts = re.split(r"(?m)^(?=## )", text)
    header, out = parts[0], {}
    for p in parts[1:]:
        key = p[3:].split(None, 1)[0] if len(p) > 3 else ""
        if key in out:
            raise TrialError(f"The level 1 document has two sections '## {key}'.")
        out[key] = p.rstrip() + "\n"
    return header, out


def requirements(section: str) -> Dict[str, str]:
    """{'C4.3': 'The targets ...'} - a requirement is its numbered line plus its indented follow-on lines."""
    out: Dict[str, str] = {}
    cur = None
    for line in section.splitlines():
        m = _REQ.match(line)
        if m:
            cur = m.group(1)
            out[cur] = line[len(cur):].strip()
        elif cur and line.startswith((" ", "\t")) and line.strip():
            out[cur] += " " + line.strip()
        else:
            cur = None
    return {k: strip_tags(v).strip() for k, v in out.items()}


def load_test(name: str) -> Dict[str, Any]:
    path = _CH.find_file(name, TESTS_DIR, "test file")
    raw = path.read_bytes()
    try:
        test = json.loads(raw.decode("utf-8"))
    except ValueError as e:
        raise TrialError(f"The test file {path} is not valid JSON: {e}")
    if not isinstance(test, dict):
        raise TrialError(f"The test file {path} must hold one JSON object.")
    missing = [k for k in TEST_KEYS if k not in test]
    if missing:
        raise TrialError(f"The test file {path} lacks: {', '.join(missing)}.")
    if test["format"] != TEST_FORMAT:
        raise TrialError(f"The test file {path} has format {test['format']!r}; this program reads format {TEST_FORMAT}.")
    task = test["task"]
    if not isinstance(task, dict) or not all(isinstance(task.get(k), str) and task[k].strip()
                                             for k in ("system", "task", "closing")):
        raise TrialError(f"The test file {path}: 'task' must hold the texts system, task and closing.")
    l1 = test["level1"]
    if not isinstance(l1, dict) or not all(k in l1 for k in ("file", "sha256", "shared_ids", "chapter_ids")):
        raise TrialError(f"The test file {path}: 'level1' must hold file, sha256, shared_ids and chapter_ids.")
    l1_path = _CH.data_path(l1["file"])
    if not l1_path.is_file():
        raise TrialError(f"The level 1 document {l1_path} (named in the test) is missing.")
    l1_bytes = l1_path.read_bytes()
    if _CH.sha256_bytes(l1_bytes) != l1["sha256"]:
        raise TrialError(f"The level 1 document {l1_path} is NOT the one this test was frozen with (SHA-256 "
                         f"{_CH.sha256_bytes(l1_bytes)[:12]}..., the test has {str(l1['sha256'])[:12]}...). A changed "
                         "document is a new test version: every model runs again on it.")
    _, secs = sections(l1_bytes.decode("utf-8"))
    found = {k: list(requirements(v)) for k, v in secs.items()}
    if found.get("S") != list(l1["shared_ids"]):
        raise TrialError(f"The level 1 document's Shared section holds other numbers than the frozen ones "
                         f"({found.get('S')} against {l1['shared_ids']}): make the test again as a new version.")
    for ch, ids in l1["chapter_ids"].items():
        if found.get(ch) != list(ids):
            raise TrialError(f"The level 1 document's chapter {ch} holds other numbers than the frozen ones "
                             f"({found.get(ch)} against {ids}): make the test again as a new version.")
    bad = [c for c in test["chapters_tested"] if c not in l1["chapter_ids"]]
    if bad:
        raise TrialError(f"The test names chapters that level 1 does not have: {', '.join(bad)}.")
    form = test["answer_form"]
    if not isinstance(form, dict) or form.get("type") != "object":
        raise TrialError(f"The test file {path}: 'answer_form' must be a JSON form of an object.")
    test["_path"], test["_sha256"], test["_sections"] = path, _CH.sha256_bytes(raw), secs
    test["_texts"] = {k: v for s in secs.values() for k, v in requirements(s).items()}
    return test


def describe_test(test: Dict[str, Any], say=print) -> None:
    l1 = test["level1"]
    say(f"TEST {test['name']} ({test['_path'].name}, SHA-256 {test['_sha256'][:12]}...): {test.get('level', '')}")
    say(f"  level 1 document {l1['file']} (SHA-256 {l1['sha256'][:12]}..., checked): Shared "
        f"{l1['shared_ids'][0]} ... {l1['shared_ids'][-1]}; chapters " + ", ".join(
            f"{c} ({ids[0]}-{ids[-1]})" for c, ids in l1["chapter_ids"].items()))
    say(f"  chapters tested: {', '.join(test['chapters_tested'])}; one call per chapter and seed")
    say("  code checks every reply (refusals, B1-B3); B4-B9 are judged by Claude from the saved replies (the "
        "reference branches are NOT sent to the model); no question round")


# ====================================================================================== the texts sent
def chapter_text(test: Dict[str, Any], chapter: str) -> str:
    secs = test["_sections"]
    return strip_tags(secs["S"]).rstrip() + "\n\n" + strip_tags(secs[chapter]).rstrip()


def build_prompt(test: Dict[str, Any], chapter: str) -> Tuple[str, str]:
    t = test["task"]
    ids = test["level1"]["chapter_ids"][chapter]
    closing = t["closing"].format(chapter=chapter, first=ids[0], last=ids[-1])
    prompt = "\n\n".join([t["task"].strip(), "THE DESIGN DOCUMENT (the Shared section and one chapter)\n"
                          + chapter_text(test, chapter), closing.strip()])
    return t["system"].strip(), prompt


def answer_form(test: Dict[str, Any], chapter: str) -> Dict[str, Any]:
    """The test's form with the chapter's own requirement numbers in every enum that holds the placeholder."""
    ids = list(test["level1"]["chapter_ids"][chapter])

    def fill(node):
        if isinstance(node, dict):
            if isinstance(node.get("enum"), list) and any(str(x).startswith("REF") for x in node["enum"]):
                node["enum"] = list(ids)
            for v in node.values():
                fill(v)
        elif isinstance(node, list):
            for v in node:
                fill(v)
    form = copy.deepcopy(test["answer_form"])
    fill(form)
    form.setdefault("title", "branches_answer")
    return form


# ====================================================================================== the code checks
def check_reply(answer: Any, test: Dict[str, Any], chapter: str) -> Tuple[str, List[str]]:
    """('branches' | 'questions' | 'refused', problems). 'refused' = a failed run; B1-B3 failures are 'refused' too."""
    problems = schemas.validate(answer, answer_form(test, chapter), "reply")
    if problems:
        return "refused", problems
    l1 = test["level1"]
    own = list(l1["chapter_ids"][chapter])
    others = [c for c in l1["chapter_ids"] if c != chapter]
    shared = set(l1["shared_ids"])
    branches = answer.get("branches") or []
    questions = answer.get("questions") or []
    if branches and questions:
        return "refused", ["both 'branches' and 'questions' are filled (exactly one may be)"]
    if not branches and not questions:
        return "refused", ["both 'branches' and 'questions' are empty (exactly one must be filled)"]
    if questions:
        return "questions", []
    names = [str(b.get("name") or "") for b in branches]
    for n in sorted(set(x for x in names if names.count(x) > 1)):
        problems.append(f"two branches are named {n!r}")
    for n in names:
        if not _NAME.match(n):
            problems.append(f"branch name {n!r} is not one word of letters and digits")
        elif _CHAPTER_NO.match(n):
            problems.append(f"branch name {n!r} looks like a chapter number")
    for b in branches:
        n = b.get("name")
        bad = [r for r in b.get("covers") or [] if r not in own]
        if bad:
            problems.append(f"{n}: covers requirements that are not this chapter's: {', '.join(bad)}")
        for kind in ("uses", "provides"):
            for link in b.get(kind) or []:
                w = str(link.get("where") or "").strip()
                ok = (w in names or w in others or (kind == "uses" and w in shared))
                if w == n:
                    problems.append(f"{n}: {kind} points at itself")
                elif not ok:
                    allowed = ("a branch of this chapter, a Shared number or another chapter" if kind == "uses"
                               else "a branch of this chapter or another chapter")
                    problems.append(f"{n}: {kind} 'where' = {w!r} is not {allowed}")
    if problems:
        return "refused", problems
    covered = {r for b in branches for r in b.get("covers") or []}
    left = [r for r in own if r not in covered]
    if left:
        problems.append(f"B1: requirements in no branch: {', '.join(left)}")
    linked = {str(l.get("where")) for b in branches for k in ("uses", "provides") for l in b.get(k) or []}
    missing = [c for c in (l1.get("chapter_links") or {}).get(chapter, []) if c not in linked]
    if missing:
        problems.append(f"B2: chapters level 1 links to that no branch names: {', '.join(missing)}")
    by_name = {b["name"]: b for b in branches}
    for b in branches:
        for link in b.get("uses") or []:
            src = by_name.get(str(link.get("where")))
            if src is not None and not any(str(p.get("where")) == b["name"] for p in src.get("provides") or []):
                problems.append(f"B3: {b['name']} uses {link.get('what')!r} from {src['name']}, but {src['name']} "
                                f"provides nothing to {b['name']}")
    return ("refused" if problems else "branches"), problems


# ====================================================================================== one run, a whole trial
def run_one(client, test: Dict[str, Any], chapter: str, seed: int) -> Dict[str, Any]:
    system, prompt = build_prompt(test, chapter)
    client.options["seed"] = seed
    run: Dict[str, Any] = {"chapter": chapter, "seed": seed, "kind": "refused", "problems": [], "reply": None,
                           "error": "", "cut_off": False}
    try:
        out = client.generate(system, prompt, purpose=f"branches {chapter} seed {seed}", json_mode=True,
                              form=answer_form(test, chapter))
    except PlannerError as e:
        if e.kind in MACHINE_KINDS:
            raise
        run.update(error=f"{e.kind}: {e.message}", cut_off=e.kind in _CH.CUT_KINDS,
                   problems=[f"no usable reply ({e.kind}): {e.message}"])
        return run
    run.update(seconds=out.get("seconds"), prompt_tokens=out.get("prompt_tokens"),
               output_tokens=out.get("output_tokens"), thinking_chars=len(out.get("thinking") or ""),
               finish_reason=out.get("finish_reason"))
    text = _strip_fences(out.get("text") or "")
    try:
        answer = json.loads(text)
    except ValueError as e:
        run["problems"] = [f"the reply is not valid JSON ({e}); start: {text[:200]!r}"]
        run["reply_text"] = text
        return run
    run["reply"] = answer
    run["kind"], run["problems"] = check_reply(answer, test, chapter)
    return run


def run_trial(test: Dict[str, Any], profile, changes: Dict[str, Any], chapters: List[str], seeds: List[int],
              transport=None, say=print) -> Tuple[Dict[str, Any], Path]:
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    log = RESULTS_DIR / f"{test['name']}_{_CH.file_part(profile.name)}_{stamp}_prompts.jsonl"
    client = _CH.make_client(profile, log, transport=transport, say=say)
    runs: List[Dict[str, Any]] = []
    stopped = ""
    for chapter in chapters:
        for seed in seeds:
            say(f"\n--- chapter {chapter}, seed {seed}")
            try:
                run = run_one(client, test, chapter, seed)
            except PlannerError as e:
                stopped = f"{e.kind}: {e.message}"
                break
            runs.append(run)
            if run["kind"] == "refused":
                say(f"    FAILED RUN (code check): {'; '.join(run['problems'])}")
            elif run["kind"] == "questions":
                say(f"    {len(run['reply']['questions'])} question(s): Claude judges them (no question round)")
            else:
                say(f"    {len(run['reply']['branches'])} branches; code checks passed (B4-B9 to be judged by Claude)")
        if stopped:
            break
    result = {"format": RESULT_FORMAT, "trial_version": TRIAL_VERSION, "test": test["name"],
              "test_sha256": test["_sha256"], "level1_sha256": test["level1"]["sha256"],
              "time": datetime.datetime.now().isoformat(timespec="seconds"), "profile": profile.name,
              "profile_base": profile.name.split("+")[0], "model": profile.model,
              "profile_settings": _CH._CT.recorded_settings(profile), "settings_set": changes,
              "chapters": chapters, "seeds": seeds, "runs": runs, "stopped": stopped, "judged": None,
              "texts": test["_texts"]}
    return result, save(result, stamp)


# ====================================================================================== saving and the scorecard
def save(result: Dict[str, Any], stamp: str) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    base = f"{result['test']}_{_CH.file_part(result['profile'])}_{stamp}"
    path = RESULTS_DIR / f"{base}.json"
    n = 2
    while path.exists():
        path = RESULTS_DIR / f"{base}_{n}.json"
        n += 1
    result["_file"] = path.name
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    path.with_suffix(".md").write_text(readable(result), encoding="utf-8")
    return path


def _links(items) -> str:
    return "; ".join(f"{l.get('what', '')} ({l.get('where', '')})" for l in items or []) or "-"


def readable(result: Dict[str, Any]) -> str:
    texts = result["texts"]
    out = [f"# {result['test']} - {result['profile']} ({result['time']})", "",
           f"Model {result['model']}; settings {json.dumps(result['profile_settings'], ensure_ascii=False)}", ""]
    for run in result["runs"]:
        out.append(f"## Chapter {run['chapter']}, seed {run['seed']}: {run['kind'].upper()}")
        if run["problems"]:
            out.append("Code check: FAILED - " + "; ".join(run["problems"]))
        reply = run.get("reply") or {}
        for i, q in enumerate(reply.get("questions") or [], 1):
            out.append(f"- Q{i} ({', '.join(q.get('requirements') or [])}): {q.get('question', '')}")
        for b in reply.get("branches") or []:
            out += ["", f"### {b.get('name', '')} ({b.get('size', '')})", f"Job: {b.get('job', '')}", "Covers:"]
            out += [f"- {r}  {texts.get(r, '(no such requirement)')}" for r in b.get("covers") or []]
            out += [f"Uses: {_links(b.get('uses'))}", f"Provides: {_links(b.get('provides'))}", "Acceptance:"]
            out += [f"- {a}" for a in b.get("acceptance") or []]
            if str(b.get("open_point") or "").strip():
                out.append(f"Open point: {b['open_point']}")
        out.append("")
    return "\n".join(out) + "\n"


def print_scorecard(result: Dict[str, Any], say=print) -> None:
    say(f"\nSCORECARD  {result['test']}  writer {result['profile']}")
    for run in result["runs"]:
        took = f"{run['seconds']:.0f} s" if isinstance(run.get("seconds"), (int, float)) else "-"
        reply = run.get("reply") or {}
        info = (f"{len(reply.get('branches') or [])} branches" if run["kind"] == "branches" else
                f"{len(reply.get('questions') or [])} question(s)" if run["kind"] == "questions" else
                "FAILED: " + "; ".join(run["problems"]))
        say(f"  {run['chapter']} seed {run['seed']}: {run['kind']:<9} {info}  ({took}, thinking "
            f"{run.get('thinking_chars', 0)} chars)")
    n = len(result["runs"])
    ok = sum(1 for r in result["runs"] if r["kind"] == "branches")
    asked = sum(1 for r in result["runs"] if r["kind"] == "questions")
    say(f"  code checks: {ok} of {n} run(s) passed B1-B3; {asked} asked questions; {n - ok - asked} failed")
    say("  B4-B9 (nothing lost or added, contracts, acceptance, open points, no children) and any questions are "
        "judged by Claude from the saved replies - this scorecard does NOT give the pass or fail of a run.")
    if result["stopped"]:
        say(f"  The trial STOPPED early: {result['stopped']}")


# ====================================================================================== main
def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="The level 2 test: one chapter -> branches.")
    ap.add_argument("--test", default=DEFAULT_TEST, help=f"the test file in data\\level_tests\\ (default {DEFAULT_TEST})")
    ap.add_argument("--writer", default="", help="the writer's llamacpp profile")
    ap.add_argument("--chapter", dest="chapters", action="append", default=[], metavar="C4",
                    help="a chapter to run (repeat for more); default: every chapter the test names")
    ap.add_argument("--setting", dest="set_values", action="append", default=[], metavar="KEY=VALUE",
                    help="change one setting of the writer profile for this run only (as checker_trial)")
    ap.add_argument("--runs", type=int, default=3, help="runs per chapter (seeds first-seed ...), default 3")
    ap.add_argument("--first-seed", type=int, default=1, help="the first seed (4 for the second set of 3)")
    ap.add_argument("--list", action="store_true", help="show the test and its chapters; send nothing")
    ap.add_argument("--show-prompt", action="store_true", help="show the exact texts for each chapter; send nothing")
    args = ap.parse_args(argv[1:] if argv else None)
    print(f"branch_trial {TRIAL_VERSION}")
    try:
        test = load_test(args.test)
        describe_test(test)
        chapters = args.chapters or list(test["chapters_tested"])
        bad = [c for c in chapters if c not in test["level1"]["chapter_ids"]]
        if bad:
            print(f"[STOP] No such chapter in level 1: {', '.join(bad)}.")
            return 1
        if args.list:
            for c in chapters:
                print(f"\n{c}: " + ", ".join(test["level1"]["chapter_ids"][c]))
            return 0
        if not args.writer.strip():
            print("[STOP] Name the writer: --writer PROFILE (a llamacpp profile).")
            return 1
        if not 1 <= args.runs <= 10 or args.first_seed < 1:
            print("[STOP] --runs must be from 1 to 10 and --first-seed at least 1.")
            return 1
        profile, changes = _CH.pick_profile(args.writer.strip(), args.set_values)
        if args.show_prompt:
            for c in chapters:
                system, prompt = build_prompt(test, c)
                print(f"\n===== CHAPTER {c}\nSYSTEM:\n{system}\n\nPROMPT:\n{prompt}\n\nANSWER FORM:\n"
                      f"{json.dumps(answer_form(test, c), indent=1)}")
            return 0
    except TrialError as e:
        print(f"[STOP] {e}")
        return 1
    print(f"Writer: {profile.one_line()}")
    if changes:
        print("Settings changed for THIS run only (--setting; the list is not changed): "
              + ", ".join(f"{k}={str(v).lower() if isinstance(v, bool) or v is None else v}" for k, v in changes.items()))
    seeds = list(range(args.first_seed, args.first_seed + args.runs))
    print(f"Chapters {', '.join(chapters)}; {len(seeds)} run(s) each, seeds {seeds[0]} to {seeds[-1]}")
    try:
        result, path = run_trial(test, profile, changes, chapters, seeds)
    except (TrialError, PlannerError) as e:
        print(f"[STOP] {e}")
        return 1
    print_scorecard(result)
    print(f"\nSaved: {path}")
    print(f"Readable: {path.with_suffix('.md')}")
    if result["stopped"]:
        print(f"[STOP] The trial stopped: {result['stopped']}. Fix the cause and run it again.")
        return 1
    return 0


def _main(argv=None) -> int:
    try:
        return main(argv)
    except TrialError as e:
        print(f"[STOP] {e}")
        return 1


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("branch_trial", _main))

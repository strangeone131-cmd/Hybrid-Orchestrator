r"""chapter_trial.py - the LEVEL TEST "design document -> chapters": a writer model groups the design document's numbered
rules into chapters; code checks every reply; Claude judges what code cannot (roadmap 40 step 2, CR 126).

VERSION 1.0.0  (2026-12-12, CR 126)

What it does
  The test itself is DATA, frozen before any run (data\level_tests\<name>.json, CR 125): the design document (pinned by
  its SHA-256), the task text, the answer form, the reference chapters, the answer key and the pass criteria. This
  program only RUNS it and checks what code can check:
    1. It reads the test file and REFUSES to run when the design document's SHA-256 differs from the one frozen in the
       test, or when tree/rules.py cuts the document into other rule numbers than the frozen ones (a changed document
       or cutter would make the scores incomparable: the user, 2026-12-12 - a change is a new test version).
    2. It sends the writer model the role text, the task text and the numbered rules, exactly as frozen, once per run
       (seeds 1, 2, 3 ...), through Pinky's llama.cpp door (the card check and the one-model rule as in every trial).
       The reply must fit the answer form (llama.cpp is given the form).
    3. CODE CHECKS every reply: exactly one of "questions" and "chapters" is filled; only real rule numbers; every
       rule is in at least one chapter; no empty chapter; every question names a rule. A reply that breaks any of
       them, does not fit the form, or is cut off counts as a FAILED run (the user's criteria C1, C2).
    4. It saves every run (the reply, the code check, time, tokens, thinking length) to data\level_tests\results\, and
       a readable .md beside it: every chapter with its rules' TEXT copied by code (the model only gave numbers), and
       every question with its rule numbers. Criteria C3-C5 (one clear job per chapter, nothing invented, the trap
       question) are NOT judged here: Claude judges them from the .md and the reply, against the frozen criteria.
  THE QUESTION ROUND (the user, 2026-12-12): a run that asks questions stops there. Claude answers each question from
  the frozen answer key (the same answer to every model; a question the key does not cover goes to the user), in an
  ANSWERS FILE written through a CR (data\level_tests\answers\). --continue then sends those runs again with the
  answers under the document, and the round-2 addition after the task. At most the test's question_rounds_max rounds
  of questions; after that a reply with questions is a failed run.
  It writes nothing else: no tree, no database, no code.

Usage (from C:\AI\Orchestrator\code):
    python chapter_trial.py --list                                 the test, its rules and its checks; sends nothing
    python chapter_trial.py --writer PROFILE --show-prompt         the exact texts a writer receives; sends nothing
    python chapter_trial.py --writer qwen4-llama-32k               round 1, 3 runs (seeds 1-3) with that profile
    python chapter_trial.py --writer qwen4-llama-32k --setting temperature=0.1 --setting think=true
                            --setting think_budget=2048            settings changed for THIS run only (as checker_trial)
    python chapter_trial.py --writer qwen4-llama-32k --runs 3 --first-seed 4
                                                                   the second set of 3 runs (seeds 4-6)
    python chapter_trial.py --continue RESULT_FILE --answers ANSWERS_FILE
                                                                   the next round for the runs of RESULT_FILE that asked
                                                                   questions (same profile and settings, same seeds)
    python chapter_trial.py --test NAME ...                        another test file in data\level_tests\

CHANGELOG
---------
1.0.0  2026-12-12  new (CR 126): the DD -> chapters level test (the user's design, 2026-12-12 15:45-17:36).
"""

import re
import sys
import json
import hashlib
import argparse
import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg                         # noqa: E402
import model_profiles as _MP                           # noqa: E402
from engine import practice_link, schemas              # noqa: E402
from local_planner_client import PlannerError, _strip_fences   # noqa: E402
import llamacpp_client as _LC                          # noqa: E402
from tree import rules as _rules                       # noqa: E402
from tree.planner import MACHINE_KINDS                 # noqa: E402
import checker_trial as _CT                            # noqa: E402   (--setting: the same rules as checker_trial)

TRIAL_VERSION = "1.0.0"
TEST_FORMAT = 1
RESULT_FORMAT = "orchestrator chapter trial result 1"
ANSWERS_FORMAT = "orchestrator chapter answers 1"
TESTS_DIR = cfg.WORKSPACE_ROOT / "level_tests"
RESULTS_DIR = TESTS_DIR / "results"
ANSWERS_DIR = TESTS_DIR / "answers"
DEFAULT_TEST = "dd_to_chapters_low_letters_v1"
CUT_KINDS = ("TRUNCATED", "CONTEXT_FULL", "PROMPT_TOO_LARGE")
TEST_KEYS = ("format", "name", "design_document", "task", "answer_form", "reference_chapters", "answer_key", "criteria")


class TrialError(Exception):
    """The test, a result or an answers file cannot be used (plain message for the screen)."""


# ====================================================================================== the frozen test
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_file(name: str, folder: Path, what: str) -> Path:
    p = Path(name)
    for c in (p, folder / p.name, folder / (p.name + ".json")):
        if c.is_file():
            return c
    raise TrialError(f"No {what} {name} (looked in {folder}).")


def data_path(text: str) -> Path:
    """'data\\DD\\low_letters.md' (as written in a test file) -> the file in the data folder."""
    parts = [x for x in re.split(r"[\\/]+", str(text)) if x]
    if parts and parts[0].lower() == "data":
        parts = parts[1:]
    if not parts or any(x in (".", "..") for x in parts):
        raise TrialError(f"The test names the design document as {text!r}: write it as data\\<folder>\\<file>.")
    return cfg.WORKSPACE_ROOT.joinpath(*parts)


def load_test(name: str) -> Dict[str, Any]:
    """The test file, checked: its parts are there, the design document is the frozen one (SHA-256) and cuts into the
    frozen rule numbers. Adds '_path', '_sha256', '_rules' (tree/rules.py rules) and '_ids'."""
    path = find_file(name, TESTS_DIR, "test file")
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
                                             for k in ("system", "task", "round2_addition")):
        raise TrialError(f"The test file {path}: 'task' must hold the texts system, task and round2_addition.")
    dd = test["design_document"]
    if not isinstance(dd, dict) or not all(k in dd for k in ("file", "sha256", "rule_ids")):
        raise TrialError(f"The test file {path}: 'design_document' must hold file, sha256 and rule_ids.")
    dd_path = data_path(dd["file"])
    if not dd_path.is_file():
        raise TrialError(f"The design document {dd_path} (named in the test) is missing.")
    dd_bytes = dd_path.read_bytes()
    if sha256_bytes(dd_bytes) != dd["sha256"]:
        raise TrialError(f"The design document {dd_path} is NOT the one this test was frozen with (SHA-256 "
                         f"{sha256_bytes(dd_bytes)[:12]}..., the test has {str(dd['sha256'])[:12]}...). A changed "
                         "document is a new test version: every model runs again on it (the user, 2026-12-12).")
    rules = _rules.cut(dd_bytes.decode("utf-8"))
    ids = [r["id"] for r in rules]
    if ids != list(dd["rule_ids"]):
        raise TrialError(f"tree/rules.py {_rules.RULES_VERSION} cuts the design document into other rule numbers than "
                         f"the frozen ones ({len(ids)} now, {len(dd['rule_ids'])} in the test). The test must be made "
                         "again as a new version before it is used.")
    form = test["answer_form"]
    if not isinstance(form, dict) or form.get("type") != "object":
        raise TrialError(f"The test file {path}: 'answer_form' must be a JSON form of an object.")
    test["_path"] = path
    test["_sha256"] = sha256_bytes(raw)
    test["_rules"] = rules
    test["_ids"] = ids
    test["_rounds_max"] = int((test.get("criteria") or {}).get("question_rounds_max", 2))
    return test


def describe_test(test: Dict[str, Any], say=print) -> None:
    dd = test["design_document"]
    say(f"TEST {test['name']} ({test['_path'].name}, SHA-256 {test['_sha256'][:12]}...): {test.get('level', '')}")
    say(f"  design document {dd['file']} (SHA-256 {dd['sha256'][:12]}..., checked) cut by tree/rules.py "
        f"{_rules.RULES_VERSION} into {len(test['_ids'])} rules: {test['_ids'][0]} ... {test['_ids'][-1]}")
    say(f"  code checks every reply: {test.get('answer_form_rule', 'exactly one of questions and chapters')}; only real "
        "rule numbers; every rule in at least one chapter; no empty chapter; every question names a rule")
    say(f"  question rounds: at most {test['_rounds_max']}; Claude judges C3-C5 from the saved replies "
        "(the reference chapters and the answer key are NOT sent to the model)")


# ====================================================================================== the texts sent
def document_text(test: Dict[str, Any]) -> str:
    return _rules.show(test["_rules"])


def build_prompt(test: Dict[str, Any], answers_text: str = "") -> Tuple[str, str]:
    """(system, prompt) exactly as sent. answers_text = "" in round 1."""
    t = test["task"]
    parts = [t["task"].strip()]
    if answers_text:
        parts.append(t["round2_addition"].strip())
    parts.append("THE DESIGN DOCUMENT (numbered rules)\n" + document_text(test))
    if answers_text:
        parts.append("Answers\n" + answers_text.strip())
    return t["system"].strip(), "\n\n".join(parts)


def answer_form(test: Dict[str, Any]) -> Dict[str, Any]:
    form = dict(test["answer_form"])
    form.setdefault("title", "chapters_answer")
    return form


# ====================================================================================== the code checks
def check_reply(answer: Any, test: Dict[str, Any]) -> Tuple[str, List[str]]:
    """('questions' | 'chapters' | 'refused', problems). problems = [] when every code check passes."""
    form = test["answer_form"]
    problems = schemas.validate(answer, form, "reply")
    if problems:
        return "refused", problems
    ids = set(test["_ids"])
    questions = answer.get("questions") or []
    chapters = answer.get("chapters") or []
    if questions and chapters:
        return "refused", ["both 'questions' and 'chapters' are filled (exactly one may be)"]
    if not questions and not chapters:
        return "refused", ["both 'questions' and 'chapters' are empty (exactly one must be filled)"]
    if questions:
        for i, q in enumerate(questions):
            if not q.get("rules"):
                problems.append(f"question {i + 1} names no rule")
            bad = [r for r in q.get("rules") or [] if r not in ids]
            if bad:
                problems.append(f"question {i + 1} names rules that do not exist: {', '.join(bad)}")
            if not str(q.get("question") or "").strip():
                problems.append(f"question {i + 1} is empty")
        return ("refused" if problems else "questions"), problems
    placed = set()
    for i, c in enumerate(chapters):
        nums = list(c.get("rules") or [])
        if not nums:
            problems.append(f"chapter {i + 1} ({c.get('title', '')!r}) has no rules")
        bad = [r for r in nums if r not in ids]
        if bad:
            problems.append(f"chapter {i + 1} ({c.get('title', '')!r}) names rules that do not exist: {', '.join(bad)}")
        if not str(c.get("title") or "").strip() or not str(c.get("purpose") or "").strip():
            problems.append(f"chapter {i + 1} lacks a title or a purpose")
        placed.update(r for r in nums if r in ids)
    left_out = [r for r in test["_ids"] if r not in placed]
    if left_out:
        problems.append(f"rules in no chapter: {', '.join(left_out)}")
    return ("refused" if problems else "chapters"), problems


# ====================================================================================== one run, a whole round
def run_one(client, test: Dict[str, Any], seed: int, round_no: int, answers_text: str = "") -> Dict[str, Any]:
    """One writer run. Returns the run record; a machine problem is raised (PlannerError) so the round stops."""
    system, prompt = build_prompt(test, answers_text)
    client.options["seed"] = seed
    run: Dict[str, Any] = {"seed": seed, "round": round_no, "answers": answers_text, "kind": "refused",
                           "problems": [], "reply": None, "error": "", "cut_off": False}
    try:
        out = client.generate(system, prompt, purpose=f"chapters round {round_no} seed {seed}", json_mode=True,
                              form=answer_form(test))
    except PlannerError as e:
        if e.kind in MACHINE_KINDS:
            raise
        run.update(error=f"{e.kind}: {e.message}", cut_off=e.kind in CUT_KINDS,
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
    kind, problems = check_reply(answer, test)
    if kind == "questions" and round_no > test["_rounds_max"]:
        kind, problems = "refused", [f"questions in round {round_no}: at most {test['_rounds_max']} question rounds"]
    run["kind"], run["problems"] = kind, problems
    return run


def run_round(test: Dict[str, Any], client, jobs: List[Tuple[int, str]], round_no: int,
              say=print) -> Tuple[List[Dict[str, Any]], str]:
    """jobs = [(seed, answers_text)]. Returns (runs, stopped)."""
    runs: List[Dict[str, Any]] = []
    for seed, answers_text in jobs:
        say(f"\n--- round {round_no}, seed {seed}")
        try:
            run = run_one(client, test, seed, round_no, answers_text)
        except PlannerError as e:
            return runs, f"{e.kind}: {e.message}"
        runs.append(run)
        if run["kind"] == "refused":
            say(f"    FAILED RUN (code check): {'; '.join(run['problems'])}")
        elif run["kind"] == "questions":
            say(f"    {len(run['reply']['questions'])} question(s): the run waits for answers (--continue)")
        else:
            say(f"    {len(run['reply']['chapters'])} chapters; code checks passed (C3-C5 to be judged by Claude)")
    return runs, ""


# ====================================================================================== answers (the question round)
def answers_text(items: List[Dict[str, Any]]) -> str:
    lines = []
    for i, a in enumerate(items, 1):
        rules = ", ".join(a.get("rules") or [])
        lines.append(f"Q{i}" + (f" ({rules})" if rules else "") + f": {a['question']}")
        lines.append(f"A{i}: {a['answer']}")
    return "\n".join(lines)


def load_answers(name: str, round1: Dict[str, Any]) -> Dict[int, str]:
    """The answers file for a result: {seed: answers text}. Every run of the result that asked questions must have
    an answer for every one of its questions."""
    path = find_file(name, ANSWERS_DIR, "answers file")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise TrialError(f"The answers file {path} is not valid JSON: {e}")
    if not isinstance(data, dict) or data.get("format") != ANSWERS_FORMAT:
        raise TrialError(f"The file {path} is not an answers file (format {ANSWERS_FORMAT!r}).")
    if data.get("result") != round1["_file"]:
        raise TrialError(f"The answers file {path.name} answers {data.get('result')!r}, not {round1['_file']}.")
    out: Dict[int, str] = {}
    by_seed = data.get("runs") or {}
    for run in round1["runs"]:
        if run["kind"] != "questions":
            continue
        items = by_seed.get(str(run["seed"]))
        asked = run["reply"]["questions"]
        if not isinstance(items, list) or len(items) != len(asked):
            raise TrialError(f"The answers file {path.name} must answer all {len(asked)} question(s) of seed "
                             f"{run['seed']} (it has {len(items) if isinstance(items, list) else 0}).")
        for i, (item, q) in enumerate(zip(items, asked), 1):
            if not isinstance(item, dict) or not str(item.get("answer") or "").strip():
                raise TrialError(f"The answers file {path.name}: seed {run['seed']} answer {i} is empty.")
            if item.get("question") != q["question"]:
                raise TrialError(f"The answers file {path.name}: seed {run['seed']} answer {i} is for another question "
                                 "than the one the model asked (copy the question exactly).")
            item.setdefault("rules", q.get("rules") or [])
        prior = run.get("answers") or ""
        out[run["seed"]] = (prior + "\n" if prior else "") + answers_text(items)
    return out


# ====================================================================================== saving and the scorecard
def file_part(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def save(result: Dict[str, Any], stamp: str) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    base = f"{result['test']}_{file_part(result['profile'])}_round{result['round']}_{stamp}"
    path = RESULTS_DIR / f"{base}.json"
    n = 2
    while path.exists():
        path = RESULTS_DIR / f"{base}_{n}.json"
        n += 1
    result["_file"] = path.name
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    path.with_suffix(".md").write_text(readable(result), encoding="utf-8")
    return path


def readable(result: Dict[str, Any]) -> str:
    """The replies for a human: each chapter with its rules' text (copied by code), each question with its rules."""
    texts = {r["id"]: r["text"] for r in result["rules"]}
    out = [f"# {result['test']} - {result['profile']} - round {result['round']} ({result['time']})", "",
           f"Model {result['model']}; settings {json.dumps(result['profile_settings'], ensure_ascii=False)}", ""]
    for run in result["runs"]:
        out.append(f"## Seed {run['seed']}: {run['kind'].upper()}")
        if run["problems"]:
            out.append("Code check: FAILED - " + "; ".join(run["problems"]))
        if run.get("answers"):
            out += ["", "Answers given:", "```", run["answers"], "```"]
        reply = run.get("reply") or {}
        for i, q in enumerate(reply.get("questions") or [], 1):
            out.append(f"- Q{i} ({', '.join(q.get('rules') or [])}): {q.get('question', '')}")
        for c in reply.get("chapters") or []:
            out += ["", f"### {c.get('title', '')}", f"Purpose: {c.get('purpose', '')}"]
            for r in c.get("rules") or []:
                out.append(f"- {r}  {texts.get(r, '(no such rule)')}")
        out.append("")
    return "\n".join(out) + "\n"


def print_scorecard(result: Dict[str, Any], say=print) -> None:
    say(f"\nSCORECARD  {result['test']}  writer {result['profile']}  round {result['round']}")
    for run in result["runs"]:
        took = f"{run['seconds']:.0f} s" if isinstance(run.get("seconds"), (int, float)) else "-"
        info = (f"{len(run['reply'].get('questions') or [])} question(s)" if run["kind"] == "questions" else
                f"{len(run['reply'].get('chapters') or [])} chapters" if run["kind"] == "chapters" else
                "FAILED: " + "; ".join(run["problems"]))
        say(f"  seed {run['seed']}: {run['kind']:<9} {info}  ({took}, thinking {run.get('thinking_chars', 0)} chars)")
    n = len(result["runs"])
    done = sum(1 for r in result["runs"] if r["kind"] == "chapters")
    waiting = [r["seed"] for r in result["runs"] if r["kind"] == "questions"]
    failed = sum(1 for r in result["runs"] if r["kind"] == "refused")
    say(f"  code checks: {done} of {n} run(s) gave chapters that pass C1-C2; {failed} failed; "
        f"{len(waiting)} wait for answers" + (f" (seeds {', '.join(map(str, waiting))})" if waiting else ""))
    say("  C3-C5 (one clear job per chapter, nothing invented, the trap question) are judged by Claude from the "
        "saved replies - this scorecard does NOT give the pass or fail of a run.")
    if result["stopped"]:
        say(f"  The round STOPPED early: {result['stopped']}")


# ====================================================================================== the client and main
def make_client(profile, log_path: Path, transport=None, say=print):
    if not getattr(profile, "is_llamacpp", False):
        raise TrialError(f"Profile {profile.name} is a {profile.provider} profile; the level tests run on Pinky's "
                         "llama.cpp server (a llamacpp profile).")
    if practice_link.is_on() and transport is None:
        raise TrialError("Practice mode has no llama.cpp stand-in: turn practice mode off for a level test.")
    kw = {"transport": transport} if transport is not None else {}
    return _CT.with_extra(_LC.LlamaCppClient(profile, log_path=log_path, say=say, **kw))


def run_trial(test: Dict[str, Any], profile, changes: Dict[str, Any], jobs: List[Tuple[int, str]], round_no: int,
              continued_from: str = "", carried: Optional[List[Dict[str, Any]]] = None, transport=None,
              say=print) -> Tuple[Dict[str, Any], Path]:
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    log = RESULTS_DIR / f"{test['name']}_{file_part(profile.name)}_round{round_no}_{stamp}_prompts.jsonl"
    client = make_client(profile, log, transport=transport, say=say)
    runs, stopped = run_round(test, client, jobs, round_no, say=say)
    result = {"format": RESULT_FORMAT, "trial_version": TRIAL_VERSION, "test": test["name"],
              "test_sha256": test["_sha256"], "dd_sha256": test["design_document"]["sha256"],
              "time": datetime.datetime.now().isoformat(timespec="seconds"), "round": round_no,
              "continued_from": continued_from, "profile": profile.name, "profile_base": profile.name.split("+")[0],
              "model": profile.model, "profile_settings": _CT.recorded_settings(profile), "settings_set": changes,
              "runs": runs, "carried": carried or [], "stopped": stopped, "judged": None,
              "rules": test["_rules"]}
    path = save(result, stamp)
    return result, path


def pick_profile(name: str, set_values: List[str]):
    try:
        profile = cfg.MODEL_PROFILES.profile(name)
    except _MP.ProfileError as e:
        raise TrialError(str(e))
    try:
        return _CT.apply_set(profile, set_values)
    except _CT.TrialError as e:
        raise TrialError(str(e))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The level test design document -> chapters (roadmap 40 step 2).")
    ap.add_argument("--test", default=DEFAULT_TEST, help=f"the test file in data\\level_tests\\ (default {DEFAULT_TEST})")
    ap.add_argument("--writer", default="", help="the writer's llamacpp profile")
    ap.add_argument("--setting", dest="set_values", action="append", default=[], metavar="KEY=VALUE",
                    help="change one setting of the writer profile for this run only (as checker_trial)")
    ap.add_argument("--runs", type=int, default=3, help="how many runs (seeds first-seed ...), default 3")
    ap.add_argument("--first-seed", type=int, default=1, help="the first seed (4 for the second set of 3)")
    ap.add_argument("--list", action="store_true", help="show the test and its rules; send nothing")
    ap.add_argument("--show-prompt", action="store_true", help="show the exact texts a writer receives; send nothing")
    ap.add_argument("--continue", dest="cont", default="", metavar="RESULT_FILE",
                    help="the next round for the runs of RESULT_FILE that asked questions (needs --answers)")
    ap.add_argument("--answers", default="", metavar="ANSWERS_FILE", help="the answers file for --continue")
    args = ap.parse_args(argv[1:] if argv else None)
    print(f"chapter_trial {TRIAL_VERSION}")
    try:
        if args.cont:
            return continue_round(args)
        test = load_test(args.test)
        describe_test(test)
        if args.list:
            print("\n" + document_text(test))
            return 0
        if not args.writer.strip():
            print("[STOP] Name the writer: --writer PROFILE (a llamacpp profile).")
            return 1
        if args.answers:
            print("[STOP] --answers is only used with --continue.")
            return 1
        if not 1 <= args.runs <= 10 or args.first_seed < 1:
            print("[STOP] --runs must be from 1 to 10 and --first-seed at least 1.")
            return 1
        profile, changes = pick_profile(args.writer.strip(), args.set_values)
        if args.show_prompt:
            system, prompt = build_prompt(test)
            print(f"\nSYSTEM:\n{system}\n\nPROMPT:\n{prompt}\n\nANSWER FORM:\n{json.dumps(test['answer_form'], indent=1)}")
            return 0
    except TrialError as e:
        print(f"[STOP] {e}")
        return 1
    print(f"Writer: {profile.one_line()}")
    if changes:
        print("Settings changed for THIS run only (--setting; the list is not changed): "
              + ", ".join(f"{k}={str(v).lower() if isinstance(v, bool) or v is None else v}" for k, v in changes.items()))
    seeds = list(range(args.first_seed, args.first_seed + args.runs))
    print(f"Round 1: {len(seeds)} run(s), seeds {seeds[0]} to {seeds[-1]}")
    try:
        result, path = run_trial(test, profile, changes, [(s, "") for s in seeds], 1)
    except (TrialError, PlannerError) as e:
        print(f"[STOP] {e}")
        return 1
    return finish(result, path)


def continue_round(args) -> int:
    if not args.answers:
        print("[STOP] --continue needs --answers ANSWERS_FILE (written through a CR from the answer key).")
        return 1
    path = find_file(args.cont, RESULTS_DIR, "result file")
    prev = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(prev, dict) or prev.get("format") != RESULT_FORMAT:
        raise TrialError(f"The file {path} is not a chapter trial result.")
    prev["_file"] = path.name
    test = load_test(prev["test"])
    if test["_sha256"] != prev["test_sha256"]:
        raise TrialError(f"The test file {prev['test']} changed since {path.name} was made; the rounds must use the "
                         "same frozen test.")
    describe_test(test)
    round_no = int(prev["round"]) + 1
    if round_no > test["_rounds_max"] + 1:
        raise TrialError(f"{path.name} is round {prev['round']}; at most {test['_rounds_max']} question rounds.")
    answers = load_answers(args.answers, prev)
    if not answers:
        print(f"[STOP] No run of {path.name} asked questions: there is nothing to continue.")
        return 1
    set_values = [f"{k}={str(v).lower() if isinstance(v, bool) or v is None else v}"
                  for k, v in (prev.get("settings_set") or {}).items()]
    profile, changes = pick_profile(prev["profile_base"], set_values)
    print(f"Writer: {profile.one_line()} (the same profile and settings as {path.name})")
    carried = [r for r in prev["runs"] if r["kind"] != "questions"] + list(prev.get("carried") or [])
    jobs = [(seed, answers[seed]) for seed in sorted(answers)]
    print(f"Round {round_no}: seeds {', '.join(str(s) for s, _ in jobs)} with their answers"
          + (f"; seeds {', '.join(str(r['seed']) for r in carried)} carried over from earlier rounds" if carried else ""))
    try:
        result, out = run_trial(test, profile, changes, jobs, round_no, continued_from=path.name, carried=carried)
    except PlannerError as e:
        print(f"[STOP] {e}")
        return 1
    return finish(result, out)


def finish(result: Dict[str, Any], path: Path) -> int:
    print_scorecard(result)
    print(f"\nSaved: {path}")
    print(f"Readable: {path.with_suffix('.md')}")
    if result["stopped"]:
        print(f"[STOP] The round stopped: {result['stopped']}. Fix the cause and run it again.")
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
    sys.exit(run_log.run("chapter_trial", _main))

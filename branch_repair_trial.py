r"""branch_repair_trial.py - the LEVEL 2 TEST with REPAIR TRIES: the same frozen test as branch_trial.py, but a run that
fails the code checks is sent back to the writer with its problems, the way the real planner does it.

VERSION 1.0.0  (2026-12-17, CR 145)

Why
  branch_trial.py scores the writer's FIRST answer only. The real process does not stop there: tree/planner.py sends a
  refused answer back to the same station with "YOUR LAST ... WAS REFUSED. Fix exactly these problems:" and the list
  (tree/stations.py), up to TREE_RETRY_CAP tries, stopping early when the same problem comes back. The common slips of
  the 12-12 screening (B3: a sibling that provides nothing back; a 'where' such as 'C4' or 'S.3-S.9') are exactly
  the kind a code check names plainly. This trial measures how many of them the writer fixes when told, so a model
  is judged on what the orchestrator would really get from it. It changes NO answer by code: every fix is the
  model's own (the user's rule "a consistent slip can be fixed by code" is NOT decided and is not used here).

What it does
  The test, the texts sent, the form, the code checks and the saving are branch_trial.py's own (imported, not
  copied). Per chapter and seed: try 1 is exactly branch_trial's run (same system text, prompt, form and seed - its
  result IS the raw first-try score). When try 1 is refused (code check, not JSON, cut off), up to --repairs more tries
  follow, each with the SAME seed and the same prompt plus, just before the closing line:
      YOUR LAST ANSWER WAS REFUSED. Fix exactly these problems:
      - <each problem, as the code check wrote it>
  The previous answer is NOT sent (as in the planner). A try that repeats the previous try's problems ends the run
  early (as the planner's early stop). A reply with questions is never retried. A machine problem STOPS the trial.
  Saved to data\level_tests\results\<test>_<profile>_repair<N>_<time>.json/.md/_prompts.jsonl: every try of every
  run, the first-try kind and the final kind; the .md shows the FINAL answer of each run (for B4-B9 by Claude) and a
  table of the tries. It writes nothing else.

Usage (from C:\AI\Orchestrator\code):
    python branch_repair_trial.py --writer PROFILE --setting temperature=0.1 --setting think=true
                                  --setting think_budget=2048 --runs 3 --first-seed 1 --repairs 2
    python branch_repair_trial.py --writer PROFILE --chapter C4 --show-prompt     the repair text for a sample problem

CHANGELOG
---------
1.0.0  2026-12-17  new (CR 145): autonomous work of 2026-12-16/17 (R58).
"""

import sys
import json
import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import branch_trial as BT                              # noqa: E402   (the test, texts, form, checks, saving)
import conductor_config as cfg                         # noqa: E402
from local_planner_client import PlannerError, _strip_fences   # noqa: E402
from tree.planner import MACHINE_KINDS                 # noqa: E402

TRIAL_VERSION = "1.0.0"
RESULT_FORMAT = "orchestrator branch repair trial result 1"
REPAIR_HEAD = "YOUR LAST ANSWER WAS REFUSED. Fix exactly these problems:"
MAX_REPAIRS = max(0, int(cfg.TREE_RETRY_CAP) - 1)      # the planner's cap counts every try; try 1 is not a repair
DEFAULT_REPAIRS = min(2, MAX_REPAIRS)


def build_prompt(test: Dict[str, Any], chapter: str, problems: List[str] = ()) -> Tuple[str, str]:
    """branch_trial's texts; with problems, the repair block goes just before the closing line."""
    system, prompt = BT.build_prompt(test, chapter)
    if not problems:
        return system, prompt
    t = test["task"]
    ids = test["level1"]["chapter_ids"][chapter]
    closing = t["closing"].format(chapter=chapter, first=ids[0], last=ids[-1]).strip()
    assert prompt.endswith(closing), "branch_trial's prompt no longer ends with the closing line"
    block = REPAIR_HEAD + "\n- " + "\n- ".join(problems)
    return system, prompt[: -len(closing)] + block + "\n\n" + closing


def one_try(client, test: Dict[str, Any], chapter: str, seed: int, problems: List[str], n: int) -> Dict[str, Any]:
    """As branch_trial.run_one, with the repair block when problems are given. Machine problems are raised."""
    if not problems:
        run = BT.run_one(client, test, chapter, seed)
        run["try"] = 1
        return run
    system, prompt = build_prompt(test, chapter, problems)
    client.options["seed"] = seed
    run: Dict[str, Any] = {"chapter": chapter, "seed": seed, "try": n, "kind": "refused", "problems": [],
                           "reply": None, "error": "", "cut_off": False}
    try:
        out = client.generate(system, prompt, purpose=f"branches {chapter} seed {seed} try {n}", json_mode=True,
                              form=BT.answer_form(test, chapter))
    except PlannerError as e:
        if e.kind in MACHINE_KINDS:
            raise
        run.update(error=f"{e.kind}: {e.message}", cut_off=e.kind in BT._CH.CUT_KINDS,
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
    run["kind"], run["problems"] = BT.check_reply(answer, test, chapter)
    return run


def run_with_repairs(client, test, chapter: str, seed: int, repairs: int, say=print) -> Dict[str, Any]:
    tries: List[Dict[str, Any]] = []
    problems: List[str] = []
    ended = ""
    for n in range(1, repairs + 2):
        run = one_try(client, test, chapter, seed, problems, n)
        tries.append(run)
        if run["kind"] != "refused":
            ended = "passed" if run["kind"] == "branches" else "questions"
            break
        say(f"    try {n}: FAILED (code check): {'; '.join(run['problems'])}")
        if problems and sorted(run["problems"]) == sorted(problems):
            ended = "the same problems came back (early stop, as the planner)"
            break
        problems = list(run["problems"])
    else:
        ended = f"no tries left ({repairs} repair(s))"
    final = dict(tries[-1])
    final.update(first_kind=tries[0]["kind"], tries_used=len(tries), ended=ended,
                 tries=[{k: v for k, v in t.items()} for t in tries])
    if final["kind"] == "branches":
        say(f"    {len(final['reply']['branches'])} branches after {len(tries)} try(s); code checks passed")
    elif final["kind"] == "questions":
        say(f"    {len(final['reply']['questions'])} question(s) after {len(tries)} try(s)")
    return final


def run_trial(test, profile, changes, chapters, seeds, repairs, transport=None, say=print):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    part = f"{BT._CH.file_part(profile.name)}_repair{repairs}"
    log = BT.RESULTS_DIR / f"{test['name']}_{part}_{stamp}_prompts.jsonl"
    client = BT._CH.make_client(profile, log, transport=transport, say=say)
    runs: List[Dict[str, Any]] = []
    stopped = ""
    for chapter in chapters:
        for seed in seeds:
            say(f"\n--- chapter {chapter}, seed {seed}")
            try:
                runs.append(run_with_repairs(client, test, chapter, seed, repairs, say=say))
            except PlannerError as e:
                stopped = f"{e.kind}: {e.message}"
                break
        if stopped:
            break
    result = {"format": RESULT_FORMAT, "trial_version": TRIAL_VERSION, "branch_trial_version": BT.TRIAL_VERSION,
              "test": test["name"], "test_sha256": test["_sha256"], "level1_sha256": test["level1"]["sha256"],
              "time": datetime.datetime.now().isoformat(timespec="seconds"), "profile": profile.name,
              "profile_base": profile.name.split("+")[0], "model": profile.model,
              "profile_settings": BT._CH._CT.recorded_settings(profile), "settings_set": changes,
              "repairs": repairs, "chapters": chapters, "seeds": seeds, "runs": runs, "stopped": stopped,
              "judged": None, "texts": test["_texts"]}
    return result, save(result, stamp, part)


def save(result: Dict[str, Any], stamp: str, part: str) -> Path:
    BT.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    base = f"{result['test']}_{part}_{stamp}"
    path = BT.RESULTS_DIR / f"{base}.json"
    n = 2
    while path.exists():
        path = BT.RESULTS_DIR / f"{base}_{n}.json"
        n += 1
    result["_file"] = path.name
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    path.with_suffix(".md").write_text(readable(result), encoding="utf-8")
    return path


def readable(result: Dict[str, Any]) -> str:
    head = ["## Tries (repair trial: up to %d repair(s) per run)" % result["repairs"], "",
            "| Chapter | Seed | First try | Final | Tries | Ended |", "|---|---|---|---|---|---|"]
    for r in result["runs"]:
        head.append(f"| {r['chapter']} | {r['seed']} | {r['first_kind']} | {r['kind']} | {r['tries_used']} | "
                    f"{r['ended']} |")
    for r in result["runs"]:
        for t in r["tries"][:-1]:
            head.append(f"- {r['chapter']} seed {r['seed']} try {t['try']}: " + "; ".join(t["problems"]))
    body = BT.readable(result).split("\n", 1)
    title = body[0].replace(" - ", " - REPAIR TRIAL - ", 1)
    return title + "\n\n" + "\n".join(head) + "\n\nFINAL ANSWER OF EACH RUN (B4-B9 are judged on these)\n" + body[1]


def print_scorecard(result: Dict[str, Any], say=print) -> None:
    say(f"\nSCORECARD (repair trial)  {result['test']}  writer {result['profile']}  repairs {result['repairs']}")
    for r in result["runs"]:
        took = sum(t.get("seconds") or 0 for t in r["tries"])
        say(f"  {r['chapter']} seed {r['seed']}: first try {r['first_kind']:<9} final {r['kind']:<9} "
            f"{r['tries_used']} try(s), {took:.0f} s  {'' if r['kind'] != 'refused' else 'FAILED: ' + '; '.join(r['problems'])}")
    n = len(result["runs"])
    first = sum(1 for r in result["runs"] if r["first_kind"] == "branches")
    final = sum(1 for r in result["runs"] if r["kind"] == "branches")
    asked = sum(1 for r in result["runs"] if r["kind"] == "questions")
    say(f"  code checks: first try {first} of {n} passed; after repairs {final} of {n} passed; {asked} asked "
        f"questions; {n - final - asked} still failed")
    say("  B4-B9 are judged by Claude from the saved FINAL answers - this scorecard does NOT give the pass or fail.")
    if result["stopped"]:
        say(f"  The trial STOPPED early: {result['stopped']}")


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="The level 2 test with repair tries (as the real planner).")
    ap.add_argument("--test", default=BT.DEFAULT_TEST)
    ap.add_argument("--writer", default="")
    ap.add_argument("--chapter", dest="chapters", action="append", default=[], metavar="C4")
    ap.add_argument("--setting", dest="set_values", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--repairs", type=int, default=DEFAULT_REPAIRS,
                    help=f"repair tries after a refused first try (0-{MAX_REPAIRS}; default {DEFAULT_REPAIRS})")
    ap.add_argument("--show-prompt", action="store_true", help="the prompt with a sample repair block; sends nothing")
    args = ap.parse_args(argv[1:] if argv else None)
    print(f"branch_repair_trial {TRIAL_VERSION} (branch_trial {BT.TRIAL_VERSION})")
    try:
        test = BT.load_test(args.test)
        chapters = args.chapters or list(test["chapters_tested"])
        bad = [c for c in chapters if c not in test["level1"]["chapter_ids"]]
        if bad:
            print(f"[STOP] No such chapter in level 1: {', '.join(bad)}.")
            return 1
        if not args.writer.strip():
            print("[STOP] Name the writer: --writer PROFILE (a llamacpp profile).")
            return 1
        if not 1 <= args.runs <= 10 or args.first_seed < 1 or not 0 <= args.repairs <= MAX_REPAIRS:
            print(f"[STOP] --runs must be 1-10, --first-seed at least 1, --repairs 0-{MAX_REPAIRS}.")
            return 1
        profile, changes = BT._CH.pick_profile(args.writer.strip(), args.set_values)
        if args.show_prompt:
            for c in chapters:
                system, prompt = build_prompt(test, c, ["B3: X uses 'a thing' from Y, but Y provides nothing to X"])
                print(f"\n===== CHAPTER {c} (sample repair try)\nSYSTEM:\n{system}\n\nPROMPT:\n{prompt}")
            return 0
    except BT.TrialError as e:
        print(f"[STOP] {e}")
        return 1
    print(f"Writer: {profile.one_line()}")
    if changes:
        print("Settings changed for THIS run only: "
              + ", ".join(f"{k}={str(v).lower() if isinstance(v, bool) or v is None else v}" for k, v in changes.items()))
    seeds = list(range(args.first_seed, args.first_seed + args.runs))
    print(f"Chapters {', '.join(chapters)}; seeds {seeds[0]} to {seeds[-1]}; up to {args.repairs} repair(s) per run")
    try:
        result, path = run_trial(test, profile, changes, chapters, seeds, args.repairs)
    except (BT.TrialError, PlannerError) as e:
        print(f"[STOP] {e}")
        return 1
    print_scorecard(result)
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

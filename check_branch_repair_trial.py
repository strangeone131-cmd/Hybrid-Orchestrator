r"""check_branch_repair_trial.py - self-check of branch_repair_trial.py (the level 2 test with repair tries, CR 145).

VERSION 1.0.0  (2026-12-17, CR 145)

Runs with NO Pinky: it uses the stand-in Pinky and the temporary workspace of check_branch_trial.py (imported; your
real data folder is NOT touched, the real test and level 1 document are only read and copied).
  1. the texts: without problems the prompt is branch_trial's own, word for word; with problems the repair block
     ("YOUR LAST ANSWER WAS REFUSED. Fix exactly these problems:" and each problem) sits just before the closing line
  2. a refused first try (B3) is sent back with its problem, the same seed and the same form, and passes on try 2:
     first try 'refused', final 'branches'; the previous answer is NOT sent
  3. the same problems twice = early stop; no tries left; questions are never retried; a passing first try is one
     call; a machine problem STOPS the trial
  4. saved: every try, the first-try and final kinds, the .md with the tries table and the final answers; the
     scorecard counts first try and after repairs; --repairs out of range and --show-prompt from the command line
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_branch_repair_trial.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.0.0  2026-12-17  new (CR 145).
"""

import sys
import json
import copy
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_branch_trial as CB                    # noqa: E402   (sets up the temporary workspace and stand-in)
import branch_trial as BT                          # noqa: E402
import branch_repair_trial as BR                   # noqa: E402

check, quiet, use, FakePinky = CB.check, CB.quiet, CB.use, CB.FakePinky


def b3_bad():
    r = CB.C4_GOOD()
    r["branches"][0]["provides"] = [{"what": "the targets", "where": "C3"}]     # TargetMaker gives nothing back
    return r


def where_bad():
    r = CB.C4_GOOD()
    r["branches"][1]["uses"] = [{"what": "the corners", "where": "S.3-S.9"}]
    return r


def section_1(t):
    print("1. the texts")
    s0, p0 = BT.build_prompt(t, "C4")
    s1, p1 = BR.build_prompt(t, "C4")
    check("without problems: branch_trial's system text and prompt, word for word", (s0, p0) == (s1, p1))
    s2, p2 = BR.build_prompt(t, "C4", ["B3: one", "two"])
    closing = t["task"]["closing"].format(chapter="C4", first="C4.1", last="C4.8").strip()
    check("with problems: the repair block with each problem, just before the closing line",
          s2 == s0 and p2.endswith(closing) and p2.startswith(p0[: -len(closing)])
          and (BR.REPAIR_HEAD + "\n- B3: one\n- two\n\n" + closing) in p2, p2[-600:])


def section_2(t, profile, changes):
    print("2. a refused first try is sent back and repaired")
    fake = use(FakePinky(replies=[{"reply": b3_bad()}, {"reply": CB.C4_GOOD()}]))
    (res, path), _ = quiet(BR.run_trial, t, profile, changes, ["C4"], [3], 2)
    r = res["runs"][0]
    check("try 1 refused (B3), try 2 passed: first 'refused', final 'branches', 2 tries",
          r["first_kind"] == "refused" and r["kind"] == "branches" and r["tries_used"] == 2
          and r["tries"][0]["problems"][0].startswith("B3: PhaseTwoMover uses"), json.dumps(r)[:400])
    m0, m1 = fake.chats[0]["messages"][1]["content"], fake.chats[1]["messages"][1]["content"]
    check("try 2 holds the problem text; try 1 had no repair block",
          BR.REPAIR_HEAD not in m0 and BR.REPAIR_HEAD in m1 and "- B3: PhaseTwoMover uses" in m1)
    check("both tries: the same seed (3) and the chapter's form; the model loaded once",
          [c.get("seed") for c in fake.chats] == [3, 3] and fake.loads == 1
          and all(c["response_format"]["type"] == "json_schema" for c in fake.chats))
    check("the previous answer is NOT sent back (its job text is absent)", "the four targets from w and h" not in m1)
    return res, path


def section_3(t, profile, changes):
    print("3. early stop, no tries left, questions, a pass, a machine problem")
    fake = use(FakePinky(replies=[{"reply": b3_bad()}, {"reply": b3_bad()}, {"reply": CB.C4_GOOD()}]))
    (res, _), _ = quiet(BR.run_trial, t, profile, changes, ["C4"], [1], 3)
    r = res["runs"][0]
    check("the same problems twice: early stop after 2 tries (the third reply never asked for)",
          r["tries_used"] == 2 and r["kind"] == "refused" and "early stop" in r["ended"] and len(fake.chats) == 2)
    fake = use(FakePinky(replies=[{"reply": b3_bad()}, {"reply": where_bad()}, {"reply": b3_bad()}]))
    (res, _), _ = quiet(BR.run_trial, t, profile, changes, ["C4"], [1], 2)
    r = res["runs"][0]
    check("different problems each time: stops when no tries are left (1 + 2 repairs)",
          r["tries_used"] == 3 and r["kind"] == "refused" and r["ended"].startswith("no tries left")
          and len(fake.chats) == 3)
    fake = use(FakePinky(replies=[{"reply": CB.ASK}]))
    (res, _), _ = quiet(BR.run_trial, t, profile, changes, ["C4"], [1], 2)
    check("a reply with questions is never retried", res["runs"][0]["kind"] == "questions" and len(fake.chats) == 1)
    fake = use(FakePinky(replies=[{"reply": CB.C4_GOOD()}]))
    (res, _), _ = quiet(BR.run_trial, t, profile, changes, ["C4"], [1], 2)
    check("a passing first try is one call", res["runs"][0]["tries_used"] == 1 and len(fake.chats) == 1)
    fake = use(FakePinky(replies=[{"reply": b3_bad()}, {"down": True}]))
    (res, _), _ = quiet(BR.run_trial, t, profile, changes, ["C4", "C1"], [1], 2)
    check("a machine problem during a repair try STOPS the trial",
          res["stopped"].startswith("NETWORK") and res["runs"] == [])
    fake = use(FakePinky(replies=[{"text": "{\"branches\"", "finish": "length"}, {"reply": CB.C4_GOOD()}]))
    (res, _), _ = quiet(BR.run_trial, t, profile, changes, ["C4"], [1], 2)
    r = res["runs"][0]
    check("a cut-off first try is sent back too, and can pass", r["tries"][0]["cut_off"] and r["kind"] == "branches")


def section_4(res, path):
    print("4. saved, scorecard, command line")
    saved = json.loads(path.read_text(encoding="utf-8"))
    check("saved: format, repairs, every try, first and final kinds, the shas",
          saved["format"] == BR.RESULT_FORMAT and saved["repairs"] == 2 and len(saved["runs"][0]["tries"]) == 2
          and saved["runs"][0]["first_kind"] == "refused" and saved["test_sha256"] and "_repair2_" in path.name)
    md = path.with_suffix(".md").read_text(encoding="utf-8")
    check("the .md: the tries table, the problem of try 1, the final answer's branches",
          "| C4 | 3 | refused | branches | 2 | passed |" in md and "C4 seed 3 try 1: B3:" in md
          and "### TargetMaker (leaf)" in md and "REPAIR TRIAL" in md.splitlines()[0], md[:600])
    _, out = quiet(BR.print_scorecard, res)
    check("the scorecard: first try 0 of 1, after repairs 1 of 1",
          "first try 0 of 1 passed; after repairs 1 of 1 passed" in out, out)
    fake = use(FakePinky())
    rc, out = quiet(BR.main, ["x", "--writer", "writer-x", "--repairs", str(BR.MAX_REPAIRS + 1)])
    check("--repairs above the planner's cap: a plain STOP", rc == 1 and "--repairs 0-" in out, out[-200:])
    rc, out = quiet(BR.main, ["x", "--writer", "writer-x", "--chapter", "C4", "--show-prompt"])
    check("--show-prompt shows a sample repair block and sends nothing",
          rc == 0 and BR.REPAIR_HEAD in out and not fake.chats, out[-300:])
    fake = use(FakePinky(replies=[{"reply": CB.C4_GOOD()}]))
    rc, out = quiet(BR.main, ["x", "--writer", "writer-x", "--chapter", "C4", "--runs", "1", "--repairs", "1"])
    check("from the command line: one run, saved, exit 0", rc == 0 and "Saved:" in out and len(fake.chats) == 1,
          out[-300:])


def main():
    print(f"check_branch_repair_trial 1.0.0 (branch_repair_trial {BR.TRIAL_VERSION}); workspace {CB.TMP}")
    if not (CB.REAL_TEST.is_file() and CB.REAL_L1.is_file()):
        print("[STOP] This check needs the real test and level 1 document beside the code folder.")
        return 1
    try:
        CB.put_real()
        t = BT.load_test(CB.NAME)
        profile, changes = BT._CH.pick_profile("writer-x", ["temperature=0.1"])
        section_1(t)
        res, path = section_2(t, profile, changes)
        section_3(t, profile, changes)
        section_4(res, path)
    finally:
        shutil.rmtree(CB.TMP, ignore_errors=True)
    failed = [r for r in CB.RESULTS if not r[1]]
    n = len(CB.RESULTS)
    print(f"\n{'ALL ' + str(n) + ' CHECKS PASSED' if not failed else str(len(failed)) + ' OF ' + str(n) + ' CHECKS FAILED'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())

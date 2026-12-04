r"""check_checker_trial.py - self-check of checker_trial.py (the known-fault test of the tree's checker, backlog B3).

VERSION 1.2.0  (2026-12-04, CR 59; 1.1.0 CR 58; 1.0.0 CR 56)

Runs on any computer with NO Pinky, NO Gemini and NO API key, in a temporary workspace (your real data folder is
NOT touched; your test set is only READ, if it is there). The checker is a practice-mode stand-in answering from
scripts held in this file, and the check uses its OWN made-up model profile list, so it does not depend on your list.
  1. a test set is checked before anything is sent: a good made-up set loads; a broken one is refused with every
     problem named (no fault text, an id used twice, an unknown design, a part outside the node form, a bad bar)
  2. a practice trial: every part x every seed through the tree's real check call; the outcomes (caught, missed,
     correct, false alarm, not usable: answer outside the form, a PASS that disagrees with its own items, no answer,
     an answer cut off by the reply cap or the window - any cut-off misses the bar);
     the keyword guess for the right reason; the majority per part; the bar met and not met
  3. what is sent: the tree's checker system text, the answer form as structured output, the design document for a
     part under the top node, the profile's settings, and seed 1, 2, 3 for the three repeats
  4. a machine problem stops the trial: what was done is saved, the bar is not scored, the exit code says so
  5. the command line: --list sends nothing; --only and --repeats are checked; a trial that misses the bar still
     ends normally (a result, not a fault); a Gemini profile is refused; --compare shows two results side by side
  6. YOUR test set data\checker_tests\b3_known_faults.json, if it is there: it loads, 12 parts, 6 good, 6 with a
     fault, F1-F3 critical (skipped, not failed, on a computer without it)
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_checker_trial.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.2.0  2026-12-04  CR 59: --setting (one trial's setting changes: sent, named, recorded, the list untouched, bad values
                   refused) and the part's own names under "added" (not an addition; a new overload or free text still
                   is); the verdict taken from the LINES (a mismatch is noted and counted on the card) (54 checks).
1.1.0  2026-12-04  CR 58: the answers use the checker's answer form version 2 (five check sections); a PASS with a line
                   not ok in ANY section, or with an addition, is not usable; a FAIL's additions count for the
                   right-reason guess. Independent review before CR 58: 'none' in added, a PASS that skips the
                   part's own lines, a FAIL backed by no line, the siblings in the prompt, a part bigger than the form (41 checks).
1.0.0  2026-12-04  new (CR 56).
"""

import io
import os
import sys
import json
import shutil
import tempfile
import contextlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REAL_DATA = HERE.parent / "data"
TMP = Path(tempfile.mkdtemp(prefix="checkertrial_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)
os.environ.pop("ORCHESTRATOR_PRACTICE", None)
TEST_LIST = {
    "format": "orchestrator model profiles 1",
    "profiles": {
        "code-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 16384, "num_predict": 2048,
                   "think": False, "temperature": 0.1, "timeout": 120},
        "make-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 32768, "num_predict": 8192,
                   "think": True, "temperature": 0.6, "timeout": 600},
        "check-b": {"provider": "ollama", "model": "checker-b:2b", "num_ctx": 4096, "num_predict": 1024,
                    "think": None, "temperature": 0.1, "timeout": 300},
        "check-c": {"provider": "ollama", "model": "checker-c:4b", "num_ctx": 8192, "num_predict": 1024,
                    "think": False, "temperature": 0.2, "timeout": 300},
        "cloud-1": {"provider": "gemini", "model": "cloud-model-1", "timeout": 90, "spacing": 12.0},
    },
    "roles": {"coder": "code-a", "local_planner": "make-a", "planner": ["cloud-1"], "reviewer": ["cloud-1"],
              "advisor": "cloud-1", "checker": "check-b"},
}
(TMP / "test_profiles.json").write_text(json.dumps(TEST_LIST), encoding="utf-8")
os.environ["ORCHESTRATOR_MODEL_PROFILES"] = str(TMP / "test_profiles.json")   # BEFORE the conductor files load

import conductor_config as cfg                     # noqa: E402
import local_planner_client as LP                  # noqa: E402
from engine import practice_link as PL            # noqa: E402
from engine import schemas                        # noqa: E402
from tree import stations                          # noqa: E402
import checker_trial as CT                         # noqa: E402

RESULTS = []
B = "checker-b:2b"
SENT = []                                           # every /api/chat request body, in order


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


def recording_transport(method, url, body, timeout):
    if url.endswith("/api/chat"):
        SENT.append(body)
    return PL.TRANSPORT_REAL(method, url, body, timeout)


PL.TRANSPORT_REAL = PL.transport
PL.transport = recording_transport                  # clients made from now on record what they send

# ------------------------------------------------------------------ a small made-up test set (2 good, 2 faults)
DESIGN = "# Tiny Program\n\nShows Hello world 3 times, one line per second, then closes after 3 s.\n"


def node(nid, name, acceptance):
    return {"id": nid, "name": name, "kind": "leaf", "purpose": f"the {name} part of the tiny program",
            "contract": {"provides": [f"{name}.Run()"], "needs": []}, "constraints": ["no window code"],
            "acceptance": acceptance, "owned_classes": [name]}


SET = {
    "format": "orchestrator checker test 1",
    "about": "made-up set of check_checker_trial.py",
    "designs": {"tiny": "DD/tiny.md"},
    "bar": {"critical_min_share": 0.66, "faults_caught_min": 2, "false_alarms_max": 0,
            "valid_answers_min_share": 0.95, "cut_offs_max": 0, "right_reason_min": 1},
    "pieces": [
        {"id": "G1", "design": "tiny", "expect": "PASS", "critical": False, "fault": "", "keywords": [],
         "node": node("N1.1", "TinyLogic", ["3 lines in all"])},
        {"id": "G2", "design": "tiny", "expect": "PASS", "critical": False, "fault": "", "keywords": [],
         "node": node("N1.2", "TinyWindow", ["closes after 3 s"])},
        {"id": "F1", "design": "tiny", "expect": "FAIL", "critical": True, "fault": "only 2 lines",
         "keywords": ["3 lines", "three"], "node": node("N1.1", "TinyLogic", ["2 lines in all"])},
        {"id": "F2", "design": "tiny", "expect": "FAIL", "critical": False, "fault": "closes after 2 s",
         "keywords": ["3 s"], "node": node("N1.2", "TinyWindow", ["closes after 2 s"])},
    ],
}


def v(ok, problem="", items=None, added=None, section="acceptance"):
    """(1.1.0) an answer in the form version 2: items go into one section (acceptance unless named)."""
    answer = {"acceptance": [{"item": "acceptance matches the design", "ok": True}],
              "constraints": [{"item": "no window code", "ok": True}],
              "parent_rules": [{"item": "keeps the design's rules", "ok": ok}], "texts": [], "added": added or [],
              "verdict": "PASS" if ok else "FAIL", "reason_code": "NONE" if ok else "CHECK_FAILED",
              "problem": problem, "hint": ""}
    if items is not None:
        answer[section] = items
    return answer


# seeds outer, parts inner: G1 G2 F1 F2 | G1 G2 F1 F2 | G1 G2 F1 F2
TRIAL = [
    {"model": B, "match": "check N1.1", "reply": v(True)},                                    # G1 correct
    {"model": B, "match": "check N1.2", "reply": v(False, "it does not close")},              # G2 false alarm
    {"model": B, "match": "check N1.1", "reply": v(False, "the design wants 3 lines")},       # F1 caught, reason
    {"model": B, "match": "check N1.2", "reply": v(True)},                                    # F2 missed
    {"model": B, "match": "check N1.1", "reply": v(True)},                                    # G1 correct
    {"model": B, "match": "check N1.2", "reply": v(True, items=[{"item": "closes", "ok": False}])},   # G2 slip
    {"model": B, "match": "check N1.1", "reply": v(False, "three lines are wanted")},         # F1 caught, reason
    {"model": B, "match": "check N1.2", "reply": v(False, "closes too early, at 3 s it should")},   # F2 caught
    {"model": B, "match": "check N1.1", "reply_text": "not json at all"},                     # G1 no answer
    {"model": B, "match": "check N1.2", "reply": v(True)},                                    # G2 correct
    {"model": B, "match": "check N1.1", "reply": v(False, "something is off")},              # F1 caught, no reason
    {"model": B, "match": "check N1.2", "reply": {"verdict": "MAYBE"}},                       # F2 outside the form
]

# a trial every part of which the checker gets right (bar met)
C = "checker-c:4b"
PERFECT = [
    {"model": C, "reply": v(True)}, {"model": C, "reply": v(True)},
    {"model": C, "reply": v(False, "3 lines are wanted")}, {"model": C, "reply": v(False, "it must close at 3 s")},
]


def write_set(name, data):
    (TMP / "checker_tests").mkdir(parents=True, exist_ok=True)
    path = TMP / "checker_tests" / f"{name}.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path


def script(name, answers):
    path = TMP / "practice" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"about": name, "answers": answers}, indent=1), encoding="utf-8")
    PL.start(path)
    return path


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = fn(*a, **k)
    return rc, out.getvalue()


def new_client(profile_name="check-b"):
    c = LP.LocalPlannerClient(profile=cfg.MODEL_PROFILES.profile(profile_name), say=lambda s: None)
    c.switch = None
    return c


def main() -> int:
    print(f"check_checker_trial 1.0.0   checker_trial {CT.TRIAL_VERSION}   conductor_config {cfg.CONFIG_VERSION}\n"
          f"Temporary workspace: {TMP}\n")
    saved = cfg.PRACTICE_SCRIPT
    cfg.PRACTICE_SCRIPT = "check_checker_trial"            # practice mode ON for every client made in this check
    try:
        (TMP / "DD").mkdir(parents=True, exist_ok=True)
        (TMP / "DD" / "tiny.md").write_text(DESIGN, encoding="utf-8")

        print("1. The test set is checked before anything is sent")
        good = CT.load_set(write_set("tiny", SET))
        check("a good set loads: 4 parts, its design document read", len(good["pieces"]) == 4
              and good["designs"]["tiny"][1] == DESIGN)
        broken = json.loads(json.dumps(SET))
        broken["pieces"][2]["fault"] = ""
        broken["pieces"][1]["id"] = "G1"
        broken["pieces"][3]["design"] = "nowhere"
        del broken["pieces"][0]["node"]["acceptance"]
        broken["bar"]["false_alarms_max"] = "one"
        broken["pieces"][1]["critical"] = True
        try:
            CT.load_set(write_set("broken", broken))
            check("a broken set is refused", False, "no TrialError")
        except CT.TrialError as e:
            text = str(e)
            check("a broken set is refused, naming every problem",
                  all(w in text for w in ("must name its planted 'fault'", "the id is used twice",
                                          "its design 'nowhere' is not in 'designs'", "acceptance",
                                          "'bar' must give a number", "only a part expected to FAIL can be critical")), text)
        wrong = dict(SET, format="something else")
        try:
            CT.load_set(write_set("wrong", wrong))
            check("a file in another form is refused", False, "no TrialError")
        except CT.TrialError as e:
            check("a file in another form is refused", "is not in the form" in str(e), str(e))

        print("2. A practice trial: outcomes, majority, bar")
        SENT.clear()
        script("trial", TRIAL)
        client = new_client()
        rc, out = quiet(CT.run_trial, good, client, 3)
        result = rc
        outcomes = [(a["piece"], a["outcome"]) for a in result["answers"]]
        check("12 answers: every part x every seed", len(outcomes) == 12 and not result["stopped"], str(outcomes))
        want = [("G1", "correct"), ("G2", "false alarm"), ("F1", "caught"), ("F2", "missed"),
                ("G1", "correct"), ("G2", "false alarm"), ("F1", "caught"), ("F2", "caught"),
                ("G1", "not usable"), ("G2", "correct"), ("F1", "caught"), ("F2", "not usable")]
        check("each answer judged as planned (the verdict of the LINES: a PASS with a line not ok is a FAIL; no JSON "
              "and outside the form are not usable)",
              outcomes == want, str(outcomes))
        notes = {(a["piece"], a["seed"]): a["note"] for a in result["answers"]}
        check("the notes say why an answer is not usable",
              "the checker said PASS, its lines say FAIL (acceptance: closes)" in notes[("G2", 2)]
              and "no answer (BAD_JSON)" in notes[("G1", 3)] and "outside the form" in notes[("F2", 3)], str(notes))
        hits = [(a["piece"], a["seed"]) for a in result["answers"] if a["reason_hit"]]
        check("the right-reason guess: keyword found twice for F1, not for the vague answer, F2 once",
              hits == [("F1", 1), ("F1", 2), ("F2", 2)], str(hits))
        s = CT.score(result)
        rows = {r["piece"]: r for r in s["rows"]}
        check("majority: F1 caught (3 of 3), F2 not (1 of 3), G1 right (2 of 3), G2 wrong (2 false alarms of 3)",
              rows["F1"]["majority_right"] and not rows["F2"]["majority_right"] and rows["G1"]["majority_right"]
              and rows["G2"]["majority_wrong"], str(rows))
        check("totals: 1 fault caught of 2, 1 false alarm by majority, usable 10 of 12, right reason 1",
              s["faults_caught"] == 1 and s["false_alarms"] == 1 and abs(s["usable_share"] - 10 / 12) < 1e-9
              and s["right_reason"] == 1, str({k: s[k] for k in ("faults_caught", "false_alarms", "usable_share",
                                                                 "right_reason")}))
        lines = [ok for ok, _ in s["bar_lines"]]
        check("the bar: critical F1 met, faults caught not met, false alarms not met, usable not met, no cut-off "
              "met, reason met; overall not met", s["complete"] and lines == [True, False, False, False, True, True]
              and s["bar_met"] is False and s["cut_offs"] == 0,
              str(s["bar_lines"]))
        rc2, card = quiet(CT.print_scorecard, result)
        check("(CR 59, review) the scorecard counts the checker's word against its lines (1 PASS by the checker that "
              "its lines make a FAIL)", "PASS by the checker, FAIL by its lines 1 of 12" in card
              and "FAIL by the checker, PASS by its lines 0 of 12" in card, card[-700:])
        check("the scorecard says DOES NOT MEET in plain words, with no red or yellow marker",
              "DOES NOT MEET the bar" in card and "[FAIL]" not in card and "FAILED" not in card
              and "ERROR" not in card and "WARNING" not in card, card[-600:])

        slip_c = CT.judge(SET["pieces"][0], v(True, items=[{"item": "no window code", "ok": False}],
                                             section="constraints"))
        slip_a = CT.judge(SET["pieces"][0], v(True, added=["saves a file"]))
        check("(CR 59) a PASS with a CONSTRAINT not ok, or with an ADDITION, is a FAIL by its lines (noted as a mismatch)",
              slip_c[0] == "false alarm" and "constraints: no window code" in slip_c[1]
              and slip_a[0] == "false alarm" and "added: saves a file" in slip_a[1], (slip_c, slip_a))
        empty = CT.judge(SET["pieces"][0], dict(v(True), parent_rules=[]))
        check("(1.1.0) an answer with no parent_rules line is outside the form (the 'what is missing' step is required)",
              empty[0] == "not usable" and "parent_rules" in empty[1], empty)
        none_added = CT.judge(SET["pieces"][0], v(True, added=["None", "nothing added."]))
        check("(review) 'None' or 'nothing added' in added is not an addition: the PASS stands",
              none_added == ("correct", ""), none_added)
        skipped = CT.judge(SET["pieces"][0], dict(v(True), constraints=[]))
        check("(review) a PASS that skips the part's own constraint is not usable",
              skipped[0] == "not usable" and "skipped some of the part's own lines: constraints (0 lines for 1" in skipped[1],
              skipped)
        big = dict(SET["pieces"][0], node=dict(SET["pieces"][0]["node"], constraints=[f"rule {i}" for i in range(12)]))
        capped = CT.judge(big, dict(v(True), constraints=[{"item": f"rule {i}", "ok": True} for i in range(10)]))
        check("(review) a part with more constraints than the form allows (12 > 10) can still PASS with 10 lines",
              capped == ("correct", ""), capped)
        bare = CT.judge(SET["pieces"][2], dict(v(False, "something"), parent_rules=[{"item": "x", "ok": True}]))
        check("(CR 59) a FAIL with no failed line and no addition is a PASS by its lines (noted as a mismatch)",
              bare[0] == "missed" and "the checker said FAIL, its lines say PASS (every line ok and nothing added)"
              in bare[1], bare)
        sib = [n["id"] for n in CT.siblings(good, good["pieces"][2])]
        check("(review) the siblings of F1 (N1.1) are the GOOD parts of its design with another id: N1.2",
              sib == ["N1.2"], sib)
        hit = CT.reason_hit(SET["pieces"][3], v(False, "something", added=["closes after 3 s twice"]))
        check("(1.1.0) the right-reason guess reads the additions too", hit is True)

        print("3. What is sent")
        bodies = list(SENT)
        seeds = [b["options"].get("seed") for b in bodies]
        check("seed 1, 2, 3 for the three repeats", seeds == [1] * 4 + [2] * 4 + [3] * 4, str(seeds))
        b0 = bodies[0]
        check("the tree's checker system text and the check answer form (structured output)",
              b0["messages"][0]["content"] == stations.CHECK_SYSTEM
              and b0["format"] == schemas.for_ollama(schemas.load("check_answer")))
        check("the design document goes with a part under the top node", "Tiny Program" in b0["messages"][1]["content"]
              and "THE PART TO CHECK" in b0["messages"][1]["content"])
        check("(review) the siblings are listed; the top node's placeholder acceptance is not shown as a parent rule",
              "ITS SIBLING PARTS" in b0["messages"][1]["content"] and "N1.2 TinyWindow" in b0["messages"][1]["content"]
              and "does everything the design document describes" not in b0["messages"][1]["content"],
              b0["messages"][1]["content"][:600])
        check("the profile's settings: window 4096, reply 1024, temperature 0.1, no thinking field",
              b0["options"].get("num_ctx") == 4096 and b0["options"].get("num_predict") == 1024
              and b0["options"].get("temperature") == 0.1 and "think" not in b0, str(b0["options"]))
        check("the result records the profile, its settings and the expected answers",
              result["profile"] == "check-b" and result["profile_settings"]["num_ctx"] == 4096
              and result["expected"] == {"G1": "PASS", "G2": "PASS", "F1": "FAIL", "F2": "FAIL"}
              and result["critical"] == ["F1"])

        script("cut", [{"model": B, "fail": "TRUNCATED"}, {"model": B, "fail": "CONTEXT_FULL"},
                       {"model": B, "fail": "EMPTY"}])
        result_cut, _ = quiet(CT.run_trial, good, new_client(), 3, ["F1"])
        cut = [(a["outcome"], a["note"].split(":")[0]) for a in result_cut["answers"]]
        check("a cut-off answer is never a verdict: TRUNCATED, CONTEXT_FULL and EMPTY are 'not usable' and the trial "
              "goes on", cut == [("not usable", "no answer (TRUNCATED)"), ("not usable", "no answer (CONTEXT_FULL)"),
                                 ("not usable", "no answer (EMPTY)")] and not result_cut["stopped"], str(cut))
        check("TRUNCATED and CONTEXT_FULL are marked cut off (EMPTY is not usable but not a cut-off)",
              [a["cut_off"] for a in result_cut["answers"]] == [True, True, False]
              and CT.score(result_cut)["cut_offs"] == 2)

        print("4. A machine problem stops the trial")
        script("stop", TRIAL[:2] + [{"model": B, "fail": "NETWORK"}])
        result_stop, _ = quiet(CT.run_trial, good, new_client(), 3)
        s_stop = CT.score(result_stop)
        check("stopped after 2 answers; the stop is recorded; the bar is not scored",
              len(result_stop["answers"]) == 2 and result_stop["stopped"].startswith("NETWORK")
              and not s_stop["complete"] and s_stop["bar_met"] is None, str(result_stop["stopped"]))

        print("5. The command line")
        write_set("tiny", SET)
        script("nothing", [])
        SENT.clear()
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--list"])
        check("--list shows the set and the bar and sends nothing", rc == 0 and "F1" in out and "The bar" in out
              and not SENT, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--only", "G1,X9"])
        check("--only with an unknown part: a plain [STOP], nothing sent",
              rc == 1 and "[STOP] --only names parts that are not in the set: X9" in out and not SENT, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--repeats", "0"])
        check("--repeats 0: a plain [STOP]", rc == 1 and "[STOP] --repeats must be from 1 to 10" in out, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "cloud-1"])
        check("a Gemini profile as checker: a plain [STOP], nothing sent",
              rc == 1 and "[STOP]" in out and "ollama" in out and not SENT, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "no_such_set"])
        check("an unknown test set: a plain [STOP]", rc == 1 and "[STOP] The test set" in out, out[-300:])
        script("trial", TRIAL)
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny"])
        saved_a = sorted((TMP / "checker_tests" / "results").glob("tiny_check-b_*.json"))
        check("a whole trial that misses the bar ends normally (exit 0) and saves its result",
              rc == 0 and "DOES NOT MEET the bar" in out and len(saved_a) == 1, out[-400:])
        script("perfect", PERFECT)
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "check-c", "--repeats", "1"])
        saved_b = sorted((TMP / "checker_tests" / "results").glob("tiny_check-c_*.json"))
        check("another checker profile, 1 repeat, every answer right: MEETS the bar",
              rc == 0 and "MEETS the bar" in out and "DOES NOT" not in out and len(saved_b) == 1, out[-400:])
        script("perfect_but_cut", PERFECT[:3] + [{"model": C, "fail": "TRUNCATED"}])
        rc, out_cut = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "check-c", "--repeats", "1"])
        check("ONE cut-off answer misses the bar (the user's rule: any cut-off must be fixed), and the card says so",
              rc == 0 and "not met  questions or answers cut off: 1 (at most 0" in out_cut
              and "CUT OFF: fix the setting" in out_cut and "DOES NOT MEET the bar" in out_cut, out_cut[-700:])
        rc, out = quiet(CT.main, ["checker_trial", "--compare", saved_a[0].name, str(saved_b[0])])
        f1 = [ln for ln in out.splitlines() if ln.strip().startswith("F1")]
        check("--compare shows the two side by side (F1: 3 of 3 right in A, 1 of 1 in B; A misses the bar, B meets it)",
              rc == 0 and "A = check-b" in out and "B = check-c" in out and len(f1) == 1
              and "3 of 3 right" in f1[0] and "1 of 1 right" in f1[0]
              and "A: DOES NOT MEET the bar" in out and "B: MEETS the bar" in out, out[-600:])
        script("stop", TRIAL[:1] + [{"model": B, "fail": "SERVER"}])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny"])
        check("a machine stop in a run: exit 1, the partial result saved, the bar not scored",
              rc == 1 and "the bar is not scored" in out and "[STOP] The trial stopped: SERVER" in out, out[-400:])
        rc, out = quiet(CT.main, ["checker_trial", "--compare", "no_such_result", "neither"])
        check("--compare with an unknown file: a plain [STOP]", rc == 1 and "[STOP] No result file" in out, out[-300:])

        print("7. (CR 59) --setting and the part's own names")
        own = CT.judge(SET["pieces"][0], v(True, added=["TinyLogic.Run()", "TinyLogic.Run", "TinyLogic"]))
        check("the part's own provided method (with or without its parameters) and its own class under 'added' do "
              "not count: the PASS stands", own == ("correct", ""), own)
        real_add = CT.judge(SET["pieces"][0], v(True, added=["TinyLogic.Run()", "saves the lines to a file"]))
        check("a real addition next to an own name still makes it a FAIL by its lines",
              real_add[0] == "false alarm" and "saves the lines to a file" in real_add[1]
              and "TinyLogic.Run()" not in real_add[1], real_add)
        for fake in ("TinyLogic.Run(string)", "TinyLogic.Run (also saves a file)", "TinyLogic.Run(int, bool)"):
            res = CT.judge(SET["pieces"][0], v(True, added=[fake]))
            check(f"(review) a changed parameter list or free text is still an addition: {fake}",
                  res[0] == "false alarm" and fake in res[1], res)
        spaced = CT.judge(SET["pieces"][0], v(True, added=["tinylogic.run( )", "TinyLogic.Run."]))
        check("(review) the own signature with other spacing or case, or a trailing dot, is not an addition",
              spaced == ("correct", ""), spaced)
        listed = (TMP / "test_profiles.json").read_bytes()
        SENT.clear()
        script("perfect_set", PERFECT)
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "check-c", "--repeats", "1",
                                  "--setting", "temperature=1.0", "--setting", "top_k=64", "--setting", "think=true"])
        saved_s = sorted((TMP / "checker_tests" / "results").glob("tiny_check-c_temperature_1.0*.json"))
        rec = json.loads(saved_s[0].read_text(encoding="utf-8")) if saved_s else {}
        opts = SENT[0]["options"] if SENT else {}
        check("--setting temperature=1.0, top_k=64, think=true: sent in every request, named and recorded",
              rc == 0 and len(SENT) == 4 and opts.get("temperature") == 1.0 and opts.get("top_k") == 64
              and SENT[0].get("think") is True and "THIS TRIAL only" in out
              and rec.get("profile") == "check-c+temperature=1.0,top_k=64,think=true"
              and rec.get("settings_set") == {"temperature": 1.0, "top_k": 64, "think": True}
              and rec.get("profile_settings", {}).get("temperature") == 1.0, (rc, opts, rec.get("profile"), out[-300:]))
        check("--setting leaves the profile list untouched", (TMP / "test_profiles.json").read_bytes() == listed)
        for bad, word in ((["--setting", "colour=red"], "KEY one of"), (["--setting", "temperature=hot"], "must be a number"),
                          (["--setting", "num_predict=9000"], "must be smaller than 'num_ctx'"),
                          (["--setting", "temperature=1", "--setting", "temperature=0.5"], "given twice")):
            SENT.clear()
            rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "check-c"] + bad)
            check(f"--setting refused before anything is sent: {' '.join(bad[1::2])}",
                  rc == 1 and "[STOP]" in out and word in out and not SENT, out[-300:])

        print("6. Your test set (data\\checker_tests\\b3_known_faults.json)")
        real = REAL_DATA / "checker_tests" / "b3_known_faults.json"
        if real.is_file() and (REAL_DATA / "DD" / "hello_window.md").is_file() \
                and (REAL_DATA / "DD" / "alphabet_adder.md").is_file():
            for name in ("hello_window.md", "alphabet_adder.md"):
                shutil.copy(REAL_DATA / "DD" / name, TMP / "DD" / name)
            b3 = CT.load_set(real)
            exp = [p["expect"] for p in b3["pieces"]]
            check("it loads: 12 parts, 6 good, 6 with a fault, F1-F3 critical",
                  len(exp) == 12 and exp.count("PASS") == 6 and exp.count("FAIL") == 6
                  and [p["id"] for p in b3["pieces"] if p.get("critical")] == ["F1", "F2", "F3"])
            sizes = []
            for p in b3["pieces"]:
                design_file, text = b3["designs"][p["design"]]
                parent = CT.top_node(design_file, text)
                prompt = "\n\n".join([f"THE PARENT {parent['id']}", text, json.dumps(CT.full_node(p["node"]))])
                sizes.append(len(stations.CHECK_SYSTEM) + len(prompt))
            check("every prompt is far below an 8K window (under 12,000 characters, about 4,000 tokens)",
                  max(sizes) < 12000, str(max(sizes)))
        else:
            print("  [OK ] skipped: no test set or design documents in the data folder on this computer")
    except Exception as e:                                   # a crash is a FAIL, not a traceback
        import traceback
        check("the check ran to the end", False, f"{type(e).__name__}: {e}\n{traceback.format_exc()}")
    finally:
        cfg.PRACTICE_SCRIPT = saved

    failed = [r for r in RESULTS if not r[1]]
    print()
    if failed:
        print(f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
    else:
        print(f"ALL {len(RESULTS)} CHECKS PASSED")
    try:
        shutil.rmtree(TMP)
    except Exception:
        pass
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_checker_trial", main))

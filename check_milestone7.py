r"""check_milestone7.py - self-check of the Gemini advice between rounds (run_engine.py 1.3.0), with a STAND-IN
Gemini and a stand-in Pinky. No API key is used, nothing is sent anywhere.

VERSION 1.0.3  (model texts harness -> orchestrator, CR 50; 1.0.2 harness -> orchestrator, CR 48; 1.0.1 help text for the new folder layout, CR 22; milestone 7)

Runs in a temporary workspace (its own database and folders); your real database and projects are NOT touched.

Usage (from C:\AI\Orchestrator\code):
    python check_milestone7.py          expect:  ALL nn CHECKS PASSED

What is checked
  1. The advice checks by code: good advice accepted and turned into plain lines; code refused (code block,
     statements, braces, declarations); too many lines; empty parts; the same advice as before refused; member
     names inside sentences allowed.
  2. The advisor: one second try with the reasons when refused; refused twice = no advice (with the reason);
     Gemini unusable (quota, no answer) = no advice (with the reason).
  3. The full 3+3+3 rule with the Gemini advisor: 9 counted tries, exactly 2 advice calls, tries 4-9 carry the
     advice, round 3 carries the SECOND advice, the step halts for the user, both pieces of advice stored with the
     model name.
  4. Gemini down at the end of round 1: the run stops, nothing more is counted (3 tries), the step waits; the next
     run asks again and continues with round 2.
  5. Machinery failure from Pinky during a round is still not counted and needs no advice.

CHANGELOG
---------
1.0.3  2026-12-03  CR 50 (rename harness -> orchestrator, texts the models read):
                   expects "REFUSED BY THE ORCHESTRATOR" in the second advice request (engine/advice 1.0.1).
                   No change in what the program does; the models read one word differently.
1.0.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.0  2026-11-26  new.
"""

import os
import sys
import json
import shutil
import tempfile
import contextlib
import io
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="m7check_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)          # must be set BEFORE the conductor files are imported
sys.path.insert(0, str(HERE))

with contextlib.redirect_stdout(io.StringIO()):
    import conductor_config as cfg                       # noqa: E402
import run_engine as RE                                  # noqa: E402
import gemini_client as GC                               # noqa: E402
from database_manager import DatabaseManager             # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


GOOD = {"cause": "IsFinished returns false when linesShown equals 10.",
        "advice": ["IsFinished must return true when linesShown is 10 or more.",
                   "Keep GetLineText(int) unchanged; only the comparison in IsFinished is wrong."]}
GOOD2 = {"cause": "The comparison still uses greater-than instead of greater-than-or-equal.",
         "advice": ["Compare linesShown with 10 using greater-than-or-equal, so exactly 10 counts as finished."]}


class FakeClient:
    """Stands in for GeminiClient: gives the scripted replies in order; GeminiError items are raised."""

    def __init__(self, replies, model="gemini-3.5-flash-lite"):
        self.replies = list(replies)
        self.model = model
        self.calls = []

    def generate_json(self, system, prompt, purpose="", **kw):
        self.calls.append({"system": system, "prompt": prompt, "purpose": purpose})
        item = self.replies.pop(0) if self.replies else GC.GeminiError("EMPTY", "script ran out")
        if isinstance(item, GC.GeminiError):
            raise item
        return item


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = fn(*a, **k)
    return result, buf.getvalue()


def failed_answer(payload):
    return {"status": "FAILED", "error_kind": "TESTS_FAILED", "message": "1 of 3 tests failed",
            "feedback_text": "IsFinished(10): expected True, got False", "code": "class Bad {}",
            "stage_reached": "TEST", "timings_ms": {}, "model_name": "fake", "worker_version": "FAKE"}


def new_engine(db, advisor, answer=failed_answer):
    sent = []
    eng = RE.RunEngine(db, hosts=["fake"], port=1, advisor=advisor,
                       verifier=lambda *a, **k: {"status": "PASSED", "stage": "WINDOWS_BUILD", "message": "", "ms": 1})
    eng.find = lambda hosts, port, timeout: ("fake", "")

    def post(host, port, payload, timeout):
        sent.append(payload)
        return answer(payload)
    eng.post = post
    return eng, sent


def new_step(db, name):
    pid = db.create_project(name, str(cfg.PROJECTS_DIR / name))
    [sid] = db.enqueue_pipeline_steps(pid, [{"step_order": 1, "step_name": "HelloLogic", "class_name": "HelloLogic",
                                              "namespace": "HelloWindowApp", "filename": "HelloLogic.cs",
                                              "unit_type": "CLASS",
                                              "spec_prompt": "Write the class HelloLogic ... IsFinished(int linesShown)"}])
    return pid, sid


def main() -> int:
    print(f"Temporary workspace: {TMP}\n")

    # =========================================================== 1. advice checks
    print("1. the advice checks by code")
    text, probs = RE.advice_from_reply(GOOD)
    check("good advice accepted and turned into plain lines", probs == [] and text.startswith("Likely cause: ")
          and "\n- IsFinished must return true" in text, (probs, text))
    cases = [
        ("a code block", {"cause": "x is wrong.", "advice": ["Use this:\n```csharp\nreturn n >= 10;\n```"]},
         "looks like code"),
        ("a statement ending with ';'", {"cause": "wrong check.", "advice": ["return linesShown >= 10;"]},
         "looks like code"),
        ("braces", {"cause": "property wrong.", "advice": ["Write it as public int Max { get; }"]}, "looks like code"),
        ("a declaration line", {"cause": "missing field.", "advice": ["private int linesShown = 0"]}, "looks like code"),
        ("an if statement", {"cause": "wrong test.", "advice": ["if (linesShown >= 10) return true"]}, "looks like code"),
        ("a lambda arrow", {"cause": "wrong.", "advice": ["Use n => n + 1 for the counter."]}, "looks like code"),
        ("too many lines", {"cause": "many things.", "advice": [f"Fix part {i} of the check." for i in range(12)]},
         "at most 10"),
        ("no cause", {"cause": "", "advice": ["Fix IsFinished."]}, "'cause' is empty"),
        ("no advice lines", {"cause": "IsFinished is wrong.", "advice": []}, "list of 1 to 10"),
        ("not an object", ["advice"], "one JSON object"),
    ]
    for title, data, expect in cases:
        _, probs = RE.advice_from_reply(data)
        check(f"refused: {title}", any(expect in p for p in probs), probs)
    text1, _ = RE.advice_from_reply(GOOD)
    _, probs = RE.advice_from_reply(GOOD, refuse=(text1,))
    check("refused: the same advice as the round before", any("SAME advice" in p for p in probs), probs)
    _, probs = RE.advice_from_reply({"cause": "GetLineText(int) is never called.",
                                     "advice": ["Call logic.GetLineText(linesShown) when a tick adds a line.",
                                                "Return true when linesShown is 10 or more."]})
    check("member names and calls inside sentences are allowed", probs == [], probs)

    # =========================================================== 2. the advisor
    print("2. the advisor: second try, refusals, Gemini unusable")
    step = {"step_id": 1, "step_name": "HelloLogic"}
    fc = FakeClient([{"cause": "x.", "advice": ["return linesShown >= 10;"]}, GOOD])
    adv = RE.GeminiAdvisor(client=fc)
    text, out = quiet(adv.get_advice, step, 1, "REQUEST TEXT")
    check("code in the first answer: refused, second try accepted", text and text.startswith("Likely cause:")
          and len(fc.calls) == 2, out)
    check("the second try tells Gemini why it was refused", "REFUSED BY THE ORCHESTRATOR" in fc.calls[1]["prompt"]
          and "looks like code" in fc.calls[1]["prompt"])
    check("the advice is shown on screen", "Advice from gemini-3.5-flash-lite:" in out and "IsFinished must" in out)
    check("the system text says words only, no code", "NO CODE" in fc.calls[0]["system"]
          and "ONE JSON object" in fc.calls[0]["system"])
    check("the advisor is named after the model", adv.name == "gemini-3.5-flash-lite")
    fc = FakeClient([{"cause": "", "advice": []}, {"cause": "", "advice": []}])
    adv = RE.GeminiAdvisor(client=fc)
    text, _ = quiet(adv.get_advice, step, 1, "REQUEST")
    check("refused twice: no advice, reason given", text is None and "refused twice" in adv.last_error
          and len(fc.calls) == 2)
    fc = FakeClient([GC.GeminiError("QUOTA", "429 per day")])
    adv = RE.GeminiAdvisor(client=fc)
    text, _ = quiet(adv.get_advice, step, 1, "REQUEST")
    check("Gemini out of quota: no advice, reason names QUOTA, no second call", text is None and "QUOTA" in adv.last_error
          and len(fc.calls) == 1)

    # =========================================================== 3. the full 3+3+3 rule
    print("3. the full 3+3+3 rule with the Gemini advisor")
    with contextlib.redirect_stdout(io.StringIO()):
        db = DatabaseManager()
    pid, sid = new_step(db, "m7_rule")
    fc = FakeClient([GOOD, GOOD2])
    eng, sent = new_engine(db, RE.GeminiAdvisor(client=fc))
    result, out = quiet(eng.run_one_step, pid)
    att = [a for a in db.get_attempts(sid) if a["status"] in ("FAILED", "PASSED")]
    check("9 counted tries, then HALTED for the user", result == RE.STEP_HALTED and len(att) == 9
          and db.count_code_attempts(sid) == 9, (result, len(att)))
    check("exactly 2 advice calls (after round 1 and after round 2)", len(fc.calls) == 2
          and "after round 1" in fc.calls[0]["purpose"] and "after round 2" in fc.calls[1]["purpose"],
          [c["purpose"] for c in fc.calls])
    g = [p.get("guidance", "") for p in sent]
    t1, _ = RE.advice_from_reply(GOOD)
    t2, _ = RE.advice_from_reply(GOOD2)
    check("tries 1-3 without advice, 4-6 with the first, 7-9 with the second",
          g[:3] == ["", "", ""] and g[3:6] == [t1] * 3 and g[6:9] == [t2] * 3, g)
    check("the second request lists the first advice as already given", "ADVICE ALREADY GIVEN" in fc.calls[1]["prompt"]
          and "IsFinished must return true" in fc.calls[1]["prompt"])
    guid = db.get_all_guidance(sid)
    check("both pieces of advice stored, with the model name and Gemini's raw reply",
          len(guid) == 2 and all("gemini-3.5-flash-lite" in str(x.get("model_name")) for x in guid)
          and '"cause"' in str(guid[0].get("raw_response")), guid)
    check("the request carries the specification, the last code and the exact error",
          "Write the class HelloLogic" in fc.calls[0]["prompt"] and "class Bad {}" in fc.calls[0]["prompt"]
          and "expected True, got False" in fc.calls[0]["prompt"])

    # =========================================================== 4. Gemini down at the end of round 1
    print("4. Gemini down when advice is needed: stop, nothing counted, next run asks again")
    pid, sid = new_step(db, "m7_down")
    fc = FakeClient([GC.GeminiError("SERVER", "503 overloaded")])
    eng, sent = new_engine(db, RE.GeminiAdvisor(client=fc))
    result, out = quiet(eng.run_one_step, pid)
    check("STOPPED after round 1 with the reason; 3 tries counted; step waiting again",
          result == RE.STEP_STOPPED and db.count_code_attempts(sid) == 3
          and db.get_step(sid)["status"] == "PENDING" and "[STOP] No advice: Gemini could not be used: [SERVER]" in out,
          out[-400:])
    events = [e for e in db.get_step_audit_trail(sid) if e.get("action_type") == "ADVICE_FAILED"]
    check("the failure is in the audit log (ADVICE_FAILED)", len(events) == 1, events)
    fc2 = FakeClient([GOOD, GOOD2])
    eng2, sent2 = new_engine(db, RE.GeminiAdvisor(client=fc2))
    result, out = quiet(eng2.run_one_step, pid)
    check("the next run asks for the same advice again, then rounds 2 and 3 run (9 in total, halted)",
          result == RE.STEP_HALTED and db.count_code_attempts(sid) == 9 and len(fc2.calls) == 2
          and "after round 1" in fc2.calls[0]["purpose"], (result, db.count_code_attempts(sid)))

    # =========================================================== 5. Pinky machinery failure
    print("5. a Pinky machinery failure is not counted and needs no advice")
    pid, sid = new_step(db, "m7_infra")
    fc = FakeClient([GOOD])
    eng, sent = new_engine(db, RE.GeminiAdvisor(client=fc),
                           answer=lambda p: {"status": "INFRA_ERROR", "error_kind": "WORKER_BUSY", "message": "busy"})
    result, out = quiet(eng.run_one_step, pid)
    check("INFRA_ERROR: STOPPED, 0 tries counted, no advice asked", result == RE.STEP_STOPPED
          and db.count_code_attempts(sid) == 0 and fc.calls == [], (result, db.count_code_attempts(sid)))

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
        print(f"(could not remove the temporary folder {TMP}; it is safe to delete)")
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_milestone7", main))

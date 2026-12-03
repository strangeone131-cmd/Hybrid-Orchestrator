r"""check_milestone4.py - self-check of the run engine against a FAKE Pinky (milestone 4).

VERSION 1.1.1  (harness -> orchestrator, CR 48; 1.1.0 model check before a run, CR 45; 1.0.4 help text for the new folder layout, CR 22; milestone 4 of the rebuild)

Runs entirely on this computer: a small fake Pinky worker is started on 127.0.0.1, and a temporary
workspace (its own database and folders) is used. Your real database, projects and Pinky are NOT touched.

Usage (from C:\AI\Orchestrator\code):
    python check_milestone4.py          expect:  ALL nn CHECKS PASSED

What is checked: success and commit; the 3+3+3 rule with exactly 2 pieces of advice; machinery errors not
counted (error answer, Pinky unreachable, Ctrl+C); the Main rule; context files and test file sent;
stop-and-resume while waiting for advice; --retry-step; the advice file handling; feedback tidying;
(1.1.0) the model check before a run, against a FAKE Ollama (loaded, not loaded, 0% on the card, no answer).

CHANGELOG
---------
1.1.1  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.1.0  2026-12-03  checks for run_engine 1.8.0 / pinky_link 1.1.0 (CR 45): the model check before a run, against a
                   fake Ollama on 127.0.0.1 (no real Pinky): already loaded (96% on the card: goes ahead), not loaded
                   (load asked with the model, keep_alive -1 and Pinky's context), 0% on the card (stop), Ollama not
                   answering (stop); a stopped check sends nothing to Pinky; --force-code skips it. Earlier checks
                   unchanged.
1.0.4  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.3  2026-11-26  only change: every run is also written to logs\<script>_<date_time>.log and logs\run_history.log (run_log.py).
1.0.2  2026-11-24  milestone 5: the engine now runs a Windows check after Pinky's SUCCESS. These milestone 4 checks
                   replace it with a stand-in that always passes (the Windows check has its own file,
                   check_milestone5.py), so they still test only the counting and the Pinky side.
1.0.1  2026-11-24  checks for run_engine 1.0.1: repeated advice refused, test feedback keeps every line,
                   status shows (finished)/(halted).
1.0.0  2026-11-24  new.
"""

import os
import sys
import json
import time
import shutil
import tempfile
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="m4check_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)          # must be set BEFORE the conductor files are imported
sys.path.insert(0, str(HERE))

import conductor_config as cfg                           # noqa: E402
from database_manager import DatabaseManager             # noqa: E402
import run_engine as RE                                  # noqa: E402
import add_test_step as AT                               # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


# ------------------------------------------------------------------ fake Pinky
GOOD = "namespace HelloApp;\npublic class Greeter\n{\n    public string Greet(string? n) => \"x\";\n}\n"
GOOD_MAIN = "namespace HelloApp;\npublic class Program\n{\n    public static void Main(string[] a) { }\n}\n"
WITH_MAIN = ("namespace HelloApp;\npublic class Greeter\n{\n    public static void Main(string[] a) { }\n"
             "    public string Greet(string? n) => \"x\";\n}\n")


class Fake:
    script = []          # list of answers to give, in order; the last one repeats
    received = []        # requests received
    health_busy = False


def answer(status, kind="", code=GOOD, feedback="error CS1002: ; expected\nerror CS1002: ; expected", **extra):
    a = {"status": status, "error_kind": kind, "message": f"{status} {kind}", "feedback_text": feedback,
         "code": code, "stage_reached": "BUILD", "build_output": "full build log", "test_output": "",
         "tests_run": False, "tests_passed": 0, "tests_failed": 0,
         "timings_ms": {"generation": 10, "build": 20, "test": 0},
         "model_name": "fake-model", "worker_version": "FAKE"}
    if status == "SUCCESS":
        a["feedback_text"] = ""
    a.update(extra)
    return a


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send({"status": "HEALTHY", "busy": Fake.health_busy, "worker_version": "FAKE"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.received.append(body)
        idx = min(len(Fake.received) - 1, len(Fake.script) - 1)
        resp = dict(Fake.script[idx])
        resp["attempt_id"] = body.get("attempt_id")
        self._send(resp)


class FakeOllama:
    """(1.1.0) a pretend Ollama: /api/ps answers from 'loaded'; /api/generate 'loads' the model."""
    loaded = []          # the /api/ps model list
    load_as = None       # the entry a load puts into 'loaded'
    generate_calls = []


class OllamaHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send({"models": list(FakeOllama.loaded)})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOllama.generate_calls.append((self.path, body))
        if FakeOllama.load_as is not None:
            FakeOllama.loaded = [FakeOllama.load_as]
        self._send({"model": body.get("model"), "response": "", "done": True})


def ps_entry(name, size, vram):
    return {"name": name, "model": name, "size": size, "size_vram": vram}


class FakeAdvisor:
    name = "fake-advisor"

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def get_advice(self, step, finished_round, request_text, refuse=()):
        self.calls.append((finished_round, request_text))
        return self.answers.pop(0) if self.answers else None


def new_project(db, name, steps):
    pid = db.create_project(name, str(cfg.PROJECTS_DIR / name))
    ids = db.enqueue_pipeline_steps(pid, steps)
    for prev, cur in zip(ids, ids[1:]):
        db.set_step_prerequisites(cur, [prev])
    return pid, ids


def windows_always_passes(unit_type, filename, code, context_files, test_code="", test_filename="", label=""):
    return {"status": "PASSED", "stage": "WINDOWS_TEST" if test_code else "WINDOWS_BUILD", "kind": "",
            "message": "stand-in Windows check", "feedback": "", "build_output": "", "test_output": "",
            "run_output": "", "run_exit_code": None, "tests_passed": 0, "tests_failed": 0, "ms": 1}


def engine(db, port, advisor=None, **kw):
    kw.setdefault("verifier", windows_always_passes)
    return RE.RunEngine(db, hosts=["127.0.0.1"], port=port, advisor=advisor or FakeAdvisor([]),
                        probe_timeout=2, attempt_timeout=10, **kw)


def run_quiet(fn, *a, **k):
    """Run while hiding the engine's screen output (keeps the check list readable)."""
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = fn(*a, **k)
    return result, buf.getvalue()


def main() -> int:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    db = DatabaseManager()
    print(f"Temporary workspace: {TMP}\nFake Pinky on 127.0.0.1:{port}\n")

    # 1. success first try ------------------------------------------------------------------------
    print("1. Success on the first try")
    Fake.script, Fake.received = [answer("SUCCESS", tests_run=True, tests_passed=5)], []
    pid, (sid,) = new_project(db, "c_success", [AT.greeter_step()])
    res, _ = run_quiet(engine(db, port).run_project, pid)
    st = db.get_step(sid)
    att = db.get_attempts(sid)
    cls = db.get_class_by_id_or_name(project_id=pid, class_name="Greeter")
    src = cfg.PROJECTS_DIR / "c_success" / "src" / "Greeter.cs"
    check("run reports nothing left to do", res == RE.STEP_NONE, res)
    check("step COMPLETED", st["status"] == "COMPLETED", st["status"])
    check("one attempt, PASSED, round 1 try 1",
          len(att) == 1 and att[0]["status"] == "PASSED" and (att[0]["round_no"], att[0]["try_no"]) == (1, 1))
    check("file written to src", src.exists() and "class Greeter" in src.read_text())
    check("class COMMITTED with hash and size", cls and cls["status"] == "COMMITTED" and len(cls["file_hash"]) == 64
          and cls["file_size_bytes"] > 0)
    req = Fake.received[0]
    check("test file sent (xUnit, 5 tests)", "[Fact]" in req["test_code"] and req["test_code"].count("[Fact]") == 5
          and req["test_filename"] == "GreeterTests.cs")
    check("request carries class, namespace, unit type, framework",
          (req["class_name"], req["namespace"], req["unit_type"], req["target_framework"]) ==
          ("Greeter", "HelloApp", "CLASS", "net8.0"))
    check("first try sends no previous code/error/advice",
          req["previous_code"] == "" and req["last_error"] == "" and req["guidance"] == "")
    check("staging emptied after commit", not (cfg.PROJECTS_DIR / "c_success" / "staging" / "Greeter.cs").exists())

    # 2. the 3 + 3 + 3 rule ----------------------------------------------------------------------
    print("2. Always failing: 3 tries, advice, 3 tries, advice, 3 tries, stop")
    Fake.script, Fake.received = [answer("FAILED", "BUILD_FAILED", code="BAD CODE v1")], []
    pid, (sid,) = new_project(db, "c_rule", [AT.greeter_step()])
    adv = FakeAdvisor(["ADVICE ONE", "ADVICE TWO"])
    res, out = run_quiet(engine(db, port, advisor=adv).run_project, pid)
    att = db.get_attempts(sid)
    order = [(a["round_no"], a["try_no"]) for a in att]
    check("result HALTED", res == RE.STEP_HALTED, res)
    check("exactly 9 tries sent", len(Fake.received) == 9, len(Fake.received))
    check("rounds/tries in order 1-1 ... 3-3", order == [(r, t) for r in (1, 2, 3) for t in (1, 2, 3)], order)
    check("all 9 recorded FAILED and counted", db.count_code_attempts(sid) == 9 and all(a["status"] == "FAILED" for a in att))
    check("advice asked exactly twice, after rounds 1 and 2", [c[0] for c in adv.calls] == [1, 2], adv.calls and [c[0] for c in adv.calls])
    g = [r["guidance"] for r in Fake.received]
    check("round 1 without advice, round 2 with advice 1, round 3 with advice 2",
          g == [""] * 3 + ["ADVICE ONE"] * 3 + ["ADVICE TWO"] * 3, g)
    check("tries 2..9 carry previous code and error",
          all(r["previous_code"] == "BAD CODE v1" and "CS1002" in r["last_error"] for r in Fake.received[1:]))
    check("repeated error lines sent only once", Fake.received[1]["last_error"].count("CS1002") == 1,
          Fake.received[1]["last_error"])
    check("step HALTED_TRIAGE and breaker tripped",
          db.get_step(sid)["status"] == "HALTED_TRIAGE" and db.get_circuit_breaker(sid)["is_tripped"] == 1)
    check("2 pieces of advice stored", len(db.get_all_guidance(sid)) == 2)
    req2 = adv.calls[1][1]
    check("advice request has spec, last code, error, earlier advice, 'no code' rule",
          "Write the class Greeter" in req2 and "BAD CODE v1" in req2 and "CS1002" in req2
          and "ADVICE ONE" in req2 and "Do NOT write code" in req2)
    check("round/try numbers sent to Pinky match", [(r["round_no"], r["try_no"]) for r in Fake.received] == order)

    # 3. retry-step: fresh 9 tries, old advice not reused -------------------------------------------
    print("3. --retry-step after a halt")
    eng = engine(db, port, advisor=FakeAdvisor(["NEW ADVICE"]))
    run_quiet(eng.retry_step, sid)
    pos = db.get_attempt_position(sid)
    check("counters back to round 1 try 1, step PENDING",
          (pos["round_no"], pos["try_no"], db.get_step(sid)["status"]) == (1, 1, "PENDING"))
    Fake.script, Fake.received = [answer("FAILED", "TESTS_FAILED", code="BAD v2")] * 3 + [answer("SUCCESS")], []
    res, _ = run_quiet(eng.run_project, pid)
    check("new cycle: first try has no old code/advice",
          Fake.received[0]["previous_code"] == "" and Fake.received[0]["guidance"] == "")
    check("new cycle asks for NEW advice (old advice not reused)", Fake.received[3]["guidance"] == "NEW ADVICE",
          Fake.received[3]["guidance"] if len(Fake.received) > 3 else "too few requests")
    check("history kept: 9 old + 4 new tries", len(db.get_attempts(sid)) == 13, len(db.get_attempts(sid)))
    check("step COMPLETED after retry", db.get_step(sid)["status"] == "COMPLETED")

    # 4. machinery error answer: recorded, not counted, stop ----------------------------------------
    print("4. Machinery error from Pinky (INFRA_ERROR)")
    Fake.script, Fake.received = [answer("FAILED", "BUILD_FAILED"), answer("INFRA_ERROR", "OLLAMA_UNREACHABLE")], []
    pid, (sid,) = new_project(db, "c_infra", [AT.greeter_step()])
    res, _ = run_quiet(engine(db, port).run_project, pid)
    att = db.get_attempts(sid)
    pos = db.get_attempt_position(sid)
    check("run STOPPED after the machinery error", res == RE.STEP_STOPPED and len(Fake.received) == 2, res)
    check("attempt recorded as INFRA_ERROR", att[-1]["status"] == "INFRA_ERROR" and "OLLAMA_UNREACHABLE" in att[-1]["failure_summary"])
    check("only the real failure counted (1)", db.count_code_attempts(sid) == 1)
    check("next try is still round 1 try 2", (pos["round_no"], pos["try_no"]) == (1, 2), pos)
    check("step back to PENDING", db.get_step(sid)["status"] == "PENDING")
    Fake.script, Fake.received = [answer("SUCCESS")], []
    res, _ = run_quiet(engine(db, port).run_project, pid)
    check("re-run continues at round 1 try 2 with the previous code",
          (Fake.received[0]["round_no"], Fake.received[0]["try_no"]) == (1, 2) and Fake.received[0]["previous_code"] == GOOD)

    # 5. Pinky unreachable ---------------------------------------------------------------------------
    print("5. Pinky unreachable / busy")
    pid, (sid,) = new_project(db, "c_offline", [AT.greeter_step()])
    dead = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    dead_port = dead.server_address[1]
    dead.server_close()                                   # nothing listens on this port now
    res, out = run_quiet(engine(db, dead_port).run_project, pid)
    check("run STOPPED", res == RE.STEP_STOPPED, res)
    check("nothing recorded, nothing counted, step still PENDING",
          len(db.get_attempts(sid)) == 0 and db.get_step(sid)["status"] == "PENDING")
    check("plain message shown", "did not answer on any address" in out)
    Fake.health_busy = True
    res, out = run_quiet(engine(db, port).run_project, pid)
    Fake.health_busy = False
    check("busy Pinky: STOPPED, nothing recorded", res == RE.STEP_STOPPED and len(db.get_attempts(sid)) == 0
          and "busy" in out)

    # 6. Ctrl+C while waiting ----------------------------------------------------------------------------
    print("6. Ctrl+C while waiting for Pinky")
    eng = engine(db, port)

    def interrupted(*a, **k):
        raise KeyboardInterrupt
    eng.post = interrupted
    res, _ = run_quiet(eng.run_project, pid)
    att = db.get_attempts(sid)
    check("STOPPED, attempt INFRA_ERROR (not counted), step PENDING",
          res == RE.STEP_STOPPED and att[-1]["status"] == "INFRA_ERROR" and db.count_code_attempts(sid) == 0
          and db.get_step(sid)["status"] == "PENDING")

    # 7. the Main rule -------------------------------------------------------------------------------
    print("7. Conductor's own code checks")
    Fake.script, Fake.received = [answer("SUCCESS", code=WITH_MAIN), answer("SUCCESS")], []
    pid, (sid,) = new_project(db, "c_main", [AT.greeter_step()])
    res, _ = run_quiet(engine(db, port).run_project, pid)
    att = db.get_attempts(sid)
    check("library class with Main is FAILED at RULE_CHECK and counted",
          att[0]["status"] == "FAILED" and att[0]["stage_reached"] == "RULE_CHECK")
    check("the next try is told to remove Main", "must NOT contain a Main" in Fake.received[1]["last_error"])
    check("then passes", res == RE.STEP_NONE and att[1]["status"] == "PASSED")
    check("rule: entry point without Main fails",
          RE.check_code_rules("public class Program { }", "ENTRY_POINT", "Program") != "")
    check("rule: entry point with Main passes", RE.check_code_rules(GOOD_MAIN, "ENTRY_POINT", "Program") == "")
    check("rule: wrong class name fails", RE.check_code_rules(GOOD, "CLASS", "Welcomer") != "")
    check("rule: record type accepted", RE.check_code_rules("public record Point(int X);", "RECORD", "Point") == "")

    # 8. two steps: context and entry point --------------------------------------------------------------
    print("8. Two steps: finished class sent as context to the entry point")
    Fake.script, Fake.received = [answer("SUCCESS"), answer("SUCCESS", code=GOOD_MAIN)], []
    pid, ids = new_project(db, "c_hello", AT.scenario_steps("hello"))
    res, _ = run_quiet(engine(db, port).run_project, pid)
    r1, r2 = Fake.received
    check("both steps COMPLETED in order", [db.get_step(i)["status"] for i in ids] == ["COMPLETED"] * 2
          and r1["class_name"] == "Greeter" and r2["class_name"] == "Program")
    check("step 2 receives Greeter.cs as context", [c["filename"] for c in r2["context_files"]] == ["Greeter.cs"]
          and "class Greeter" in r2["context_files"][0]["code"])
    check("step 2 is told the existing type", "HelloApp.Greeter" in r2["dependency_signatures"])
    check("entry point gets no test file", r2["test_code"] == "" and r2["unit_type"] == "ENTRY_POINT")
    check("step 1 gets no context", r1["context_files"] == [])

    # 9. stop while waiting for advice, resume later ---------------------------------------------------
    print("9. Stop while waiting for advice, then resume")
    Fake.script, Fake.received = [answer("FAILED", "BUILD_FAILED")], []
    pid, (sid,) = new_project(db, "c_resume", [AT.greeter_step()])
    adv = FakeAdvisor([])                                   # returns None = user typed S
    res, _ = run_quiet(engine(db, port, advisor=adv).run_project, pid)
    pos = db.get_attempt_position(sid)
    check("stopped after 3 tries while waiting for advice", res == RE.STEP_STOPPED and len(Fake.received) == 3
          and adv.calls and adv.calls[0][0] == 1)
    check("step PENDING, next is round 2 try 1, no advice stored",
          db.get_step(sid)["status"] == "PENDING" and (pos["round_no"], pos["try_no"]) == (2, 1)
          and not db.get_all_guidance(sid))
    Fake.script, Fake.received = [answer("SUCCESS")], []
    adv2 = FakeAdvisor(["LATE ADVICE"])
    res, _ = run_quiet(engine(db, port, advisor=adv2).run_project, pid)
    check("resume asks for round-1 advice first, then sends round 2 try 1 with it",
          [c[0] for c in adv2.calls] == [1] and Fake.received[0]["guidance"] == "LATE ADVICE"
          and (Fake.received[0]["round_no"], Fake.received[0]["try_no"]) == (2, 1))

    # 10. the manual advice relay (file handling) -----------------------------------------------------
    print("10. Manual advice relay: request file, reply file, checks")
    folder = TMP / "advice_test"
    folder.mkdir()
    (folder / RE.ADVICE_REPLY_NAME).write_text("STALE OLD ADVICE")
    reply = folder / RE.ADVICE_REPLY_NAME
    script = []

    def fake_input(prompt):
        step_no = len(script)
        script.append(step_no)
        if step_no == 0:
            return ""                                        # Enter before anything was written
        if step_no == 1:
            reply.write_text("Use ```code``` here")         # contains code: refused
            return ""
        if step_no == 2:
            reply.write_text("   ")                          # empty: refused
            return ""
        reply.write_text("Trim the name before checking it.\nReturn stranger for blank names.")
        return ""
    ma = RE.ManualAdvisor(folder, ask=fake_input)
    step = {"step_id": 7, "step_name": "Greeter"}
    text, out = run_quiet(ma.get_advice, step, 1, "REQUEST TEXT")
    check("request file written", (folder / "advice_request_step7_round1.txt").read_text() == "REQUEST TEXT")
    check("stale reply file put aside, not used", text != "STALE OLD ADVICE"
          and any(p.name.startswith("advice_reply_unused_") for p in folder.iterdir()))
    check("missing / code / empty replies refused, good one accepted",
          text == "Trim the name before checking it.\nReturn stranger for blank names." and len(script) == 4)
    check("reply renamed so it cannot be used twice", not reply.exists()
          and (folder / "advice_reply_step7_round1.txt").exists())
    ma_stop = RE.ManualAdvisor(folder, ask=lambda p: "s")
    text, _ = run_quiet(ma_stop.get_advice, step, 2, "R2")
    check("typing S stops (returns nothing)", text is None)

    # 11. feedback tidying, status display, helper ---------------------------------------------------
    print("11. Small parts")
    fb = RE.tidy_feedback("a\na\n\n  \u2191 (pos 7)\nb\n" + "\n".join(f"line {i}" for i in range(40)), max_lines=5)
    check("tidy_feedback: duplicates and arrow lines dropped, trimmed with a note",
          fb.splitlines()[:3] == ["a", "b", "line 0"] and "more lines not shown" in fb, fb)
    _, out = run_quiet(RE.show_status, db, db.get_project(project_name="c_rule")["project_id"])
    check("status display lists 13 tries for c_rule", out.count("try #") == 13, out.count("try #"))
    run_quiet(AT.create, db, "broken", False)
    check("add_test_step broken: project and broken file created",
          db.get_project(project_name="m4_broken") is not None and (cfg.TOOLS_DIR / "m4_broken_greeter.cs").exists())
    run_quiet(AT.create, db, "badname", False)
    bad = db.get_project_steps(db.get_project(project_name="m4_badname")["project_id"])
    check("add_test_step badname: step without tests", bad[0]["class_name"] == "Bad Name" and bad[0]["test_cases"] == [])
    pid_b = db.get_project(project_name="m4_broken")["project_id"]
    (cfg.PROJECTS_DIR / "m4_broken" / "src").mkdir(parents=True, exist_ok=True)
    (cfg.PROJECTS_DIR / "m4_broken" / "src" / "Old.cs").write_text("old")
    run_quiet(AT.create, db, "broken", True)
    check("--replace backs up src and starts again",
          any(p.name.endswith("_m4_broken_src") for p in cfg.BACKUPS_DIR.iterdir())
          and len(db.get_project_steps(pid_b)) == 1)

    # 12. fixes in 1.0.1 ----------------------------------------------------------------------------
    print("12. Fixes in run_engine 1.0.1")
    Fake.script, Fake.received = [answer("FAILED", "TESTS_FAILED")], []
    pid, (sid,) = new_project(db, "c_dupadvice", [AT.greeter_step()])
    adv = FakeAdvisor(["SAME ADVICE", "same   advice"])         # round 2 repeats round 1 (spacing/capitals differ)
    res, out = run_quiet(engine(db, port, advisor=adv).run_project, pid)
    check("repeated advice stops the run before round 3, nothing extra counted",
          res == RE.STEP_STOPPED and len(Fake.received) == 6 and db.count_code_attempts(sid) == 6
          and "repeated the advice" in out, (res, len(Fake.received)))
    check("the repeated advice is not stored", len(db.get_all_guidance(sid)) == 1)
    folder2 = TMP / "advice_dup"
    folder2.mkdir()
    reply2 = folder2 / RE.ADVICE_REPLY_NAME
    seq = []

    def dup_input(prompt):
        seq.append(1)
        reply2.write_text("Old advice text." if len(seq) == 1 else "Brand new advice.")
        return ""
    text, out = run_quiet(RE.ManualAdvisor(folder2, ask=dup_input).get_advice,
                          {"step_id": 9, "step_name": "G"}, 2, "REQ", refuse=("old  ADVICE text.",))
    check("manual relay refuses the same advice and asks again", text == "Brand new advice." and len(seq) == 2
          and "SAME advice" in out)
    test_fb = ('4 of 5 tests failed.\nFAILED Greet_01_null_name\n  Assert.Equal() Failure: Strings differ\n'
               '  Expected: "Hello, stranger!"\n  Actual:   "Hello, !"\nFAILED Greet_02_empty_name\n'
               '  Assert.Equal() Failure: Strings differ\n  \u2193 (pos 7)\n  Expected: "Hello, stranger!"\n'
               '  Actual:   "Hello, !"')
    tidy = RE.tidy_feedback(test_fb, dedupe=False)
    check("test feedback keeps every test's expected value", tidy.count('Expected: "Hello, stranger!"') == 2, tidy)
    check("down-arrow marker line dropped", "\u2193" not in tidy and "(pos 7)" not in tidy)
    att = {"failure_summary": "TESTS_FAILED: 2 of 5 tests failed.\n\n" + test_fb}
    check("feedback_for_next: no de-duplication for TESTS_FAILED",
          RE.feedback_for_next(att).count("Expected") == 2)
    att_b = {"failure_summary": "BUILD_FAILED: The build failed.\n\nerror CS1002\nerror CS1002"}
    check("feedback_for_next: de-duplication for BUILD_FAILED", RE.feedback_for_next(att_b).count("CS1002") == 1)
    _, out = run_quiet(RE.show_status, db, db.get_project(project_name="c_rule")["project_id"])
    check("status shows (finished) for a completed step", "(finished)" in out)
    Fake.script, Fake.received = [answer("FAILED", "TESTS_FAILED")], []
    pid, (sid,) = new_project(db, "c_halt2", [AT.greeter_step()])
    run_quiet(engine(db, port, advisor=FakeAdvisor(["A1", "A2"])).run_project, pid)
    _, out = run_quiet(RE.show_status, db, pid)
    check("status shows (halted: all tries used) for a halted step", "(halted: all tries used)" in out)
    sent = Fake.received[1]["last_error"]
    check("for failed tests Pinky receives repeated lines (no de-duplication)", sent.count("CS1002") == 2, sent)

    # (1.1.0) the model check before a run (CR 45) --------------------------------------------------
    print("\n9. The model check before a run (fake Ollama)")
    oll = ThreadingHTTPServer(("127.0.0.1", 0), OllamaHandler)
    oport = oll.server_address[1]
    threading.Thread(target=oll.serve_forever, daemon=True).start()
    M, CTX = cfg.CODER_MODEL, cfg.CODER_NUM_CTX
    check("settings: coder model qwen3.6:35b, context 32768 (Pinky's values)", (M, CTX) == ("qwen3.6:35b", 32768))

    def mcheck(port_=None):
        return RE.check_coder_model(["127.0.0.1"], port_ or oport, M, CTX, 2, 5, say=lambda s: None)

    FakeOllama.loaded, FakeOllama.load_as, FakeOllama.generate_calls = [ps_entry(M, 11_000_000_000, 10_560_000_000)], None, []
    ok, msg = mcheck()
    check("loaded, 96% on the card: goes ahead, no load asked", ok and "96%" in msg and not FakeOllama.generate_calls, msg)
    FakeOllama.loaded, FakeOllama.load_as, FakeOllama.generate_calls = [], ps_entry(M, 11_000_000_000, 10_560_000_000), []
    ok, msg = mcheck()
    call = FakeOllama.generate_calls[0] if FakeOllama.generate_calls else ("", {})
    check("not loaded: load asked once, then goes ahead", ok and len(FakeOllama.generate_calls) == 1, msg)
    check("the load uses the model, keep_alive -1 and Pinky's context", call[0] == "/api/generate"
          and call[1].get("model") == M and call[1].get("keep_alive") == -1
          and call[1].get("options", {}).get("num_ctx") == CTX, call)
    FakeOllama.loaded, FakeOllama.load_as, FakeOllama.generate_calls = [ps_entry(M, 22_000_000_000, 0)], None, []
    ok, msg = mcheck()
    check("0% on the card: stop, with the after-boot advice", (not ok) and "0%" in msg and "restart" in msg, msg)
    FakeOllama.loaded, FakeOllama.load_as = [ps_entry("other-model:7b", 5_000_000_000, 5_000_000_000)], None
    ok, msg = mcheck()
    check("another model loaded and the load does not bring ours: stop", not ok, msg)
    dead_o = ThreadingHTTPServer(("127.0.0.1", 0), OllamaHandler)
    dead_port = dead_o.server_address[1]
    dead_o.server_close()
    ok, msg = mcheck(dead_port)
    check("Ollama not answering: stop", (not ok) and "did not answer" in msg, msg)
    Fake.script, Fake.received = [answer("SUCCESS", tests_run=True, tests_passed=5)], []
    pid, (sid,) = new_project(db, "c_model_stop", [AT.greeter_step()])
    res, out = run_quiet(engine(db, port, model_check=lambda: (False, "pretend 0% on the card")).run_project, pid)
    check("a failed model check stops before step 1: nothing sent, nothing counted",
          res == RE.STEP_STOPPED and not Fake.received and not db.get_attempts(sid)
          and "[STOP] Model check" in out, (res, len(Fake.received)))
    called = []
    res, out = run_quiet(engine(db, port, model_check=lambda: (called.append(1) or (True, "fine"))).run_project, pid)
    check("a passed model check: the run goes on and prints the line",
          called == [1] and db.get_step(sid)["status"] == "COMPLETED" and "Model check: fine" in out, res)
    called = []
    Fake.received = []
    pid, (sid,) = new_project(db, "c_model_force", [AT.greeter_step()])
    run_quiet(engine(db, port, force_code=GOOD, model_check=lambda: (called.append(1) or (False, "x"))).run_project, pid)
    check("--force-code (no AI): the model check is skipped", called == [] and db.get_step(sid)["status"] == "COMPLETED")
    oll.shutdown()

    server.shutdown()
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
    sys.exit(run_log.run("check_milestone4", main))

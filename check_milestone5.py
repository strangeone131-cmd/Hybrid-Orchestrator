r"""check_milestone5.py - self-check of the Windows verification (milestone 5), using a STAND-IN dotnet.

VERSION 1.0.4  (harness -> orchestrator, CR 48; 1.0.3 help text for the new folder layout, CR 22; milestone 5 of the rebuild)

Runs on any computer in a temporary workspace: a small Python script plays the part of 'dotnet' (it pretends to
build, test and run, driven by marker words in the code). Your real database, projects, dotnet and Pinky are NOT
used. The real proof on the ZenBook is:  python windows_verify.py preflight

Usage (from C:\AI\Orchestrator\code):
    python check_milestone5.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.0.4  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.3  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.2  2026-11-26  run_engine 1.4.0 / windows_verify 1.1.0 show the program's lines with their arrival time
                   ("[+ 0.00 s] Hello, world!"); the check now looks for the line with its time stamp.
1.0.1  2026-11-26  only change: every run is also written to logs\<script>_<date_time>.log and logs\run_history.log (run_log.py).
1.0.0  2026-11-24  new.
"""

import os
import sys
import json
import shutil
import tempfile
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="m5check_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)
sys.path.insert(0, str(HERE))

import conductor_config as cfg                 # noqa: E402
from database_manager import DatabaseManager   # noqa: E402
import windows_verify as WV                    # noqa: E402
import run_engine as RE                        # noqa: E402
import add_test_step as AT                     # noqa: E402
import test_generator as TG                    # noqa: E402
import check_milestone4 as C4                  # noqa: E402  (fake Pinky and helpers)

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


# ------------------------------------------------------------------ the stand-in dotnet
FAKE_DOTNET = r'''
import sys, os, time, glob
args = sys.argv[1:]
cwd = os.getcwd()
def sources(folder):
    out = ""
    for p in glob.glob(os.path.join(folder, "**", "*.cs"), recursive=True):
        if os.sep + "tests" + os.sep in p:
            continue
        out += open(p, encoding="utf-8").read()
    return out
if args and args[0] == "build":
    code = sources(cwd)
    if "BUILD_HANG" in code:
        time.sleep(30)
    if "NU1301_TRIGGER" in code:
        print("error NU1301: Unable to load the service index"); sys.exit(1)
    if "SYNTAX_ERROR" in code:
        for i in range(3):
            print(os.path.join(cwd, "Greeter.cs") + "(3,5): error CS1002: ; expected [" + os.path.join(cwd, "VerifyBuild.csproj") + "]")
        sys.exit(1)
    d = os.path.join(cwd, "bin", "Debug", "net8.0"); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "VerifyBuild.dll"), "w", encoding="utf-8").write(code)
    print("Build succeeded."); sys.exit(0)
if args and args[0] == "test":
    code = sources(os.path.dirname(cwd))
    if "TEST_HANG" in code:
        time.sleep(30)
    if "NO_XUNIT" in code:
        print("error NU1101: Unable to find package xunit"); sys.exit(1)
    if "TESTS_COMPILE_ERROR" in code:
        print("GreeterTests.cs(12,20): error CS1061: 'Greeter' does not contain a definition for 'Greet'"); sys.exit(1)
    res = args[args.index("--results-directory") + 1]
    os.makedirs(res, exist_ok=True)
    good = "IsNullOrWhiteSpace" in code
    rows = []
    for i in range(1, 6):
        ok = good or i == 4
        msg = "" if ok else '<Output><ErrorInfo><Message>Assert.Equal() Failure: Strings differ\n\u2193 (pos 7)\nExpected: "Hello, stranger!"\nActual:   "Hello, !"</Message></ErrorInfo></Output>'
        rows.append('<UnitTestResult testName="AttemptTests.GreeterTests.Greet_0%d_case" outcome="%s">%s</UnitTestResult>' % (i, "Passed" if ok else "Failed", msg))
    open(os.path.join(res, "results.trx"), "w", encoding="utf-8").write('<TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010"><Results>' + "".join(rows) + "</Results></TestRun>")
    sys.exit(0 if good else 1)
if args and args[0].endswith(".dll"):
    code = open(args[0], encoding="utf-8").read()
    if "PROGRAM_HANG" in code:
        print("still going", flush=True); time.sleep(30)
    if "PROGRAM_CRASH" in code:
        print("Unhandled exception. System.NullReferenceException"); sys.exit(3)
    for i in range(3):
        print("Hello, world!")
    sys.exit(0)
print("fake dotnet: unknown command", args); sys.exit(9)
'''

GOOD = WV.GOOD_GREETER
BAD = WV.BAD_GREETER
TESTS = TG.generate_test_file("Greeter", "HelloApp", TG.GREETER_TEST_CASES)
PROGRAM = WV.TINY_PROGRAM


def v(code, unit="CLASS", tests=TESTS, ctx=None, fname="Greeter.cs"):
    return WV.verify(unit, fname, code, ctx or [], tests, "GreeterTests.cs" if tests else "", label="chk",
                     root=TMP / "verify_checks")


def main() -> int:
    fake = TMP / "fake_dotnet.py"
    fake.write_text(FAKE_DOTNET, encoding="utf-8")
    WV.DOTNET = [sys.executable, str(fake)]
    WV.BUILD_TIMEOUT = WV.TEST_TIMEOUT = WV.RUN_TIMEOUT = 4
    print(f"Temporary workspace: {TMP}\nStand-in dotnet: {fake}\n")

    print("1. windows_verify on its own")
    r = v(GOOD)
    check("good class + tests: PASSED at WINDOWS_TEST, 5 passed",
          (r["status"], r["stage"], r["tests_passed"], r["tests_failed"]) == ("PASSED", "WINDOWS_TEST", 5, 0), r["message"])
    r = v(BAD)
    check("broken class: FAILED / WINDOWS_TESTS_FAILED, 4 failed",
          (r["status"], r["kind"], r["tests_failed"]) == ("FAILED", "WINDOWS_TESTS_FAILED", 4), r)
    check("test feedback: expected values kept, arrow lines dropped, sorted",
          r["feedback"].count("Expected") == 4 and "\u2193" not in r["feedback"]
          and r["feedback"].index("Greet_01") < r["feedback"].index("Greet_05"), r["feedback"])
    r = v(GOOD + "// SYNTAX_ERROR")
    check("build error: FAILED / WINDOWS_BUILD_FAILED, folder path removed from the feedback",
          r["kind"] == "WINDOWS_BUILD_FAILED" and "CS1002" in r["feedback"] and str(TMP) not in r["feedback"]
          and ".csproj" not in r["feedback"], r["feedback"])
    r = v(GOOD + "// TESTS_COMPILE_ERROR")
    check("tests do not compile: FAILED / WINDOWS_TEST_BUILD_FAILED", r["kind"] == "WINDOWS_TEST_BUILD_FAILED", r["kind"])
    r = v(GOOD + "// NU1301_TRIGGER")
    check("no NuGet during build: INFRA_ERROR / RESTORE_FAILED", (r["status"], r["kind"]) == ("INFRA_ERROR", "RESTORE_FAILED"))
    r = v(GOOD + "// NO_XUNIT")
    check("xUnit missing: INFRA_ERROR / RESTORE_FAILED", (r["status"], r["kind"]) == ("INFRA_ERROR", "RESTORE_FAILED"))
    r = v(GOOD + "// BUILD_HANG")
    check("build hangs: INFRA_ERROR / BUILD_TIMEOUT (machinery)", (r["status"], r["kind"]) == ("INFRA_ERROR", "BUILD_TIMEOUT"))
    r = v(GOOD + "// TEST_HANG")
    check("tests hang after a good build: FAILED / WINDOWS_TEST_TIMEOUT (the code)",
          (r["status"], r["kind"]) == ("FAILED", "WINDOWS_TEST_TIMEOUT"))
    r = v(GOOD, tests="")
    check("no tests supplied: PASSED at WINDOWS_BUILD", (r["status"], r["stage"]) == ("PASSED", "WINDOWS_BUILD"))
    ctx = [{"filename": "Greeter.cs", "code": GOOD}]
    r = v(PROGRAM, unit="ENTRY_POINT", tests="", ctx=ctx, fname="Program.cs")
    check("entry point: built, run once, exit 0, output kept",
          (r["status"], r["stage"], r["run_exit_code"]) == ("PASSED", "ENTRY_CHECK", 0) and "Hello, world!" in r["run_output"], r)
    r = v(PROGRAM + "// PROGRAM_CRASH", unit="ENTRY_POINT", tests="", ctx=ctx, fname="Program.cs")
    check("program crashes: FAILED / PROGRAM_FAILED with its last output",
          (r["status"], r["kind"]) == ("FAILED", "PROGRAM_FAILED") and "NullReference" in r["feedback"], r["kind"])
    r = v(PROGRAM + "// PROGRAM_HANG", unit="ENTRY_POINT", tests="", ctx=ctx, fname="Program.cs")
    check("program never ends: FAILED / PROGRAM_TIMEOUT", (r["status"], r["kind"]) == ("FAILED", "PROGRAM_TIMEOUT"), r["kind"])
    saved = WV.DOTNET
    WV.DOTNET = ["dotnet_that_does_not_exist_12345"]
    r = v(GOOD)
    WV.DOTNET = saved
    check("dotnet missing: INFRA_ERROR / DOTNET_MISSING", (r["status"], r["kind"]) == ("INFRA_ERROR", "DOTNET_MISSING"))
    r = v(GOOD, ctx=[{"filename": "../escape.cs", "code": "x"}])
    check("unsafe file name refused (INFRA_ERROR / VERIFY_ERROR)", (r["status"], r["kind"]) == ("INFRA_ERROR", "VERIFY_ERROR"))
    folder = Path(v(GOOD)["folder"])
    proj = (folder / WV.PROJECT_FILE).read_text()
    tproj = (folder / WV.TEST_FOLDER / WV.TEST_PROJECT_FILE).read_text()
    check("project settings match Pinky (Library, net8.0, ImplicitUsings, Nullable, tests excluded)",
          all(x in proj for x in ("<OutputType>Library</OutputType>", "<TargetFramework>net8.0</TargetFramework>",
                                  "<ImplicitUsings>enable</ImplicitUsings>", "<Nullable>enable</Nullable>",
                                  '<Compile Remove="tests/**" />')))
    check("test project uses Pinky's package versions",
          all(f'Include="{n}" Version="{ver}"' in tproj for n, ver in WV.TEST_PACKAGES)
          and ("xunit", "2.9.2") in WV.TEST_PACKAGES)
    WV.cleanup_old_folders(TMP / "verify_checks", keep=3)
    left = [p for p in (TMP / "verify_checks").iterdir() if p.is_dir()]
    check("old verify folders cleaned up (newest kept)", len(left) == 3, len(left))

    print("2. run engine with the Windows check")
    server = ThreadingHTTPServer(("127.0.0.1", 0), C4.Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    db = DatabaseManager()

    def eng(advisor=None):
        return RE.RunEngine(db, hosts=["127.0.0.1"], port=port, advisor=advisor or C4.FakeAdvisor([]),
                            probe_timeout=2, attempt_timeout=15)

    # 2a Pinky good + Windows good -> committed with Windows output recorded
    C4.Fake.script, C4.Fake.received = [C4.answer("SUCCESS", code=GOOD, tests_run=True, tests_passed=5,
                                                  stage_reached="TEST")], []
    pid, (sid,) = C4.new_project(db, "w_good", [AT.greeter_step()])
    res, out = C4.run_quiet(eng().run_project, pid)
    a = db.get_attempts(sid)
    check("Pinky SUCCESS + Windows PASSED: committed", res == RE.STEP_NONE and db.get_step(sid)["status"] == "COMPLETED"
          and (cfg.PROJECTS_DIR / "w_good" / "src" / "Greeter.cs").exists(), res)
    check("attempt PASSED at WINDOWS_TEST with Windows output and time",
          a[0]["status"] == "PASSED" and a[0]["stage_reached"] == "WINDOWS_TEST"
          and "Build succeeded" in a[0]["windows_build_output"] and a[0]["windows_ms"] > 0, dict(a[0]))
    check("screen says 'Checking on Windows' and 'PASSED on Windows too'",
          "Checking on Windows" in out and "PASSED on Windows too" in out)

    # 2b Pinky says good but Windows tests fail -> counted, Windows feedback goes to the next try
    C4.Fake.script, C4.Fake.received = [C4.answer("SUCCESS", code=BAD), C4.answer("SUCCESS", code=GOOD)], []
    pid, (sid,) = C4.new_project(db, "w_mismatch", [AT.greeter_step()])
    res, out = C4.run_quiet(eng().run_project, pid)
    a = db.get_attempts(sid)
    check("Windows failure is a counted FAILED try at WINDOWS_TEST",
          a[0]["status"] == "FAILED" and a[0]["stage_reached"] == "WINDOWS_TEST"
          and a[0]["failure_summary"].startswith("WINDOWS_TESTS_FAILED"), a[0]["failure_summary"][:80])
    check("next try gets the Windows error and the code; then passes and commits",
          "on Windows" in C4.Fake.received[1]["last_error"] and C4.Fake.received[1]["previous_code"] == BAD
          and a[1]["status"] == "PASSED" and db.get_step(sid)["status"] == "COMPLETED")
    check("nothing committed by the failed try (only the good code is in src)",
          "IsNullOrWhiteSpace" in (cfg.PROJECTS_DIR / "w_mismatch" / "src" / "Greeter.cs").read_text())

    # 2c Windows machinery problem -> not counted, stop
    C4.Fake.script, C4.Fake.received = [C4.answer("SUCCESS", code=GOOD + "// NU1301_TRIGGER")], []
    pid, (sid,) = C4.new_project(db, "w_infra", [AT.greeter_step()])
    res, out = C4.run_quiet(eng().run_project, pid)
    a = db.get_attempts(sid)
    check("Windows machinery problem: STOPPED, INFRA_ERROR, not counted, step PENDING, nothing committed",
          res == RE.STEP_STOPPED and a[0]["status"] == "INFRA_ERROR" and db.count_code_attempts(sid) == 0
          and db.get_step(sid)["status"] == "PENDING"
          and not (cfg.PROJECTS_DIR / "w_infra" / "src" / "Greeter.cs").exists()
          and "Machinery problem on Windows" in out, res)

    # 2d entry point: program run once, output shown; a crash is a counted try
    C4.Fake.script, C4.Fake.received = [C4.answer("SUCCESS", code=GOOD),
                                        C4.answer("SUCCESS", code=PROGRAM + "// PROGRAM_CRASH"),
                                        C4.answer("SUCCESS", code=PROGRAM)], []
    pid, ids = C4.new_project(db, "w_hello", AT.scenario_steps("hello"))
    res, out = C4.run_quiet(eng().run_project, pid)
    a = db.get_attempts(ids[1])
    check("entry point crash on Windows: FAILED at ENTRY_CHECK (counted)",
          a[0]["status"] == "FAILED" and a[0]["stage_reached"] == "ENTRY_CHECK"
          and a[0]["failure_summary"].startswith("PROGRAM_FAILED"), a[0]["failure_summary"][:60])
    check("entry point then PASSED at ENTRY_CHECK, program output stored and shown",
          a[1]["status"] == "PASSED" and a[1]["stage_reached"] == "ENTRY_CHECK"
          and "PROGRAM OUTPUT (exit code 0)" in a[1]["windows_test_output"]
          and "Program output (3 lines)" in out and "s] Hello, world!" in out, out[-400:])
    check("both steps COMPLETED", [db.get_step(i)["status"] for i in ids] == ["COMPLETED", "COMPLETED"])

    # 2e rule check still runs BEFORE Windows (no Windows build for a library class with Main)
    C4.Fake.script, C4.Fake.received = [C4.answer("SUCCESS", code=C4.WITH_MAIN), C4.answer("SUCCESS", code=GOOD)], []
    pid, (sid,) = C4.new_project(db, "w_rule", [AT.greeter_step()])
    res, out = C4.run_quiet(eng().run_project, pid)
    a = db.get_attempts(sid)
    check("Main in a library class is caught before Windows (RULE_CHECK, no Windows output)",
          a[0]["stage_reached"] == "RULE_CHECK" and a[0]["windows_build_output"] == "" and a[1]["status"] == "PASSED")

    server.shutdown()
    failed = [r for r in RESULTS if not r[1]]
    print()
    if failed:
        print(f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
    else:
        print(f"ALL {len(RESULTS)} CHECKS PASSED")
    shutil.rmtree(C4.TMP, ignore_errors=True)       # empty folder made when check_milestone4 was imported
    try:
        shutil.rmtree(TMP)
    except Exception:
        print(f"(could not remove the temporary folder {TMP}; it is safe to delete)")
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_milestone5", main))

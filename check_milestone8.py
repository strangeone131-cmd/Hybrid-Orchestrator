r"""check_milestone8.py - self-check of WINDOW PROGRAMS (milestone 8), using a stand-in dotnet and a stand-in Pinky.

VERSION 1.1.4  (internal names harness -> orchestrator, CR 49; 1.1.3 harness -> orchestrator, CR 48; 1.1.2 help text for the new folder layout, CR 22; milestone 8 of the rebuild; 1.1.1 for milestone 9)

Runs on any computer in a temporary workspace (its own database and folders). Your real database, projects, dotnet
and Pinky are NOT used. The real proofs on the machines are:
    Pinky:    venv/bin/python3 warm_window_pack.py          then   python send_test_request.py window / windowentry
    ZenBook:  python windows_verify.py preflight-window     (a real window opens and closes by itself)

Usage (from C:\AI\Orchestrator\code):
    python check_milestone8.py          expect:  ALL nn CHECKS PASSED

What is checked
  1. windows_verify 1.1.0 on its own (stand-in dotnet that prints lines at chosen moments):
     winforms project files (net8.0-windows, Windows Forms, WinExe entry point, root namespace); a window class is
     build only; tests on a window part are refused; the program's console lines are compared with the expected
     lines (exact, in order) and their times (from the first line, +/- the tolerance); wrong lines, a missing line,
     a late line, unreadable times, a console program, no expected lines (as before).
  2. run_engine 1.4.0 (stand-in Pinky, recording Windows check): a winforms project of three steps - the logic class
     is plain net8.0 with tests, the window and the entry point go to Pinky with ui_framework "winforms" and no
     tests; the entry point's expected lines and times reach the Windows check; a mismatch is a counted FAILED try
     whose feedback goes to the next try; window parts are left out of a logic class's context and a logic class
     that uses one is stopped (PLAN_MISMATCH); a monogame step stops before anything is sent (not counted); steps
     without a work order call the Windows check exactly as before; --status adds the Windows time.
  3. run_engine + the REAL windows_verify (stand-in dotnet): the entry point of a window program is built as
     net8.0-windows, run once, its timed lines stored with the attempt and shown on screen.

  4. (1.1.0) you decide when a program runs: with run_mode "ask" the engine asks before the entry point's check run;
     S = stopped, not counted, step waiting; Enter = runs. The checked program is copied to projects\<name>\app\
     with run_program.bat; an older app folder goes to backups first. The window's DO NOT list has the AutoSize rule.

CHANGELOG
---------
1.1.4  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   the stand-in dotnet reads ORCHESTRATOR_LAYOUT_FILE (wincheck/screen_check 1.0.1).
                   No change in what the program does.
1.1.3  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.1.2  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.1.1  2026-11-28  milestone 9: the stand-in dotnet also plays the harness's screen check (windows_verify 1.3.0): when the
                   probe file is compiled in and HARNESS_LAYOUT_FILE is set, it writes one snapshot per console line,
                   with the controls given in  // CONTROL ...  lines (none here: a clean window). One check changed on
                   purpose (run_engine 1.6.0): a wrong console line in a window program is now the WINDOW's fault
                   (it writes the events): entry point NOT_COUNTED, window LATE_CHECK, entry point re-checked.
1.1.0  2026-11-27  run_engine 1.5.0 / windows_verify 1.2.0 / work_order 1.2.2: ask-before-run, RUN_DECLINED, app folder
                   with run_program.bat, AutoSize rule.
1.0.0  2026-11-26  new.
"""

import os
import sys
import json
import shutil
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="m8check_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)          # must be set BEFORE the conductor files are imported
sys.path.insert(0, str(HERE))

import io                                                # noqa: E402
import contextlib                                        # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    import conductor_config as cfg                       # noqa: E402
from database_manager import DatabaseManager             # noqa: E402
import windows_verify as WV                              # noqa: E402
import run_engine as RE                                  # noqa: E402
import work_order as WO                                  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {str(detail)[:400]}" if (detail and not ok) else ""))


def run_quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = fn(*a, **k)
    return result, buf.getvalue()


# ------------------------------------------------------------------ the stand-in dotnet
# build: copies the sources into bin/Debug/<TargetFramework>/VerifyBuild.dll (the framework is read from the project
# file, so a wrong folder would be noticed). run: prints the lines written in the code as   // RUN <seconds> <text>
# at those moments, then exits with the number in   // EXIT <n>   (default 0).
FAKE_DOTNET = r'''
import sys, os, re, time, glob
args = sys.argv[1:]
cwd = os.getcwd()
def sources(folder):
    out = ""
    for p in sorted(glob.glob(os.path.join(folder, "**", "*.cs"), recursive=True)):
        if os.sep + "tests" + os.sep in p:
            continue
        out += open(p, encoding="utf-8").read() + "\n"
    return out
if args and args[0] == "build":
    proj = open(os.path.join(cwd, args[1]), encoding="utf-8").read()
    open(os.path.join(cwd, "last_project_file.txt"), "w", encoding="utf-8").write(proj)
    tfm = re.search(r"<TargetFramework>(.*?)</TargetFramework>", proj).group(1)
    d = os.path.join(cwd, "bin", "Debug", tfm); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "VerifyBuild.dll"), "w", encoding="utf-8").write(sources(cwd))
    print("Build succeeded."); sys.exit(0)
if args and args[0] == "test":
    res = args[args.index("--results-directory") + 1]
    os.makedirs(res, exist_ok=True)
    rows = "".join('<UnitTestResult testName="T.t%d" outcome="Passed"></UnitTestResult>' % i for i in range(3))
    open(os.path.join(res, "results.trx"), "w", encoding="utf-8").write(
        '<TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010"><Results>' + rows + "</Results></TestRun>")
    sys.exit(0)
if args and args[0].endswith(".dll"):
    code = open(args[0], encoding="utf-8").read()
    start = time.monotonic()
    # (1.1.1) the orchestrator's screen check: like the real probe, write one snapshot after each console line, but
    # only when the probe was really compiled in and the run switched it on. Controls come from lines
    #   // CONTROL <form> <name> <type> <parent> <x> <y> <w> <h> <visible> <needW> <needH> <text...>
    layout = os.environ.get("ORCHESTRATOR_LAYOUT_FILE") if "class LayoutProbe" in code else None
    if layout:
        open(layout, "w", encoding="utf-8").write("PROBE\t1\n")
    controls = re.findall(r"//[ \t]*CONTROL[ \t]+(.*)", code)
    count = 0
    for m in re.finditer(r"//[ \t]*RUN[ \t]+([0-9.]+)[ \t]?(.*)", code):
        wait = float(m.group(1)) - (time.monotonic() - start)
        if wait > 0:
            time.sleep(wait)
        print(m.group(2).rstrip(), flush=True)
        if layout:
            count += 1
            rows = ["SNAPSHOT\t%d\t%s" % (count, m.group(2).rstrip())]
            forms = sorted({c.split()[0] for c in controls}) or ["W"]
            for f in forms:
                rows.append("FORM\t%s\t800\t600" % f)
                for c in controls:
                    part = c.split(None, 11)
                    if part[0] != f:
                        continue
                    name, typ, parent, x, y, w, h, vis, nw, nh = part[1:11]
                    text = part[11] if len(part) > 11 else ""
                    rows.append("\t".join(["CONTROL", name, typ, parent, x, y, w, h, vis, nw, nh, w, h, text]))
            open(layout, "a", encoding="utf-8").write("\n".join(rows) + "\n")
    e = re.search(r"//\s*EXIT\s+(\d+)", code)
    sys.exit(int(e.group(1)) if e else 0)
print("fake dotnet: unknown command", args); sys.exit(9)
'''

LINES = ["WINDOW OPENED", "LINE 1 shown", "LINE 2 shown", "WINDOW CLOSED"]
TIMES = ["0 ms", "0 ms", "300 ms", "600 ms"]


def program(script):
    """A stand-in 'program': the RUN lines tell the stand-in dotnet what to print and when."""
    return "namespace W;\npublic class Program { [STAThread] public static void Main() { } }\n" + "\n".join(
        f"// RUN {t} {x}" for t, x in script) + "\n"


GOOD_RUN = [(0.0, "WINDOW OPENED"), (0.0, "LINE 1 shown"), (0.3, "LINE 2 shown"), (0.6, "WINDOW CLOSED")]
WINDOW_CODE = "namespace W;\npublic class HelloWindow : System.Windows.Forms.Form { public HelloWindow(HelloLogic l) { } }\n"
LOGIC_CODE = ("namespace W;\npublic class HelloLogic\n{\n    public string GetLineText(int lineIndex) => \"Hello world\";\n"
              "    public bool IsFinished(int linesShown) => linesShown >= 2;\n}\n")


def v(code, unit="ENTRY_POINT", ui="winforms", lines=None, times=None, ctx=None, tests="", fname="Program.cs"):
    return WV.verify(unit, fname, code, ctx or [], tests, "T.cs" if tests else "", label="m8", root=TMP / "verify_checks",
                     ui=ui, namespace="W", expected_lines=lines, expected_times=times)


def project_file(r):
    p = Path(r["folder"]) / "last_project_file.txt"
    return p.read_text(encoding="utf-8") if p.exists() else ""


# ------------------------------------------------------------------ work orders for the engine checks
TIMELINE = [{"step": 1, "time": "0 s", "what_happens": "opens", "console_log": "WINDOW OPENED"},
            {"step": 2, "time": "0 s", "what_happens": "line 1", "console_log": "LINE 1 shown"},
            {"step": 3, "time": "1 s", "what_happens": "line 2", "console_log": "LINE 2 shown"},
            {"step": 4, "time": "2 s", "what_happens": "closes", "console_log": "WINDOW CLOSED"}]


def wo(name, unit, role, members, uses=(), app_kind="winforms", tests=None, owner=False, expected=()):
    return {"form_version": WO.FORM_VERSION, "language": "csharp", "class_name": name, "unit_type": unit,
            "namespace": "W", "filename": f"{name}.cs", "role": role, "app_kind": app_kind,
            "testable": bool(tests), "depends_on": [u[0] for u in uses], "outline_members": members,
            "event_owner": owner, "_form_class_name": name,
            "base_type": "System.Windows.Forms.Form" if role == "window" else "",
            "members": [{"signature": m, "rules": [f"Rule for {m}."], "edge_cases": []} for m in members],
            "private_state": [], "handlers": [], "expected_timeline": TIMELINE if owner else [],
            "uses": [{"class": c, "members": list(ms)} for c, ms in uses], "plan_signatures": {},
            "standard_prohibitions": ["No Console.ReadLine or Console.ReadKey (the program never reads from the console)."],
            "extra_prohibitions": [], "test_cases": tests or [], "expected_output_lines": list(expected)}


LOGIC_TESTS = [{"name": "line text", "method": "GetLineText", "args": [0], "expected": "Hello world"},
               {"name": "not finished", "method": "IsFinished", "args": [1], "expected": False},
               {"name": "finished", "method": "IsFinished", "args": [2], "expected": True}]


def winforms_steps(app_kind="winforms"):
    logic = wo("HelloLogic", "CLASS", "logic", ["public string GetLineText(int lineIndex)",
                                                "public bool IsFinished(int linesShown)"],
               app_kind=app_kind, tests=LOGIC_TESTS)
    window = wo("HelloWindow", "CLASS", "window", ["public HelloWindow(HelloLogic logic)"],
                uses=[("HelloLogic", ["HelloLogic", "GetLineText", "IsFinished"])], app_kind=app_kind, owner=True)
    entry = wo("Program", "ENTRY_POINT", "entry", ["public static void Main()"],
               uses=[("HelloLogic", ["HelloLogic"]), ("HelloWindow", ["HelloWindow"])], app_kind=app_kind,
               expected=[t["console_log"] for t in TIMELINE])
    out = []
    for n, w in enumerate((logic, window, entry), start=1):
        out.append({"step_order": n, "step_name": w["class_name"], "spec_prompt": "x", "class_name": w["class_name"],
                    "namespace": "W", "filename": w["filename"], "unit_type": w["unit_type"],
                    "test_cases": w["test_cases"], "work_order": w})
    return out


def new_project(db, name, steps, app_kind="winforms"):
    pid = db.create_project(name, str(cfg.PROJECTS_DIR / name), config_override={"app_kind": app_kind})
    ids = db.enqueue_pipeline_steps(pid, steps)
    for prev, cur in zip(ids, ids[1:]):
        db.set_step_prerequisites(cur, [prev])
    return pid, ids


CODE_FOR = {"HelloLogic": LOGIC_CODE, "HelloWindow": WINDOW_CODE,
            "Program": "namespace W;\npublic class Program\n{\n    [STAThread]\n    public static void Main()\n    {\n"
                       "        Application.Run(new HelloWindow(new HelloLogic()));\n    }\n}\n"}


class Recorder:
    """Stand-in Pinky (engine.post) and stand-in Windows check (engine.verifier) that remember what they got."""

    def __init__(self, windows_results=None):
        self.sent, self.verify_calls = [], []
        self.windows_results = list(windows_results or [])

    def post(self, host, port, payload, timeout):
        self.sent.append(payload)
        return {"status": "SUCCESS", "code": CODE_FOR[payload["class_name"]], "stage_reached": "BUILD",
                "tests_run": bool(payload.get("test_code")), "tests_passed": 3 if payload.get("test_code") else 0,
                "tests_failed": 0, "timings_ms": {"generation": 1000, "build": 1000, "test": 0},
                "model_name": "stand-in", "worker_version": "R1.2.0-m8", "message": "ok"}

    def verifier(self, *a, **k):
        self.verify_calls.append({"args": a, "kwargs": k})
        if k.get("before_run") is not None and not k["before_run"]():
            return {"status": "INFRA_ERROR", "stage": "ENTRY_CHECK", "kind": "RUN_DECLINED",
                    "message": "You chose not to run the program now.", "ms": 1}
        if self.windows_results:
            return self.windows_results.pop(0)
        return {"status": "PASSED", "stage": "ENTRY_CHECK" if a[0] == "ENTRY_POINT" else "WINDOWS_BUILD",
                "kind": "", "message": "stand-in", "feedback": "", "ms": 2000,
                "run_output": "WINDOW OPENED" if a[0] == "ENTRY_POINT" else "",
                "run_exit_code": 0 if a[0] == "ENTRY_POINT" else None}


def engine(db, rec, verifier=None, **kw):
    eng = RE.RunEngine(db, hosts=["fake"], port=1, advisor=object(), verifier=verifier or rec.verifier, **kw)
    eng.find = lambda hosts, port, timeout: ("fake", "")
    eng.post = rec.post
    return eng


def main() -> int:
    fake = TMP / "fake_dotnet.py"
    fake.write_text(FAKE_DOTNET, encoding="utf-8")
    WV.DOTNET = [sys.executable, str(fake)]
    WV.BUILD_TIMEOUT = WV.TEST_TIMEOUT = 20
    WV.RUN_TIMEOUT = 10
    WV.TIMING_TOLERANCE = 0.15
    print(f"Temporary workspace: {TMP}\nStand-in dotnet: {fake}\n")

    # =========================================================== 1. windows_verify
    print("1. windows_verify 1.1.0 on its own")
    r = v(WINDOW_CODE, unit="CLASS", fname="HelloWindow.cs", ctx=[{"filename": "HelloLogic.cs", "code": LOGIC_CODE}])
    proj = project_file(r)
    check("window class: PASSED at WINDOWS_BUILD, 'build only'",
          (r["status"], r["stage"]) == ("PASSED", "WINDOWS_BUILD") and "build only" in r["message"], r["message"])
    check("window class project: Library, net8.0-windows, Windows Forms, root namespace",
          all(x in proj for x in ("<OutputType>Library", "<TargetFramework>net8.0-windows<", "<UseWindowsForms>true",
                                  "<EnableWindowsTargeting>true", "<RootNamespace>W<")), proj)
    r = v(program(GOOD_RUN), lines=LINES, times=TIMES)
    proj = project_file(r)
    check("window program: WinExe, net8.0-windows", "<OutputType>WinExe" in proj and "net8.0-windows" in proj, proj)
    check("window program: run once, lines + times match -> PASSED at ENTRY_CHECK",
          (r["status"], r["stage"], r["output_checked"]) == ("PASSED", "ENTRY_CHECK", "lines + times"), r)
    check("the message says the console output matched", "matched the expected lines + times" in r["message"], r["message"])
    check("timed output kept: '[+ 0.00 s] WINDOW OPENED' ... and 4 timed lines",
          r["run_timed_output"].startswith("[+ 0.00 s] WINDOW OPENED") and len(r["run_lines"]) == 4,
          r["run_timed_output"])
    check("arrival times measured (line 4 about 0.6 s after line 1)",
          0.5 <= r["run_lines"][3][0] - r["run_lines"][0][0] <= 0.75, r["run_lines"])

    r = v(program([(0, "WINDOW OPENED"), (0, "LINE 1 shown"), (0.3, "LINE 3 shown"), (0.6, "WINDOW CLOSED")]),
          lines=LINES, times=TIMES)
    check("wrong line: FAILED / PROGRAM_OUTPUT_MISMATCH at ENTRY_CHECK",
          (r["status"], r["kind"], r["stage"]) == ("FAILED", "PROGRAM_OUTPUT_MISMATCH", "ENTRY_CHECK"), r)
    check("mismatch feedback: first difference at line 3, expected vs got, marked",
          "First difference at line 3" in r["feedback"] and "'LINE 2 shown'" in r["feedback"]
          and "'LINE 3 shown'" in r["feedback"] and "<-- differs" in r["feedback"], r["feedback"])
    r = v(program(GOOD_RUN[:3]), lines=LINES, times=TIMES)
    check("missing line: PROGRAM_OUTPUT_MISMATCH, 'Expected 4 lines, got 3', '(nothing)'",
          r["kind"] == "PROGRAM_OUTPUT_MISMATCH" and "Expected 4 lines, got 3" in r["feedback"]
          and "(nothing)" in r["feedback"], r["feedback"])
    r = v(program([(0, "WINDOW OPENED"), (0, "LINE 1 shown"), (0.3, "LINE 2 shown"), (1.0, "WINDOW CLOSED")]),
          lines=LINES, times=TIMES)
    check("late line: FAILED / PROGRAM_TIMING naming the late line",
          r["kind"] == "PROGRAM_TIMING" and "'WINDOW CLOSED' expected at 0.6 s" in r["feedback"]
          and "timer" in r["feedback"], r["feedback"])
    r = v(program([(0.4, "WINDOW OPENED"), (0.4, "LINE 1 shown"), (0.7, "LINE 2 shown"), (1.0, "WINDOW CLOSED")]),
          lines=LINES, times=TIMES)
    check("slow start-up does not count (times measured from the first line): PASSED", r["status"] == "PASSED", r)
    r = v(program([(0, "WINDOW OPENED"), (0, ""), (0, "LINE 1 shown  "), (0.3, "LINE 2 shown"), (0.6, "WINDOW CLOSED")]),
          lines=LINES, times=TIMES)
    check("blank lines and trailing spaces are ignored: PASSED", r["status"] == "PASSED", r.get("feedback"))
    r = v(program(GOOD_RUN), lines=LINES, times=["at once", "0 s", "1 s", "2 s"])
    check("a time that cannot be read: only the lines are checked (PASSED, 'lines')",
          (r["status"], r["output_checked"]) == ("PASSED", "lines"), r)
    r = v(program(GOOD_RUN))
    check("no expected lines: run once as before (PASSED, nothing compared)",
          r["status"] == "PASSED" and r["output_checked"] == "", r)
    r = v(program(GOOD_RUN), ui="", lines=LINES, times=TIMES)
    check("console program with expected lines: Exe, net8.0, compared too (PASSED)",
          r["status"] == "PASSED" and "<OutputType>Exe" in project_file(r)
          and "<TargetFramework>net8.0<" in project_file(r) and r["output_checked"] == "lines + times", r)
    r = v(program(GOOD_RUN) + "// EXIT 3", lines=LINES, times=TIMES)
    check("crash still comes first: PROGRAM_FAILED", r["kind"] == "PROGRAM_FAILED", r)
    r = v(WINDOW_CODE, unit="CLASS", tests="public class T {}", fname="HelloWindow.cs")
    check("tests on a window part: INFRA_ERROR / VERIFY_ERROR (build only)",
          (r["status"], r["kind"]) == ("INFRA_ERROR", "VERIFY_ERROR") and "build-only" in r["message"], r)
    r = v(WINDOW_CODE, unit="CLASS", ui="wpf", fname="HelloWindow.cs")
    check("unknown window kind: INFRA_ERROR / VERIFY_ERROR", (r["status"], r["kind"]) == ("INFRA_ERROR", "VERIFY_ERROR"), r)
    check("parse_seconds: '0 s' 0, '1.5 s' 1.5, '500 ms' 0.5, '10 seconds' 10, 'soon' None",
          [WV.parse_seconds(x) for x in ("0 s", "1.5 s", "500 ms", "10 seconds", "soon")] == [0, 1.5, 0.5, 10, None])

    # =========================================================== 2. run engine
    print("2. run_engine 1.4.0 with a stand-in Pinky and a recording Windows check")
    db = DatabaseManager(TMP / "m8.db")
    pid, ids = new_project(db, "win", winforms_steps())
    rec = Recorder()
    res, out = run_quiet(engine(db, rec).run_project, pid)
    check("all three steps COMPLETED", [db.get_step(i)["status"] for i in ids] == ["COMPLETED"] * 3, out[-600:])
    logic_p, window_p, entry_p = rec.sent
    check("logic class: no ui_framework, tests sent (plain net8.0)",
          "ui_framework" not in logic_p and bool(logic_p["test_code"]) and logic_p["target_framework"] == "net8.0")
    check("window class: ui_framework winforms, NO tests", window_p.get("ui_framework") == "winforms"
          and not window_p["test_code"])
    check("entry point: ui_framework winforms, NO tests", entry_p.get("ui_framework") == "winforms"
          and not entry_p["test_code"])
    lk, wk, ek = (c["kwargs"] for c in rec.verify_calls)
    check("Windows check for the logic class: no ui, no expected lines",
          "ui" not in lk and "expected_lines" not in lk, lk)
    check("Windows check for the window class: ui winforms + namespace, no expected lines",
          wk.get("ui") == "winforms" and wk.get("namespace") == "W" and "expected_lines" not in wk, wk)
    check("Windows check for the entry point: the 4 expected lines and their timeline times",
          ek.get("ui") == "winforms" and ek.get("expected_lines") == LINES
          and ek.get("expected_times") == ["0 s", "0 s", "1 s", "2 s"], ek)
    check("entry point gets the window and logic files as context",
          sorted(f["filename"] for f in rec.verify_calls[2]["args"][3]) == ["HelloLogic.cs", "HelloWindow.cs"])
    check("screen: program kind, window part, 'a window will open', expected run",
          "Program kind: winforms. Window part" in out and "a window will open" in out
          and "Expected run: 4 console lines, each at its timeline time" in out
          and "Logic class: plain net8.0 with its tests" in out, out[-1500:])
    _, status = run_quiet(RE.show_status, db, pid)
    check("--status time column adds the Windows time (2 s Pinky + 2 s Windows = 4.0 s)", "  4.0 s" in status, status)

    # a mismatch is a counted try whose feedback goes to the next try
    pid2, ids2 = new_project(db, "win_mismatch", winforms_steps())
    fail = {"status": "FAILED", "stage": "ENTRY_CHECK", "kind": "PROGRAM_OUTPUT_MISMATCH",
            "message": "Console output differs from the expected lines at line 3.",
            "feedback": "The program's console output does not match ... First difference at line 3.\n"
                        "   3. expected 'LINE 2 shown'   got 'LINE 3 shown'   <-- differs", "ms": 5,
            "run_output": "x", "run_exit_code": 0}
    ok_passed = {"status": "PASSED", "stage": "WINDOWS_BUILD", "kind": "", "message": "ok", "ms": 1}
    rec2 = Recorder(windows_results=[ok_passed, ok_passed, fail])
    res, out = run_quiet(engine(db, rec2).run_project, pid2)
    att = db.get_attempts(ids2[2])
    watt = db.get_attempts(ids2[1])
    # (1.1.1, run_engine 1.6.0) the WINDOW writes the events, so a wrong line is the window's fault: the entry
    # point's try is NOT counted, the window gets one counted LATE_CHECK try and is written again, then the entry
    # point is re-checked unchanged and PASSES.
    check("mismatch on Windows: blamed on the window (event owner); entry point NOT counted, then re-checked: PASSED",
          [a["status"] for a in att] == ["NOT_COUNTED", "PASSED"] and att[0]["stage_reached"] == "ENTRY_CHECK"
          and "PROGRAM_OUTPUT_MISMATCH" in att[0]["failure_summary"]
          and [(a["status"], a["stage_reached"]) for a in watt][1] == ("FAILED", "LATE_CHECK"),
          ([(a["status"], a["stage_reached"]) for a in att], [(a["status"], a["stage_reached"]) for a in watt]))
    check("the window's next try received the expected-vs-got feedback", "<-- differs" in rec2.sent[-1]["last_error"]
          and rec2.sent[-1]["class_name"] == "HelloWindow", rec2.sent[-1].get("last_error"))

    # logic classes never see window parts
    src = cfg.PROJECTS_DIR / "win" / "src"
    extra = wo("Extra", "CLASS", "logic", ["public int Count(int n)"], tests=LOGIC_TESTS)
    sid_x = db.enqueue_pipeline_steps(pid, [{"step_order": 4, "step_name": "Extra", "spec_prompt": "x",
                                             "class_name": "Extra", "namespace": "W", "filename": "Extra.cs",
                                             "work_order": extra}])[0]
    files, _ = engine(db, rec).context_for(pid, db.get_step(sid_x), src, leave_out_ui=True)
    check("logic class after the window: window parts left out of its context",
          [f["filename"] for f in files] == ["HelloLogic.cs"], [f["filename"] for f in files])
    files, _ = engine(db, rec).context_for(pid, db.get_step(sid_x), src)
    check("(without leave_out_ui everything committed is sent, as before)",
          sorted(f["filename"] for f in files) == ["HelloLogic.cs", "HelloWindow.cs", "Program.cs"])
    bad_logic = dict(extra, uses=[{"class": "HelloWindow", "members": ["HelloWindow"]}])
    with db.get_connection() as conn:
        conn.execute("UPDATE pipeline_queue SET work_order_json = ? WHERE step_id = ?;", (json.dumps(bad_logic), sid_x))
    rec3 = Recorder()
    res, out = run_quiet(engine(db, rec3).run_one_step, pid)
    check("logic class that uses the window: STOPPED, PLAN_MISMATCH, nothing sent, not counted",
          res == RE.STEP_STOPPED and "PLAN_MISMATCH" in out and "design rule 1" in out and not rec3.sent
          and db.get_step(sid_x)["status"] == "PENDING" and db.count_code_attempts(sid_x) == 0, out[-500:])

    # monogame: stop before anything is sent
    pid4, ids4 = new_project(db, "mono", winforms_steps("monogame"), app_kind="monogame")
    rec4 = Recorder()
    res, out = run_quiet(engine(db, rec4).run_project, pid4)
    check("monogame program: STOPPED (UNSUPPORTED_APP_KIND), nothing sent, not counted, step waiting",
          res == RE.STEP_STOPPED and "UNSUPPORTED_APP_KIND" in out and not rec4.sent
          and db.get_step(ids4[0])["status"] == "PENDING" and db.count_code_attempts(ids4[0]) == 0, out[-400:])

    # console program: entry point compared too, but no window build
    pid5, ids5 = new_project(db, "cons", winforms_steps("console"), app_kind="console")
    rec5 = Recorder()
    res, out = run_quiet(engine(db, rec5).run_project, pid5)
    ek = rec5.verify_calls[2]["kwargs"]
    check("console program: no ui_framework anywhere; tests for the logic class; entry point compared",
          all("ui_framework" not in p for p in rec5.sent) and rec5.sent[0]["test_code"]
          and "ui" not in ek and ek.get("expected_lines") == LINES, ek)

    # old steps (no work order): the Windows check is called exactly as before
    pid6 = db.create_project("old", str(cfg.PROJECTS_DIR / "old"))
    ids6 = db.enqueue_pipeline_steps(pid6, [{"step_order": 1, "step_name": "HelloLogic", "spec_prompt": "Write it.",
                                             "class_name": "HelloLogic", "namespace": "W", "filename": "HelloLogic.cs",
                                             "unit_type": "CLASS"}])
    rec6 = Recorder()
    res, out = run_quiet(engine(db, rec6).run_project, pid6)
    check("step without a work order: no ui_framework, Windows check called with no new arguments",
          "ui_framework" not in rec6.sent[0] and rec6.verify_calls[0]["kwargs"] == {"label": rec6.verify_calls[0]["kwargs"]["label"]},
          rec6.verify_calls[0]["kwargs"])

    # =========================================================== 3. engine + real windows_verify
    print("3. run_engine with the REAL windows_verify (stand-in dotnet)")
    pid7, ids7 = new_project(db, "win_real", winforms_steps())
    rec7 = Recorder()
    CODE_FOR["Program"] = program([(0, "WINDOW OPENED"), (0, "LINE 1 shown"), (0.3, "LINE 2 shown"),
                                   (0.6, "WINDOW CLOSED")])
    for st in db.get_project_steps(pid7):         # times in this check are short: 0 / 0 / 0.3 / 0.6 s
        w = st["work_order"]
        if w.get("event_owner"):
            w["expected_timeline"] = [dict(t, time=x) for t, x in zip(w["expected_timeline"], TIMES)]
            with db.get_connection() as conn:
                conn.execute("UPDATE pipeline_queue SET work_order_json = ? WHERE step_id = ?;",
                             (json.dumps(w), st["step_id"]))
    res, out = run_quiet(engine(db, rec7, verifier=WV.verify).run_project, pid7)
    att = db.get_attempts(ids7[2])
    check("entry point PASSED on 'Windows' (real check, stand-in dotnet) and committed",
          [a["status"] for a in att] == ["PASSED"] and db.get_step(ids7[2])["status"] == "COMPLETED", out[-800:])
    check("timed program output stored with the attempt", "[+ 0.00 s] WINDOW OPENED" in att[0]["windows_test_output"]
          and "PROGRAM OUTPUT (exit code 0)" in att[0]["windows_test_output"], att[0]["windows_test_output"])
    check("screen shows the program's lines with their times",
          "Program output (4 lines)" in out and "s] WINDOW CLOSED" in out, out[-600:])
    app = cfg.PROJECTS_DIR / "win_real" / cfg.APP_FOLDER_NAME
    bat = (app / "run_program.bat").read_bytes().decode("ascii") if (app / "run_program.bat").exists() else ""
    check("checked program copied to projects\\win_real\\app with run_program.bat (dotnet VerifyBuild.dll, pause)",
          (app / "VerifyBuild.dll").exists() and "dotnet VerifyBuild.dll" in bat and "pause" in bat
          and "\r\n" in bat, bat)
    check("screen tells where the program is and how to start it", "run_program.bat" in out, out[-400:])
    tmp_copy = TMP / "app_copy"
    shutil.copytree(app, tmp_copy)
    engine(db, rec7).publish_program(db.get_project(project_id=pid7), {"root": cfg.PROJECTS_DIR / "win_real"},
                                     db.get_step(ids7[2]), {"program_dir": str(tmp_copy)})
    kept = [d for d in cfg.BACKUPS_DIR.iterdir() if d.name.endswith("_win_real_app")] if cfg.BACKUPS_DIR.exists() else []
    check("publishing again: the older app folder is copied to backups first", len(kept) == 1
          and (kept[0] / "run_program.bat").exists(), kept)

    # =========================================================== 4. you decide when a program runs
    print("4. ask before the program's check run (run_mode 'ask')")
    r = WV.verify("ENTRY_POINT", "Program.cs", program(GOOD_RUN), [], label="m8", root=TMP / "verify_checks",
                  ui="winforms", namespace="W", expected_lines=LINES, expected_times=TIMES, before_run=lambda: False)
    check("windows_verify: before_run says no -> INFRA_ERROR / RUN_DECLINED, the program never ran",
          (r["status"], r["kind"]) == ("INFRA_ERROR", "RUN_DECLINED") and not r["run_lines"], r)
    asked = []
    r = WV.verify("ENTRY_POINT", "Program.cs", program(GOOD_RUN), [], label="m8", root=TMP / "verify_checks",
                  ui="winforms", namespace="W", expected_lines=LINES, expected_times=TIMES,
                  before_run=lambda: asked.append(1) or True)
    check("windows_verify: before_run says yes -> asked once, ran, PASSED", asked == [1] and r["status"] == "PASSED", r)

    pid8, ids8 = new_project(db, "win_ask", winforms_steps())
    CODE_FOR["Program"] = "namespace W;\npublic class Program\n{\n    [STAThread]\n    public static void Main()\n    {\n" \
                          "        Application.Run(new HelloWindow(new HelloLogic()));\n    }\n}\n"
    questions = []
    rec8 = Recorder()
    eng8 = engine(db, rec8, run_mode="ask", ask=lambda q: questions.append(q) or "S")
    res, out = run_quiet(eng8.run_project, pid8)
    att = db.get_attempts(ids8[2])
    check("ask + S: logic and window done, then STOPPED before the run; asked once",
          res == RE.STEP_STOPPED and [db.get_step(i)["status"] for i in ids8] == ["COMPLETED", "COMPLETED", "PENDING"]
          and len(questions) == 1 and "Press Enter" in questions[0], out[-500:])
    check("the declined try is INFRA_ERROR (RUN_DECLINED), not counted",
          [a["status"] for a in att] == ["INFRA_ERROR"] and att[0]["failure_summary"].startswith("RUN_DECLINED")
          and db.count_code_attempts(ids8[2]) == 0, [(a["status"], a["failure_summary"][:30]) for a in att])
    check("screen: 'a window will open', 'You chose not to run the program now', how to run again",
          "a window will open, about 2 s" in out and "You chose not to run the program now" in out
          and "python run_engine.py --project win_ask" in out, out[-600:])
    eng8.ask = lambda q: questions.append(q) or ""
    res, out = run_quiet(eng8.run_project, pid8)
    check("ask + Enter on the next run: the program step PASSED and was committed",
          db.get_step(ids8[2])["status"] == "COMPLETED" and len(questions) == 2, out[-400:])
    check("only the entry point is asked about (logic and window classes never)",
          all("before_run" not in c["kwargs"] for c in rec8.verify_calls[:2]))
    rec9 = Recorder()
    pid9, ids9 = new_project(db, "win_auto", winforms_steps())
    run_quiet(engine(db, rec9).run_project, pid9)
    check("an engine without run_mode 'ask' never asks (the older checks stay unchanged)",
          all("before_run" not in c["kwargs"] for c in rec9.verify_calls))
    check("work_order 1.2.2: the winforms window's DO NOT list has the AutoSize rule",
          any("AutoSize = true" in r for r in WO.CSharpPack().standard_prohibitions(
              "CLASS", "HelloWindow", ["HelloLogic"], "winforms", "window")))
    check("conductor_config: PROGRAM_RUN_MODE is 'ask' (you decide), app folder 'app'",
          cfg.PROGRAM_RUN_MODE == "ask" and cfg.APP_FOLDER_NAME == "app")
    shutil.rmtree(TMP / "verify_checks", ignore_errors=True)

    # =========================================================== summary
    failed = [r for r in RESULTS if not r[1]]
    print("")
    print("=" * 60)
    print(f"ALL {len(RESULTS)} CHECKS PASSED" if not failed else f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
    print("=" * 60)
    db = None
    try:
        shutil.rmtree(TMP, ignore_errors=True)
    except Exception:
        pass
    return 0 if not failed else 1


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_milestone8", main))

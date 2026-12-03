r"""check_milestone9.py - self-check of MILESTONE 9 (the screen check, blame the right class, the window rules, the
controls field, the timing check for lines that have a time), with a stand-in dotnet and a stand-in Pinky.

VERSION 1.0.6  (internal names harness -> orchestrator, CR 49; 1.0.5 harness -> orchestrator, CR 48; 1.0.4 help text for the new folder layout, CR 22; milestone 9 of the rebuild)

Runs on any computer in a temporary workspace (its own database and folders). Your real database, projects, dotnet
and Pinky are NOT used. It borrows the stand-ins of check_milestone8.py (same folder). The real proof of the screen
check on the ZenBook is:
    python windows_verify.py preflight-window      (now also a BAD layout window and a window that crashes)

Usage (from C:\AI\Orchestrator\code):
    python check_milestone9.py          expect:  ALL nn CHECKS PASSED

What is checked
  1. The layout rules on recorded snapshots (no dotnet): last night's alphabet_adder faults are found (prompt text
     cut off, empty label covering line 1, controls at 0,0 on top of each other), a clean window passes, a control
     outside the window, invisible controls ignored, the feedback names the controls as in the code.
  2. windows_verify 1.3.0 with the stand-in dotnet: the probe file goes into a window program's check build only;
     a bad layout = FAILED / LAYOUT_FAULT with the window as owner; a clean one PASSES and says so; wrong lines and a
     layout fault are reported TOGETHER; the probe's reserved file name is refused; lines without a time ("-") are
     checked for order only while the timed lines are still checked; a probe that did not work = INFRA_ERROR.
  3. run_engine 1.6.0, blame the right class: a layout fault found in the entry point's run goes to the WINDOW
     (entry point NOT_COUNTED, window one LATE_CHECK try with its committed code and the fault, written again by
     Pinky with that feedback, then the entry point RE-CHECKED without Pinky); a crash goes to the class named in
     the error report; a program that never ends goes to the event owner; a crash with no project class named stays
     with the entry point (counted); a window on its last try HALTS.
  4. work_order 1.4.0: the controls field and its structure checks; the clock rule's Stopwatch; the three new window
     rules and the CONTROLS AND POSITIONS section in Pinky's prompt; form version 3 (an older work order = OLD_FORM).
  5. ingest 1.3.0 tells Gemini about controls, the clock rule and the Enter rule; conductor_config 2.6.0 run limit.

CHANGELOG
---------
1.0.6  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   expects the new probe names (ORCHESTRATOR_LAYOUT_FILE, OrchestratorProbe) and "orchestrator" in the
                   screen-check error message (windows_verify 1.4.3).
                   No change in what the program does.
1.0.5  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.4  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.3  2026-11-28  work_order 1.4.4: a dependency called nothing of is a warning.
1.0.2  2026-11-28  work_order 1.4.3: controls listed once with their declaration; length limits are warnings;
                   run_log 1.1.0 colours (checked in section 5).
1.0.1  2026-11-28  work_order 1.4.1 (short window rules), ingest 1.3.2 (outline rule 12: the window stays small).
1.0.0  2026-11-28  new.
"""

import os
import sys
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_milestone8 as M8                            # noqa: E402  (sets up the temporary workspace)
cfg, WV, RE, WO = M8.cfg, M8.WV, M8.RE, M8.WO
from database_manager import DatabaseManager             # noqa: E402

TMP = M8.TMP
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {str(detail)[:400]}" if (detail and not ok) else ""))


run_quiet = M8.run_quiet


def snap_file(snapshots, form="AlphabetWindow", w=784, h=761):
    """A probe file: snapshots = [(after_line, [control rows])], each row
    (name, type, parent, x, y, w, h, visible, need_w, need_h, text)."""
    rows = ["PROBE\t1"]
    for n, (after, controls) in enumerate(snapshots, start=1):
        rows.append(f"SNAPSHOT\t{n}\t{after}")
        rows.append(f"FORM\t{form}\t{w}\t{h}")
        for c in controls:
            name, typ, parent, x, y, cw, ch, vis, nw, nh, text = c
            rows.append("\t".join(str(v) for v in ("CONTROL", name, typ, parent, x, y, cw, ch, vis, nw, nh, cw, ch, text)))
    return "\n".join(rows) + "\n"


# last night's alphabet_adder window, as the probe would have seen it at "ASKING FIRST NUMBER"
ALPHABET_BAD = [
    ("inputBox", "TextBox", "(window)", 0, 0, 100, 23, 1, 0, 0, ""),
    ("promptLabel", "Label", "(window)", 0, 0, 100, 23, 1, 312, 45, "Enter a number from 1 to 100 and press Enter:"),
    ("messageLabel", "Label", "(window)", 0, 0, 100, 23, 1, 0, 0, ""),
    ("forwardAlphabetLabel", "Label", "(window)", 10, 10, 233, 15, 1, 233, 15, "ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
    ("backwardAlphabetLabel", "Label", "(window)", 10, 40, 233, 15, 1, 233, 15, "ZYXWVUTSRQPONMLKJIHGFEDCBA"),
]
ALPHABET_GOOD = [
    ("forwardAlphabetLabel", "Label", "(window)", 10, 10, 233, 15, 1, 233, 15, "ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
    ("backwardAlphabetLabel", "Label", "(window)", 10, 40, 233, 15, 1, 233, 15, "ZYXWVUTSRQPONMLKJIHGFEDCBA"),
    ("promptLabel", "Label", "(window)", 10, 80, 312, 15, 1, 312, 15, "Enter a number from 1 to 100 and press Enter:"),
    ("inputBox", "TextBox", "(window)", 10, 110, 200, 23, 1, 0, 0, ""),
    ("messageLabel", "Label", "(window)", 10, 150, 0, 15, 1, 0, 0, ""),
    ("hiddenLabel", "Label", "(window)", 0, 0, 100, 23, 0, 500, 15, "never shown, so never checked"),
]


def control_lines(rows, form="HelloWindow"):
    return "\n".join("// CONTROL " + " ".join(str(v) for v in (form,) + tuple(r)) for r in rows)


def main() -> int:
    fake = TMP / "fake_dotnet.py"
    fake.write_text(M8.FAKE_DOTNET, encoding="utf-8")
    WV.DOTNET = [sys.executable, str(fake)]
    WV.BUILD_TIMEOUT = WV.TEST_TIMEOUT = 20
    WV.RUN_TIMEOUT = 10
    WV.TIMING_TOLERANCE = 0.15
    print(f"Temporary workspace: {TMP}\nStand-in dotnet: {fake}\n")

    # =========================================================== 1. layout rules on snapshots
    print("1. the layout rules on recorded snapshots")
    bad = WV.check_layout(WV.parse_layout_file(snap_file([("WINDOW OPENED", ALPHABET_BAD[:3]),
                                                          ("ASKING FIRST NUMBER", ALPHABET_BAD)])))
    kinds = sorted({p["kind"] for p in bad})
    texts = " | ".join(p["text"] for p in bad)
    check("alphabet_adder's window: cut-off text AND overlaps found", kinds == ["OVERLAP", "TEXT_CUT_OFF"], kinds)
    check("the cut-off prompt is named with its size and the room it needs",
          "promptLabel (Label) at 0,0 size 100x23" in texts and "needs 312x45 px" in texts, texts)
    check("the empty messageLabel covering line 1 is found", "messageLabel" in texts and "forwardAlphabetLabel" in texts,
          texts)
    check("each problem is reported once (the same overlap in two snapshots counts once)",
          len([p for p in bad if p["key"] == ("OVERLAP", "AlphabetWindow", "inputBox", "promptLabel")]) == 1, bad)
    check("a problem is tied to the console line after which it was first seen",
          next(p for p in bad if "promptLabel" in p["text"])["after"] == "WINDOW OPENED")
    good = WV.check_layout(WV.parse_layout_file(snap_file([("ASKING FIRST NUMBER", ALPHABET_GOOD)])))
    check("the corrected layout passes; an invisible control is not checked", good == [], good)
    edge = WV.check_layout(WV.parse_layout_file(snap_file(
        [("X", [("edgeLabel", "Label", "(window)", 770, 10, 30, 15, 1, 30, 15, "Edge")])])))
    check("a control past the window's edge: OUTSIDE", [p["kind"] for p in edge] == ["OUTSIDE"], edge)
    fb = WV.layout_feedback(bad)
    check("feedback: says LAYOUT, names the console line and the controls",
          fb.startswith("The window's LAYOUT is wrong") and "after the console line 'WINDOW OPENED'" in fb
          and "promptLabel (Label)" in fb and "messageLabel (Label)" in fb, fb[:300])
    parsed = WV.parse_layout_file("PROBE\t1\nPROBE_ERROR\tSomething: broke\n")
    check("probe errors are read", parsed["started"] and parsed["errors"] == ["Something: broke"], parsed)

    # =========================================================== 2. windows_verify with the stand-in dotnet
    print("\n2. windows_verify 1.3.0 (stand-in dotnet)")
    win_bad = M8.WINDOW_CODE + control_lines([r for r in ALPHABET_BAD[:4]]) + "\n"
    win_good = M8.WINDOW_CODE + control_lines(ALPHABET_GOOD) + "\n"
    ctx_bad = [{"filename": "HelloLogic.cs", "code": M8.LOGIC_CODE}, {"filename": "HelloWindow.cs", "code": win_bad}]
    ctx_good = [{"filename": "HelloLogic.cs", "code": M8.LOGIC_CODE}, {"filename": "HelloWindow.cs", "code": win_good}]
    r = M8.v(M8.program(M8.GOOD_RUN), lines=M8.LINES, times=M8.TIMES, ctx=ctx_bad)
    check("bad layout: FAILED / LAYOUT_FAULT at ENTRY_CHECK", (r["status"], r["kind"], r["stage"]) ==
          ("FAILED", "LAYOUT_FAULT", "ENTRY_CHECK"), {k: r.get(k) for k in ("status", "kind", "message")})
    check("the window is the owner of the fault", r.get("layout_owners") == ["HelloWindow"], r.get("layout_owners"))
    check("the probe file was added to the check build", (Path(r["folder"]) / WV.PROBE_FILENAME).exists())
    check("feedback lists the layout problems", "LAYOUT is wrong" in (r.get("feedback") or "")
          and "promptLabel" in r["feedback"], r.get("feedback"))
    r = M8.v(M8.program(M8.GOOD_RUN), lines=M8.LINES, times=M8.TIMES, ctx=ctx_good)
    check("clean layout: PASSED, the message says the screen check passed",
          r["status"] == "PASSED" and "screen check" in r["message"] and r.get("layout_snapshots") == 4, r.get("message"))
    wrong = [(0.0, "WINDOW OPENED"), (0.0, "LINE 1 shown"), (0.3, "LINE 3 shown"), (0.6, "WINDOW CLOSED")]
    r = M8.v(M8.program(wrong), lines=M8.LINES, times=M8.TIMES, ctx=ctx_bad)
    check("wrong line AND bad layout: both reported in one feedback (first kind PROGRAM_OUTPUT_MISMATCH)",
          r["kind"] == "PROGRAM_OUTPUT_MISMATCH" and r.get("kinds") == ["PROGRAM_OUTPUT_MISMATCH", "LAYOUT_FAULT"]
          and "<-- differs" in r["feedback"] and "LAYOUT is wrong" in r["feedback"], r.get("kinds"))
    r = M8.v(M8.program(M8.GOOD_RUN), ui="", lines=M8.LINES, times=M8.TIMES)
    check("a console program gets no probe and no screen check",
          r["status"] == "PASSED" and not (Path(r["folder"]) / WV.PROBE_FILENAME).exists()
          and not r.get("layout_checked"), r.get("message"))
    r = M8.v(M8.program(M8.GOOD_RUN), lines=M8.LINES,
             ctx=[{"filename": WV.PROBE_FILENAME, "code": "// mine"}])
    check("a project file with the probe's reserved name: INFRA_ERROR / VERIFY_ERROR",
          (r["status"], r["kind"]) == ("INFRA_ERROR", "VERIFY_ERROR"), r.get("message"))
    r = WV.verify("ENTRY_POINT", "Program.cs", M8.program(M8.GOOD_RUN), ctx_good, label="m9", root=TMP / "verify_checks",
                  ui="winforms", namespace="W", expected_lines=M8.LINES, expected_times=M8.TIMES, layout_check=False)
    check("layout_check=False: no probe, no screen check (the earlier behaviour)",
          r["status"] == "PASSED" and not r.get("layout_checked"), r.get("message"))
    # times: lines with "-" are checked for order only, the others still for time
    late = [(0.0, "WINDOW OPENED"), (0.0, "LINE 1 shown"), (0.3, "LINE 2 shown"), (1.4, "WINDOW CLOSED")]
    r = M8.v(M8.program(late), lines=M8.LINES, times=["0 ms", "0 ms", "300 ms", "-"], ctx=ctx_good)
    check("a line with time '-' arriving late is NOT a timing fault (order only)",
          r["status"] == "PASSED" and "3 of 4 lines have a time" in r["message"], r.get("message"))
    r = M8.v(M8.program([(0.0, "WINDOW OPENED"), (0.0, "LINE 1 shown"), (0.9, "LINE 2 shown"), (1.0, "WINDOW CLOSED")]),
             lines=M8.LINES, times=["0 ms", "0 ms", "300 ms", "-"], ctx=ctx_good)
    check("... but a timed line arriving late still is (the alphabet run skipped all times)",
          r["kind"] == "PROGRAM_TIMING" and "LINE 2 shown" in r["feedback"], r.get("feedback"))
    # a probe that does not work is the orchestrator's problem
    real_probe = WV.PROBE_SOURCE
    WV.PROBE_SOURCE = "// broken probe: no LayoutProbe class here\n"
    r = M8.v(M8.program(M8.GOOD_RUN), lines=M8.LINES, times=M8.TIMES, ctx=ctx_good)
    WV.PROBE_SOURCE = real_probe
    check("screen check did not work: INFRA_ERROR / VERIFY_ERROR (not counted)",
          (r["status"], r["kind"]) == ("INFRA_ERROR", "VERIFY_ERROR") and "orchestrator" in r["message"], r.get("message"))
    check("the real probe: module initializer, console watcher, field names, error mode, reserved env variable",
          all(x in WV.PROBE_SOURCE for x in ("[ModuleInitializer]", "Console.SetOut", "GetFields",
                                            "UnhandledExceptionMode.ThrowException", "ORCHESTRATOR_LAYOUT_FILE",
                                            "TextFormatFlags.WordBreak", "FormClosing")))

    # =========================================================== 3. blame the right class
    print("\n3. run_engine 1.6.0: blame the right class")
    db = DatabaseManager(TMP / "m9.db")
    layout_fail = {"status": "FAILED", "stage": "ENTRY_CHECK", "kind": "LAYOUT_FAULT", "kinds": ["LAYOUT_FAULT"],
                   "message": "2 layout problem(s) on the window.", "layout_owners": ["HelloWindow"],
                   "feedback": "The window's LAYOUT is wrong (2 problem(s)) ...\n  - promptLabel (Label) at 0,0 "
                               "size 100x23: its text needs 312x45 px", "ms": 5,
                   "run_output": "WINDOW OPENED", "run_exit_code": 0}
    ok_b = {"status": "PASSED", "stage": "WINDOWS_BUILD", "kind": "", "message": "ok", "ms": 1}
    ok_e = {"status": "PASSED", "stage": "ENTRY_CHECK", "kind": "", "message": "ok", "ms": 1,
            "run_output": "WINDOW OPENED", "run_exit_code": 0}
    pid, ids = M8.new_project(db, "blame_layout", M8.winforms_steps())
    rec = M8.Recorder(windows_results=[ok_b, ok_b, layout_fail, ok_b, ok_e])
    res, out = run_quiet(M8.engine(db, rec).run_project, pid)
    ea, wa = db.get_attempts(ids[2]), db.get_attempts(ids[1])
    check("all three steps COMPLETED in one run", [db.get_step(i)["status"] for i in ids] == ["COMPLETED"] * 3, out[-800:])
    check("entry point: NOT_COUNTED, then PASSED", [a["status"] for a in ea] == ["NOT_COUNTED", "PASSED"],
          [(a["status"], a["stage_reached"]) for a in ea])
    check("window: PASSED, then one counted LATE_CHECK failure, then PASSED again",
          [(a["status"], a["stage_reached"]) for a in wa][:2] == [("PASSED", "WINDOWS_BUILD"), ("FAILED", "LATE_CHECK")]
          and wa[-1]["status"] == "PASSED" and db.count_code_attempts(ids[1]) == 3,
          [(a["status"], a["stage_reached"]) for a in wa])
    check("the LATE_CHECK try holds the window's committed code and the fault",
          wa[1]["code_returned"].startswith("namespace W;\npublic class HelloWindow")
          and wa[1]["failure_summary"].startswith("LAYOUT_FAULT") and "promptLabel" in wa[1]["failure_summary"])
    names = [p["class_name"] for p in rec.sent]
    check("Pinky was asked 4 times: logic, window, entry point, window again (the re-check did not ask Pinky)",
          names == ["HelloLogic", "HelloWindow", "Program", "HelloWindow"], names)
    check("the window's new try got its committed code and the layout feedback",
          rec.sent[3]["previous_code"].startswith("namespace W;\npublic class HelloWindow")
          and "promptLabel" in rec.sent[3]["last_error"] and "YOUR PREVIOUS ATTEMPT" in rec.sent[3]["user_text"],
          rec.sent[3].get("last_error"))
    check("numbering: the late fault is the window's try 1 of round 1 (after its pass), the new try is try 2",
          (wa[1]["round_no"], wa[1]["try_no"], wa[2]["round_no"], wa[2]["try_no"]) == (1, 1, 1, 2),
          [(a["round_no"], a["try_no"]) for a in wa])
    check("the re-check used the entry point's unchanged code and said so",
          ea[1]["code_returned"] == ea[0]["code_returned"] and "no request was sent to Pinky" in ea[1]["prompt_text"]
          and "re-check" in out and "[BLAME]" in out, out[-1200:])
    check("the entry point's own counter is untouched (the blamed try is not counted)",
          db.count_code_attempts(ids[2]) == 1, db.count_code_attempts(ids[2]))

    # a crash: the class named in the error report
    crash = {"status": "FAILED", "stage": "ENTRY_CHECK", "kind": "PROGRAM_FAILED", "ms": 5, "run_exit_code": -532462766,
             "message": "The program ended with exit code -532462766.",
             "feedback": "The program crashed ...", "run_output":
                 "WINDOW OPENED\nUnhandled exception. System.NullReferenceException: Object reference not set.\n"
                 "   at W.HelloWindow.OnTick(Object sender, EventArgs e) in C:\\x\\HelloWindow.cs:line 30\n"
                 "   at System.Windows.Forms.Timer.OnTick(EventArgs e)\n   at W.Program.Main()"}
    check("crash_class: the first project class in the error report", RE.crash_class(crash["run_output"],
          ["HelloLogic", "HelloWindow", "Program"]) == "HelloWindow")
    check("crash_class: orchestrator probe and framework frames are not project classes", RE.crash_class(
        "   at OrchestratorProbe.LayoutProbe.Snapshot(String l)\n   at System.Windows.Forms.Form.Close()", ["HelloWindow"]) == "")
    pid, ids = M8.new_project(db, "blame_crash", M8.winforms_steps())
    rec = M8.Recorder(windows_results=[ok_b, ok_b, crash])
    res, out = run_quiet(M8.engine(db, rec).run_project, pid)
    wa = db.get_attempts(ids[1])
    check("a crash in the window: blamed on HelloWindow (LATE_CHECK, PROGRAM_FAILED)",
          wa[1]["stage_reached"] == "LATE_CHECK" and wa[1]["failure_summary"].startswith("PROGRAM_FAILED")
          and "the error report names HelloWindow" in out, out[-800:])
    # a program that never ends: the event owner
    timeout = {"status": "FAILED", "stage": "ENTRY_CHECK", "kind": "PROGRAM_TIMEOUT", "ms": 5, "run_exit_code": -1,
               "message": "did not end", "feedback": "The program ran for more than 120 seconds", "run_output": "x"}
    pid, ids = M8.new_project(db, "blame_timeout", M8.winforms_steps())
    rec = M8.Recorder(windows_results=[ok_b, ok_b, timeout])
    res, out = run_quiet(M8.engine(db, rec).run_project, pid)
    check("a program that never ends: blamed on the window that owns the events",
          db.get_attempts(ids[1])[1]["stage_reached"] == "LATE_CHECK" and "owns the timeline" in out, out[-600:])
    # a crash that names no project class: the entry point's own counted failure
    plain = dict(crash, run_output="Unhandled exception. System.Exception: boom\n   at System.Something.Run()")
    pid, ids = M8.new_project(db, "blame_none", M8.winforms_steps())
    rec = M8.Recorder(windows_results=[ok_b, ok_b, plain])
    res, out = run_quiet(M8.engine(db, rec).run_project, pid)
    ea = db.get_attempts(ids[2])
    check("a crash naming no project class: the entry point's own FAILED try (counted)",
          ea[0]["status"] == "FAILED" and ea[0]["stage_reached"] == "ENTRY_CHECK"
          and len(db.get_attempts(ids[1])) == 1, [(a["status"], a["stage_reached"]) for a in ea])
    # the window on its very last try: halt
    pid, ids = M8.new_project(db, "blame_halt", M8.winforms_steps())
    db.init_circuit_breaker(ids[1])
    with db.get_connection() as conn:
        conn.execute("UPDATE circuit_breakers SET cloud_escalations = 2, pinky_local_retries = 2 WHERE step_id = ?;",
                     (ids[1],))
    eng = M8.engine(db, M8.Recorder(windows_results=[ok_b, ok_b, layout_fail]))
    eng._advice_for_round = lambda sid, rnd: "stand-in advice"     # the window's round 3 already has its advice
    res, out = run_quiet(eng.run_project, pid)
    check("the window was on its last try: HALTED_TRIAGE, the entry point waits (PENDING)",
          res == RE.STEP_HALTED and db.get_step(ids[1])["status"] == "HALTED_TRIAGE"
          and db.get_step(ids[2])["status"] == "PENDING" and "HALTED, your turn" in out, (res, out[-600:]))

    # =========================================================== 4. work_order 1.4.0
    print("\n4. work_order 1.4.0: controls, clock, window rules")
    pack = WO.get_pack("csharp")
    base = M8.wo("AlphabetWindow", "CLASS", "window", ["public AlphabetWindow()"])
    base["private_state"] = [
        {"declaration": "private System.Windows.Forms.Timer timer", "meaning": "Interval 50"},
        {"declaration": "private System.Diagnostics.Stopwatch clock", "meaning": "started on Shown"},
        {"declaration": "private System.Windows.Forms.Label promptLabel", "meaning": "the question"},
        {"declaration": "private readonly System.Windows.Forms.TextBox inputBox", "meaning": "the typed number"}]
    base["controls"] = [
        {"name": "promptLabel", "type": "Label", "position": "x = 10, y = 80", "size": "AutoSize",
         "text": "\"Enter a number from 1 to 100 and press Enter:\""},
        {"name": "inputBox", "type": "TextBox", "position": "x = 10, y = 110", "size": "200 x 23", "text": "\"\""},
        {"name": "lineLabels[n]", "type": "Label", "position": "x = 10, y = 10 + 30 * n", "size": "AutoSize", "text": ""}]
    check("a complete controls list: no problems", WO.controls_problems(base, pack) == [], WO.controls_problems(base, pack))

    def problems_with(change):
        import copy
        w = copy.deepcopy(base)
        change(w)
        return " | ".join(WO.controls_problems(w, pack))
    cases = [
        ("no controls at all", lambda w: w.update(controls=[]), "list every control"),
        ("position without y", lambda w: w["controls"][0].update(position="x = 10"), "must give x and y"),
        ("size missing", lambda w: w["controls"][1].update(size="wide"), "size must be"),
        ("unknown type", lambda w: w["controls"][1].update(type="Gadget"), "not a known control"),
        ("a control field not listed", lambda w: w["controls"].pop(1), "private field 'inputBox' is a TextBox"),
        ("a listed control with no field", lambda w: w["controls"].append(
            {"name": "resultLabel", "type": "Label", "position": "x = 10, y = 150", "size": "AutoSize", "text": ""}),
         "no private field 'resultLabel'"),
        ("type differs from the field", lambda w: w["controls"][0].update(type="Button"), "is a Label, not a Button"),
        ("name[n] without n in its position", lambda w: w["controls"][2].update(position="x = 10, y = 10"),
         "in terms of n"),
        ("a timer without the clock", lambda w: w["private_state"].pop(1), "no clock"),
        ("a logic class with controls", lambda w: w.update(role="logic"), "only the window class"),
    ]
    for label, change, expect in cases:
        got = problems_with(change)
        check(f"controls check finds: {label}", expect in got, got)
    base2 = dict(base, standard_prohibitions=pack.standard_prohibitions("CLASS", "AlphabetWindow", [], "winforms", "window"))
    text = WO.render_prompt(base2)
    check("Pinky's prompt has CONTROLS AND POSITIONS with every control and its declaration",
          "CONTROLS AND POSITIONS" in text
          and "- private System.Windows.Forms.Label promptLabel: at x = 10, y = 80, size AutoSize" in text
          and "- private readonly System.Windows.Forms.TextBox inputBox: at x = 10, y = 110, size 200 x 23" in text
          and "lineLabels[n]: a Label created while running, for each n" in text, text[-1500:])
    state_part = text.split("PRIVATE STATE")[1].split("CONTROLS AND POSITIONS")[0] if "PRIVATE STATE" in text else ""
    check("a control field is listed once (not again under PRIVATE STATE); other fields stay there",
          "promptLabel" not in state_part and "inputBox" not in state_part and "Stopwatch clock" in state_part,
          state_part)
    long_wo = dict(base2, handlers=[{"trigger": "each tick", "timeline_steps": [1], "actions": ["x" * 600]}])
    warn = WO.warnings_for(long_wo)
    check("a very long action is a WARNING, not a stop", any("600 characters" in w for w in warn)
          and not any("600 characters" in x for x in WO.check_work_order(long_wo, {"classes": [], "timeline": []})),
          warn)
    nouse = dict(base2, uses=[{"class": "AlphabetLogic", "members": []}], depends_on=["AlphabetLogic"])
    check("a dependency it calls nothing of: a WARNING, not a stop; the prompt says 'not called directly'",
          any("calls none of its members" in w for w in WO.warnings_for(nouse))
          and not any("list the member names" in x for x in WO.check_work_order(nouse, {"classes": [], "timeline": []}))
          and "- AlphabetLogic: not called directly by this class" in WO.render_prompt(nouse))
    big = dict(base2, extra_prohibitions=["Do not use the number " + str(n) + " anywhere." for n in range(300)])
    check("a prompt over the size limit is a WARNING, not a stop", any("Pinky's own size check" in w
          for w in WO.warnings_for(big)))
    check("the window's DO NOT list has the clock, Enter and position rules",
          "System.Diagnostics.Stopwatch" in text and "e.SuppressKeyPress = true" in text
          and "exactly at the position and size" in text)
    check("the three window rules are short (under 300 characters together)",
          sum(len(r) for r in pack.WINFORMS_WINDOW_RULES[3:]) < 300,
          sum(len(r) for r in pack.WINFORMS_WINDOW_RULES[3:]))
    check("logic classes do not get the window rules", not set(pack.WINFORMS_WINDOW_RULES) & set(
        pack.standard_prohibitions("CLASS", "AlphabetLogic", [], "winforms", "logic")))
    old = dict(base2, form_version=2)
    try:
        WO.render_prompt(old)
        check("a form version 2 work order: OLD_FORM (re-ingest)", False)
    except WO.WorkOrderError as e:
        check("a form version 2 work order: OLD_FORM (re-ingest)", e.kind == "OLD_FORM" and FORM3 in e.message, e.message)
    pk = WO.add_model_texts({"language": "csharp", "unit_type": "CLASS", "class_name": "AlphabetWindow",
                             "namespace": "A", "filename": "AlphabetWindow.cs", "prompt": text, "ui_framework": "winforms"})
    check("rule 8 for the model: carry out every instruction including positions and sizes",
          "including every position, size and text" in pk["system_text"])

    # =========================================================== 5. ingest and settings
    print("\n5. ingest 1.3.0 and conductor_config 2.6.0")
    import ingest as IN
    ws = IN.WORK_ORDER_SYSTEM
    check("Gemini is told about controls (rule 12): fields, positions, sizes, no overlap",
          '"controls"' in ws and "12. controls" in ws and "NO two controls overlap" in ws)
    check("outline rule 12: timing decisions are tested logic methods taking the clock time; the window stays small",
          "12. THE WINDOW STAYS SMALL" in IN.OUTLINE_SYSTEM and "ForwardTextAt(long elapsedMs)" in IN.OUTLINE_SYSTEM)
    check("Gemini is told the clock rule (Stopwatch, Interval = 50, never count ticks) and the Enter rule",
          "System.Diagnostics.Stopwatch clock" in ws and "Interval = 50" in ws and "never from counting ticks" in ws
          and "e.SuppressKeyPress = true" in ws)
    check("the review walks the handlers with the clock and checks positions",
          "CLOCK time" in IN.REVIEW_SYSTEM and "no two controls overlap" in IN.REVIEW_SYSTEM)
    check("program run limit 120 s (typing programs)", cfg.WINDOWS_RUN_TIMEOUT == 120.0, cfg.WINDOWS_RUN_TIMEOUT)
    import io
    import run_log as RL
    screen, logf = io.StringIO(), io.StringIO()
    tee = RL._Tee(screen, logf, [], colour=True)
    tee.write("[STOP] WORK_ORDER_INVALID:\n     WARNING: long\n  [PASS] expected: FAILED\nplain\n")
    shown = screen.getvalue()
    check("run_log 1.1.0: red [STOP], yellow WARNING, an expected [PASS] ... FAILED not coloured, plain lines plain",
          RL.RED + "[STOP] WORK_ORDER_INVALID:" + RL.RESET in shown and RL.YELLOW + "     WARNING: long" + RL.RESET in shown
          and "\n  [PASS] expected: FAILED\n" in shown and shown.endswith("\nplain\n"), repr(shown))
    check("run_log 1.1.0: the log file never gets colour codes", "\033" not in logf.getvalue(), repr(logf.getvalue()))
    check("run_log 1.1.0: no colours when the output is not a terminal", RL.colours_wanted(io.StringIO()) is False)

    # =========================================================== summary
    shutil.rmtree(TMP / "verify_checks", ignore_errors=True)
    failed = [r for r in RESULTS if not r[1]]
    print("")
    print("=" * 60)
    print(f"ALL {len(RESULTS)} CHECKS PASSED" if not failed else f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
    print("=" * 60)
    try:
        shutil.rmtree(TMP, ignore_errors=True)
    except Exception:
        pass
    return 0 if not failed else 1


FORM3 = "version 3"

if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_milestone9", main))

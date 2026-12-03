r"""windows_verify.py - ZenBook Conductor: build and test a class on Windows before it is committed.

VERSION 1.4.3  (internal names harness -> orchestrator, CR 49; 1.4.2 harness -> orchestrator, CR 48; 1.4.1 help text for the new folder layout, CR 22; split into parts; 1.3.0 milestone 9: the screen check; 1.2.0 milestone 8; 1.0.0 milestone 5)

Pinky has already written, built and tested the class on Linux. Before the conductor commits it, this file does
the same work again on the ZenBook, in a brand-new folder under  C:\AI\Orchestrator\data\verify\ :
  * the project's finished classes + the new class are built (same project settings as Pinky: net8.0,
    ImplicitUsings and Nullable enabled, the same xUnit package versions);
  * if tests were supplied, the same xUnit test file is built and run, and the results are read from a .trx file;
  * for the ENTRY_POINT class, the whole project is built as a program and RUN ONCE: it must end normally
    (exit code 0) within the time limit. Its screen output is kept, each line with the moment it arrived.
  * (1.1.0) if the step supplies EXPECTED LINES (the entry point's expected_output_lines, copied from the approved
    timeline), the program's console lines must equal them exactly and in order; if it also supplies their TIMES,
    each line must arrive at its time, measured from the first line, give or take PROGRAM_TIMING_TOLERANCE.
  * (1.1.0) window programs (ui="winforms"): the window class and the entry point are built as net8.0-windows with
    Windows Forms (the entry point as WinExe). The window class is build-only (no tests); the entry point is run
    once - you SEE the window - and checked as above. Logic classes are unchanged (net8.0 + tests).

Result (a dictionary) - status is one of:
  PASSED       built, tests passed (and, for the entry point, the program ran and ended cleanly)
  FAILED       the code is the problem: counted as a try. kind = WINDOWS_BUILD_FAILED, WINDOWS_TEST_BUILD_FAILED,
               WINDOWS_TESTS_FAILED, WINDOWS_TEST_TIMEOUT, PROGRAM_FAILED (non-zero exit), PROGRAM_TIMEOUT,
               PROGRAM_OUTPUT_MISMATCH (console lines differ from the expected lines), PROGRAM_TIMING (a line came
               too early or too late)
  INFRA_ERROR  the machinery is the problem: NOT counted, the run stops. kind = DOTNET_MISSING, RESTORE_FAILED,
               BUILD_TIMEOUT, TEST_RUNNER_ERROR, NO_TESTS_FOUND, VERIFY_ERROR

Command line (from C:\AI\Orchestrator\code):
    python windows_verify.py preflight     builds and tests a known-GOOD Greeter (must PASS) and a known-BROKEN one
                                           (must FAIL with WINDOWS_TESTS_FAILED), then builds and runs a tiny entry
                                           point. The first run downloads the xUnit packages (can take a minute).
    python windows_verify.py preflight-window
                                           (1.1.0) a hand-written WINDOW program: builds the window class (build
                                           only), then builds and RUNS the program - a window opens for about 10 s and
                                           closes itself - and checks its 12 console lines and their times. Then a
                                           deliberately too-fast window (must FAIL with PROGRAM_TIMING) and a wrong
                                           line list (must be caught). The first run may download the Windows Forms
                                           parts. Prints the measured time of every line.

WHERE THINGS ARE (1.4.0)
  windows_verify.py          this file: verify() (the whole check of one class), both preflights and the command line.
                             It still offers every name the other files and the checks use (import windows_verify as
                             WV; WV.verify, WV.check_layout, WV.DOTNET ... unchanged). verify() stays here because the
                             self-checks put stand-ins into this file's names (DOTNET, the time limits,
                             TIMING_TOLERANCE, PROBE_SOURCE).
  wincheck/basics.py         settings (the same as Pinky's), time limits, the dotnet command, the error class
  wincheck/projects.py       project files (.csproj) and the verify folders
  wincheck/process.py        running dotnet and the finished program (the program's lines timed as they arrive)
  wincheck/program_check.py  comparing the program's console lines and their times with the plan
  wincheck/screen_check.py   the screen check: the conductor's own probe (C#), reading its file, the layout rules
  wincheck/summaries.py      summaries of build and test output (same rules as Pinky)
  wincheck/samples.py        the known programs the two preflights build and run

CHANGELOG
---------
1.4.3  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   the screen-check error messages say "the orchestrator's problem" (was "the harness's"); the probe's new
                   names come from wincheck/screen_check.py 1.0.1.
                   No change in what the program does.
1.4.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.4.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.4.0  2026-11-28  SPLIT INTO PARTS (user's request 01:31 and 18:41: the 1,253-line file was hard to manage). The code
                   was cut out of 1.3.1 by its exact line ranges and moved WORD FOR WORD into the wincheck folder (see
                   WHERE THINGS ARE). NO BEHAVIOUR CHANGE (the only visible difference: results carry verify_version
                   1.4.0). Proof: every function, class and setting of 1.3.1 appears unchanged in exactly one new file
                   and compiles to the same code; every function finds every outside name it uses; every earlier
                   check passes UNCHANGED.
1.3.1  2026-11-28  the screen check's first real run (00:54) found a REAL fault in the harness's own good preflight window:
                   the ZenBook's screen is scaled to about 200%, so each "Hello world" label is 32 px tall, but the
                   window placed the lines 25 px apart - every line overlapped the next by 7 px (invisible to the eye
                   because "Hello world" has no letters below the line). User's choice: wider spacing. The preflight
                   window now places lines 40 px apart and is 560 px tall. (Screen scaling: revisit for images/games.)
1.3.0  2026-11-28  MILESTONE 9, THE SCREEN CHECK (the user chose option 4a): the harness measures the real window itself.
                   * For the entry point of a window program, the conductor's OWN file HarnessLayoutProbe.cs
                     (PROBE_SOURCE; never sent to Pinky, a reserved file name) is added to the check build. It is
                     switched on only by the environment variable HARNESS_LAYOUT_FILE of the check run. Then every
                     console line passes through unchanged and, right after it (and when a window closes), every
                     control of every open window is written to verify\<folder>\layout_snapshots.txt: field name
                     (by reflection), type, position, size, visible, the room its text needs, text. It also makes an
                     error inside the window END the program with its error report instead of waiting in a dialog.
                   * check_layout(): TEXT_CUT_OFF (a Label's text needs more room than it has, wrapping allowed),
                     OVERLAP (two visible controls of the same parent cover each other; empty labels included),
                     OUTSIDE (not inside the window / its container). New FAILED kind LAYOUT_FAULT (counted), feedback
                     names the controls and the console line after which each problem was first seen; the result
                     carries layout_owners (the window class) for run_engine's blame. A probe that did not work =
                     INFRA_ERROR / VERIFY_ERROR (the harness's problem, not counted).
                   * Wrong lines, wrong timing and layout faults of one run are reported TOGETHER in one feedback
                     (kind = the first; "kinds" lists all).
                   * TIMING for every line that HAS a time: a line whose time is "-" (depends on typing) is checked for
                     order only; before, one such line switched the timing check off for the whole run (alphabet_adder:
                     FORWARD DONE came 0.61 s late and nobody noticed).
                   * preflight-window: also a deliberately BAD layout window (must be LAYOUT_FAULT with all three
                     kinds, controls named as in the code) and a window that CRASHES (must end at once; the error
                     report must name CrashWindow).
                   * verify(layout_check=True) can switch the screen check off (for comparisons).
1.2.0  2026-11-27  the user decides when a program runs: verify() takes before_run (a function asked right before the
                   entry point's check run; False = do not run: INFRA_ERROR / RUN_DECLINED, not counted). The result
                   carries program_dir (the built program's folder) so the run engine can copy the checked program
                   to projects\<name>\app\.
1.1.0  2026-11-26  MILESTONE 8 (window programs; the user's decisions B and D):
                   * verify() takes ui="winforms" (window class / window program's entry point: net8.0-windows,
                     UseWindowsForms, entry point WinExe, RootNamespace = the class's namespace so
                     ApplicationConfiguration is found), expected_lines and expected_times.
                   * The program is run with its console lines read AS THEY ARRIVE (a small reader thread inside this
                     one run; nothing else runs at the same time), each stamped with its arrival time.
                   * New FAILED kinds (counted, feedback to the next try): PROGRAM_OUTPUT_MISMATCH (lines differ, in
                     order, from the expected lines; the feedback lists expected vs actual) and PROGRAM_TIMING (a line
                     more than PROGRAM_TIMING_TOLERANCE away from its time; the feedback lists the late/early lines).
                   * Tests with ui set are refused (VERIFY_ERROR): a window class is build-only.
                   * New command:  python windows_verify.py preflight-window  (see above). Both preflights are now
                     written to logs\ (run_log.py).
1.0.0  2026-11-24  new.
"""

import os
import re
import sys
import time
import shutil
import signal
import datetime
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg

VERIFY_VERSION = "1.4.3"

# (1.4.0) the parts of the Windows check; every name is still offered here, so other files and the checks
# see no change. verify() stays in THIS file: the self-checks put stand-ins into this file's names (DOTNET,
# the time limits, TIMING_TOLERANCE, PROBE_SOURCE) and verify() reads them from here.
from wincheck.basics import (IMPLICIT_USINGS, NULLABLE, TEST_PACKAGES, PROJECT_FILE, TEST_FOLDER,
                             TEST_PROJECT_FILE, TRX_FOLDER, TRX_FILE, BUILD_TIMEOUT, TEST_TIMEOUT, RUN_TIMEOUT,
                             KEEP_VERIFY_FOLDERS, FEEDBACK_MAX_LINES, FEEDBACK_MAX_LINES_PER_TEST,
                             RUN_OUTPUT_MAX_CHARS, TIMING_TOLERANCE, UI_KINDS, DOTNET, _ERROR_LINE,
                             _FOLDER_NAME, VerifyInfra)  # noqa: F401
from wincheck.projects import (framework_for, make_csproj, make_test_csproj, _read_text, _write, _safe_rel,
                               new_folder, cleanup_old_folders)  # noqa: F401
from wincheck.process import (dotnet_env, _kill_tree, run_command, run_program_timed)  # noqa: F401
from wincheck.program_check import (parse_seconds, timed_text, check_program_output)  # noqa: F401
from wincheck.screen_check import (PROBE_FILENAME, LAYOUT_FILE, LAYOUT_ENV, LAYOUT_MAX_PROBLEMS,
                                   TEXT_CONTROL_TYPES, PROBE_SOURCE, parse_layout_file, _where, _short,
                                   check_layout, layout_feedback)  # noqa: F401
from wincheck.summaries import (summarize_build_output, parse_trx, _test_number, summarize_test_failures,
                                _tail)  # noqa: F401
from wincheck.samples import (GOOD_GREETER, BAD_GREETER, TINY_PROGRAM, WIN_LOGIC, WIN_WINDOW, WIN_PROGRAM,
                              WIN_BAD_LAYOUT, WIN_BAD_PROGRAM, WIN_CRASH, WIN_CRASH_PROGRAM,
                              WIN_EXPECTED_LINES, WIN_EXPECTED_TIMES)  # noqa: F401


# ======================================================================================
# the check
# ======================================================================================

def _result(status: str, stage: str = "", kind: str = "", message: str = "", feedback: str = "") -> Dict[str, Any]:
    return {"status": status, "stage": stage, "kind": kind, "message": message, "feedback": feedback,
            "build_output": "", "test_output": "", "run_output": "", "run_exit_code": None,
            "tests_passed": 0, "tests_failed": 0, "ms": 0, "folder": "", "verify_version": VERIFY_VERSION,
            "run_timed_output": "", "run_lines": [], "output_checked": "", "program_dir": ""}


def verify(unit_type: str, filename: str, code: str, context_files: List[Dict[str, str]],
           test_code: str = "", test_filename: str = "", label: str = "verify",
           root: Optional[Path] = None, keep: int = KEEP_VERIFY_FOLDERS, ui: str = "", namespace: str = "",
           expected_lines: Optional[List[str]] = None, expected_times: Optional[List[Any]] = None,
           before_run=None, layout_check: bool = True) -> Dict[str, Any]:
    """Build (and test, and for an entry point run) one class on this computer. Never raises.
    ui="winforms": window class / window program (net8.0-windows). expected_lines / expected_times: what the
    entry point's run must print, and when (from the approved timeline)."""
    started = time.monotonic()
    res = _result("INFRA_ERROR")
    stage = "WINDOWS_BUILD"
    entry = (unit_type or "").upper() == "ENTRY_POINT"
    ui = (ui or "").strip().lower()
    try:
        if ui and ui not in UI_KINDS:
            raise VerifyInfra("VERIFY_ERROR", f"Program kind '{ui}' cannot be built here (only {', '.join(UI_KINDS)}).")
        if ui and test_code.strip():
            raise VerifyInfra("VERIFY_ERROR", "A window class is build-only: tests cannot be run on it.")
        folder = new_folder(label, root)
        res["folder"] = str(folder)
        _write(folder / PROJECT_FILE, make_csproj(entry, ui, namespace))
        for item in list(context_files) + [{"filename": filename, "code": code}]:
            if Path(_safe_rel(item["filename"])).name.lower() == PROBE_FILENAME.lower():
                raise VerifyInfra("VERIFY_ERROR", f"{PROBE_FILENAME} is a name reserved for the orchestrator's screen check.")
            _write(folder / _safe_rel(item["filename"]), item["code"])
        probe_on = entry and ui == "winforms" and layout_check
        if probe_on:
            _write(folder / PROBE_FILENAME, PROBE_SOURCE)

        # ---- build ------------------------------------------------------------------------------------
        rc, out, timed_out = run_command(
            [*DOTNET, "build", PROJECT_FILE, "-c", "Debug", "--nologo", "-v", "minimal", "--no-incremental",
             "-nodeReuse:false", "-p:UseSharedCompilation=false"], folder, BUILD_TIMEOUT)
        res["build_output"] = out
        if timed_out:
            raise VerifyInfra("BUILD_TIMEOUT", f"The Windows build did not finish within {BUILD_TIMEOUT:.0f} s.")
        if rc != 0:
            if re.search(r"\bNU1(?:301|101|102|103)\b", out):
                raise VerifyInfra("RESTORE_FAILED", "NuGet could not fetch packages on the ZenBook (internet access?).")
            res.update(_result("FAILED", stage, "WINDOWS_BUILD_FAILED", "The class did not build on Windows.",
                               "It built on Linux but NOT on Windows:\n" + summarize_build_output(out, folder)))
            res["build_output"], res["folder"] = out, str(folder)
            return res

        # ---- tests ------------------------------------------------------------------------------------
        if test_code.strip():
            if entry:
                raise VerifyInfra("VERIFY_ERROR", "Tests for an entry point are not supported.")
            stage = "WINDOWS_TEST"
            tdir = folder / TEST_FOLDER
            _write(tdir / TEST_PROJECT_FILE, make_test_csproj())
            _write(tdir / _safe_rel(test_filename or "Tests.cs"), test_code)
            rc, tout, timed_out = run_command(
                [*DOTNET, "test", TEST_PROJECT_FILE, "-c", "Debug", "--nologo", "-v", "minimal",
                 "-nodeReuse:false", "-p:UseSharedCompilation=false",
                 "--logger", f"trx;LogFileName={TRX_FILE}", "--results-directory", str(folder / TRX_FOLDER)],
                tdir, TEST_TIMEOUT)
            res["test_output"] = tout
            if timed_out:
                res.update({"status": "FAILED", "stage": stage, "kind": "WINDOWS_TEST_TIMEOUT",
                            "message": f"The tests did not finish within {TEST_TIMEOUT:.0f} s on Windows.",
                            "feedback": "The tests never finished on Windows. Look for an endless loop or a wait that never ends."})
                return res
            if rc != 0 and re.search(r"\bNU1(?:301|101|102|103)\b", tout):
                raise VerifyInfra("RESTORE_FAILED",
                                  "NuGet could not fetch the test packages (xunit etc.) on the ZenBook.")
            results = parse_trx(folder / TRX_FOLDER / TRX_FILE)
            if results is None:
                if _ERROR_LINE.search(tout):
                    res.update({"status": "FAILED", "stage": stage, "kind": "WINDOWS_TEST_BUILD_FAILED",
                                "message": "The class built, but the tests do not compile against it on Windows.",
                                "feedback": "The tests could not be compiled against your class on Windows:\n"
                                            + summarize_build_output(tout, folder)})
                    return res
                raise VerifyInfra("TEST_RUNNER_ERROR",
                                  f"The Windows test run produced no results (exit code {rc}).\n{_tail(tout)}")
            total = len(results)
            passed = sum(1 for r in results if r["outcome"] == "Passed")
            failed = sum(1 for r in results if r["outcome"] not in ("Passed", "NotExecuted"))
            res["tests_passed"], res["tests_failed"] = passed, failed
            if total == 0:
                raise VerifyInfra("NO_TESTS_FOUND", "The test file contained no runnable tests.")
            if failed:
                res.update({"status": "FAILED", "stage": stage, "kind": "WINDOWS_TESTS_FAILED",
                            "message": f"{failed} of {total} tests failed on Windows.",
                            "feedback": summarize_test_failures(results)})
                return res
            if rc != 0:
                raise VerifyInfra("TEST_RUNNER_ERROR",
                                  f"All {total} tests passed but the runner reported exit code {rc}.\n{_tail(tout)}")

        # ---- entry point: run the program once ----------------------------------------------------------
        if entry:
            stage = "ENTRY_CHECK"
            dll = folder / "bin" / "Debug" / framework_for(ui) / (Path(PROJECT_FILE).stem + ".dll")
            if not dll.exists():
                raise VerifyInfra("VERIFY_ERROR", f"The program was built but {dll.name} was not found.")
            res["program_dir"] = str(dll.parent)
            if before_run is not None and not before_run():
                raise VerifyInfra("RUN_DECLINED", "You chose not to run the program now.")
            rc, run_lines, timed_out = run_program_timed(
                [*DOTNET, str(dll)], folder, RUN_TIMEOUT,
                extra_env={LAYOUT_ENV: str(folder / LAYOUT_FILE)} if probe_on else None)
            rout = "\n".join(text for _, text in run_lines)
            res["run_output"] = (rout or "")[-RUN_OUTPUT_MAX_CHARS:]
            res["run_timed_output"] = timed_text(run_lines)[-RUN_OUTPUT_MAX_CHARS:]
            res["run_lines"] = [[round(t, 3), text] for t, text in run_lines]
            res["run_exit_code"] = rc
            if timed_out:
                res.update({"status": "FAILED", "stage": stage, "kind": "PROGRAM_TIMEOUT",
                            "message": f"The program did not end within {RUN_TIMEOUT:.0f} s and was stopped.",
                            "feedback": (f"The program ran for more than {RUN_TIMEOUT:.0f} seconds and was stopped. "
                                         "It must end by itself: no endless loop, no waiting for a key or input.\n"
                                         "Last output:\n" + _tail(rout))})
                return res
            if rc != 0:
                res.update({"status": "FAILED", "stage": stage, "kind": "PROGRAM_FAILED",
                            "message": f"The program ended with exit code {rc}.",
                            "feedback": f"The program crashed or ended with exit code {rc}. Last output:\n" + _tail(rout, 15)})
                return res
            problems: List[Tuple[str, str, str]] = []      # 1.3.0: output, timing and layout reported together
            if expected_lines:
                found = check_program_output(run_lines, expected_lines, expected_times, TIMING_TOLERANCE)
                timed = [x for x in (expected_times or []) if parse_seconds(x) is not None]
                times_usable = bool(expected_times) and len(expected_times) == len(
                    [x for x in expected_lines if str(x).strip()]) and parse_seconds(expected_times[0]) is not None
                res["output_checked"] = (f"lines + times ({len(timed)} of {len(expected_times)} lines have a time)"
                                         if times_usable and len(timed) < len(expected_times)
                                         else "lines + times" if times_usable else "lines")
                if found:
                    problems.append(found)
            # ---- 1.3.0: the screen check (window programs) -----------------------------------------------
            if probe_on:
                parsed = parse_layout_file(_read_text(folder / LAYOUT_FILE))
                res["layout_snapshots"] = len(parsed["snapshots"])
                if not parsed["started"] or parsed["errors"]:
                    raise VerifyInfra("VERIFY_ERROR", "The orchestrator's screen check did not work in this run "
                                      f"(started: {parsed['started']}; "
                                      f"{'; '.join(parsed['errors'][:3]) or 'no snapshots'}). "
                                      "This is the orchestrator's problem, not the code's.")
                if run_lines and not parsed["snapshots"]:
                    raise VerifyInfra("VERIFY_ERROR", "The program wrote console lines, but the screen check recorded "
                                      "no window snapshot. This is the orchestrator's problem, not the code's.")
                layout = check_layout(parsed)
                res["layout_problems"] = [p["text"] for p in layout]
                res["layout_owners"] = sorted({p["form"] for p in layout})
                res["layout_checked"] = True
                if layout:
                    problems.append(("LAYOUT_FAULT", f"{len(layout)} layout problem(s) on the window.",
                                     layout_feedback(layout)))
            if problems:
                kind, message, _ = problems[0]
                res.update({"status": "FAILED", "stage": stage, "kind": kind,
                            "kinds": [p[0] for p in problems],
                            "message": " ".join(p[1] for p in problems),
                            "feedback": "\n\n".join(p[2] for p in problems)})
                return res

        res.update({"status": "PASSED", "stage": stage, "kind": "",
                    "message": "Built" + (f", {res['tests_passed']} tests passed" if test_code.strip() else "")
                               + (", program ran and ended cleanly" if entry else "")
                               + (f", its console output matched the expected {res.get('output_checked')}"
                                  if entry and res.get("output_checked") else "")
                               + (f", the window layout passed the screen check ({res.get('layout_snapshots')} "
                                  "snapshots)" if entry and res.get("layout_checked") else "")
                               + (f" ({framework_for(ui)}, build only)" if ui and not entry else "")
                               + " on Windows."})
        return res
    except VerifyInfra as e:
        res.update({"status": "INFRA_ERROR", "stage": stage, "kind": e.kind, "message": e.message})
        return res
    except Exception as e:
        res.update({"status": "INFRA_ERROR", "stage": stage, "kind": "VERIFY_ERROR",
                    "message": f"Unexpected error in the Windows check: {type(e).__name__}: {e}"})
        return res
    finally:
        res["ms"] = int((time.monotonic() - started) * 1000)
        try:
            cleanup_old_folders(root, keep)
        except Exception:
            pass


# ======================================================================================
# preflight (command line); the sample programs are in wincheck/samples.py
# ======================================================================================

def preflight() -> int:
    import test_generator as TG
    tests = TG.generate_test_file("Greeter", "HelloApp", TG.GREETER_TEST_CASES)
    print(f"windows_verify {VERIFY_VERSION} preflight. Folders under: {cfg.VERIFY_DIR}")
    print("The first run downloads the xUnit packages; please wait (up to a few minutes).\n")
    ok = True

    def show(title, r, want_status, want_kind=""):
        nonlocal ok
        good = r["status"] == want_status and (not want_kind or r["kind"] == want_kind)
        ok = ok and good
        print(f"[{'OK ' if good else 'BAD'}] {title}: {r['status']} {r['kind']} ({r['ms'] / 1000:.1f} s) {r['message']}")
        if not good:
            print("      expected", want_status, want_kind)
            for part in ("feedback", "build_output", "test_output"):
                if r.get(part):
                    print(f"      --- {part} (last lines) ---\n" + "\n".join("      " + ln for ln in _tail(r[part], 15).splitlines()))
        return r

    show("good Greeter + 5 tests", verify("CLASS", "Greeter.cs", GOOD_GREETER, [], tests, "GreeterTests.cs",
                                          "preflight_good"), "PASSED")
    r = show("broken Greeter + 5 tests", verify("CLASS", "Greeter.cs", BAD_GREETER, [], tests, "GreeterTests.cs",
                                                "preflight_bad"), "FAILED", "WINDOWS_TESTS_FAILED")
    if r["feedback"]:
        print("      feedback that would go to Pinky:\n" + "\n".join("        " + ln for ln in r["feedback"].splitlines()[:8]))
    r = show("entry point run once", verify("ENTRY_POINT", "Program.cs", TINY_PROGRAM,
                                            [{"filename": "Greeter.cs", "code": GOOD_GREETER}],
                                            label="preflight_entry"), "PASSED")
    if r["run_output"]:
        print("      program output:\n" + "\n".join("        " + ln for ln in r["run_output"].strip().splitlines()))
    print("\nPREFLIGHT PASSED" if ok else "\nPREFLIGHT FAILED (see the lines marked BAD)")
    return 0 if ok else 1


def preflight_window() -> int:
    print(f"windows_verify {VERIFY_VERSION} preflight-window. Folders under: {cfg.VERIFY_DIR}")
    print("A window will open twice (about 10 s, then about 5 s) and close by itself. Do not click it.")
    print("The first build may download the Windows Forms parts; please wait.\n")
    ok = True
    window = WIN_WINDOW.replace("INTERVAL_MS", "1000")
    ctx_logic = [{"filename": "LineLogic.cs", "code": WIN_LOGIC}]

    def show(title, r, want_status, want_kind=""):
        nonlocal ok
        good = r["status"] == want_status and (not want_kind or r["kind"] == want_kind)
        ok = ok and good
        print(f"[{'OK ' if good else 'BAD'}] {title}: {r['status']} {r['kind']} ({r['ms'] / 1000:.1f} s) {r['message']}")
        if not good:
            print("      expected", want_status, want_kind)
            for part in ("feedback", "build_output"):
                if r.get(part):
                    print(f"      --- {part} (last lines) ---\n" + "\n".join("      " + ln for ln in _tail(r[part], 15).splitlines()))
        return r

    show("window class, build only (net8.0-windows)",
         verify("CLASS", "LineWindow.cs", window, ctx_logic, label="pfwin_window", ui="winforms",
                namespace="PreflightWin"), "PASSED")
    r = show("window program run once, 12 lines and their times checked",
             verify("ENTRY_POINT", "Program.cs", WIN_PROGRAM,
                    ctx_logic + [{"filename": "LineWindow.cs", "code": window}], label="pfwin_entry",
                    ui="winforms", namespace="PreflightWin",
                    expected_lines=WIN_EXPECTED_LINES, expected_times=WIN_EXPECTED_TIMES), "PASSED")
    if r.get("run_timed_output"):
        print("      console lines as they arrived (time from the first line):")
        print("\n".join("        " + ln for ln in r["run_timed_output"].splitlines()))
        if r.get("run_lines"):
            # what the measurement says about drift: the largest distance from the planned time
            secs = [parse_seconds(x) for x in WIN_EXPECTED_TIMES]
            lines = [(t, x) for t, x in r["run_lines"] if x.strip()]
            if len(lines) == len(secs):
                worst = max(abs((t - lines[0][0]) - (e - secs[0])) for (t, _), e in zip(lines, secs))
                print(f"      largest distance from the planned time: {worst:.2f} s (allowed {TIMING_TOLERANCE} s)")
        recorded = r.get("run_lines") or []
        wrong = check_program_output([(t, x) for t, x in recorded], WIN_EXPECTED_LINES[:5] + ["LINE 9 shown"]
                                     + WIN_EXPECTED_LINES[6:])
        good = bool(wrong) and wrong[0] == "PROGRAM_OUTPUT_MISMATCH"
        ok = ok and good
        print(f"[{'OK ' if good else 'BAD'}] the same run compared with a WRONG line list: "
              f"{wrong[0] if wrong else 'not caught'}")
        if wrong:
            print("      feedback that would go to Pinky (first lines):\n"
                  + "\n".join("        " + ln for ln in wrong[2].splitlines()[:4]))
    fast = WIN_WINDOW.replace("INTERVAL_MS", "500")
    r = show("too-fast window (timer 500 ms instead of 1000 ms)",
             verify("ENTRY_POINT", "Program.cs", WIN_PROGRAM,
                    ctx_logic + [{"filename": "LineWindow.cs", "code": fast}], label="pfwin_fast",
                    ui="winforms", namespace="PreflightWin",
                    expected_lines=WIN_EXPECTED_LINES, expected_times=WIN_EXPECTED_TIMES), "FAILED", "PROGRAM_TIMING")
    if r.get("feedback"):
        print("      feedback that would go to Pinky (first lines):\n"
              + "\n".join("        " + ln for ln in r["feedback"].splitlines()[:4]))

    # ---- 1.3.0: the screen check ------------------------------------------------------------------------
    print("\nThe screen check (milestone 9): two more windows open for about 1 s each.")
    r = show("BAD layout on purpose (text cut off, overlap, outside the window)",
             verify("ENTRY_POINT", "Program.cs", WIN_BAD_PROGRAM, [{"filename": "BadWindow.cs", "code": WIN_BAD_LAYOUT}],
                    label="pfwin_layout", ui="winforms", namespace="PreflightWin",
                    expected_lines=["WINDOW OPENED", "WINDOW CLOSED"]), "FAILED", "LAYOUT_FAULT")
    kinds = " ".join(r.get("layout_problems") or [])
    found = {"cut off": "cut off" in kinds, "overlap": "overlaps" in kinds, "outside": "does not fit" in kinds,
             "names the fields": "longLabel" in kinds and "coverLabel" in kinds and "edgeLabel" in kinds,
             "owner BadWindow": r.get("layout_owners") == ["BadWindow"]}
    good = all(found.values())
    ok = ok and good
    print(f"[{'OK ' if good else 'BAD'}] all three kinds found, controls named as in the code: "
          + ", ".join(f"{k} {'yes' if v else 'NO'}" for k, v in found.items()))
    if r.get("feedback"):
        print("      feedback that would go to Pinky:\n" + "\n".join("        " + ln for ln in r["feedback"].splitlines()[:8]))
    r = show("window that CRASHES on purpose (must end at once with its error report, not wait)",
             verify("ENTRY_POINT", "Program.cs", WIN_CRASH_PROGRAM, [{"filename": "CrashWindow.cs", "code": WIN_CRASH}],
                    label="pfwin_crash", ui="winforms", namespace="PreflightWin",
                    expected_lines=["WINDOW OPENED"]), "FAILED", "PROGRAM_FAILED")
    import run_engine as _RE
    named = _RE.crash_class(r.get("run_output") or "", ["CrashWindow", "Program"])
    good = named == "CrashWindow" and r.get("ms", 99999) < 30000
    ok = ok and good
    print(f"[{'OK ' if good else 'BAD'}] the error report names the class at fault: {named or '(none found)'}"
          f" ({r.get('ms', 0) / 1000:.1f} s)")
    if not good and r.get("run_output"):
        print("      program output (last lines):\n" + "\n".join("        " + ln for ln in _tail(r["run_output"], 12).splitlines()))
    print("\nWINDOW PREFLIGHT PASSED" if ok else "\nWINDOW PREFLIGHT FAILED (see the lines marked BAD)")
    return 0 if ok else 1


if __name__ == "__main__":
    import run_log
    if len(sys.argv) > 1 and sys.argv[1] == "preflight":
        sys.exit(run_log.run("windows_verify_preflight", preflight))
    if len(sys.argv) > 1 and sys.argv[1] == "preflight-window":
        sys.exit(run_log.run("windows_verify_preflight_window", preflight_window))
    print(__doc__)
    sys.exit(2)

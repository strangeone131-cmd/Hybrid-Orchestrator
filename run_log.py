r"""run_log.py - ZenBook Conductor: every check and job writes a dated log file (what you see on screen, saved).

VERSION 1.4.0  (the Pinky flag, CR 113; 1.3.2 internal names harness -> orchestrator, CR 49; 1.3.1 harness -> orchestrator, CR 48; 1.3.0 2026-11-26, the user's request: "when I run these jobs they update a file with date and time,
                and Claude can read it as needed"; 1.1.0 colours on screen; 1.2.0 change log watch;
                1.3.0 new folder layout, CR 21)

Where the logs go (always the data folder beside the code folder, never in a check's temporary workspace):
    C:\AI\Orchestrator\data\logs\<script>_<YYYY-MM-DD_HHMMSS>.log   one file per run: a header (date, time, command),
                                                            EVERYTHING printed on screen during the run (errors
                                                            included), and a footer (end time, seconds, exit code)
    C:\AI\Orchestrator\data\logs\run_history.log               one line per run, newest at the bottom:
                                                            start time | script | exit code | seconds | result | log file

The screen output is unchanged: the log is a copy, written as the run goes (so a log of a run that was stopped or
crashed still holds everything up to that moment). What you TYPE (A / R / S, Enter) is not copied; the program's
reaction to it is. The newest 50 logs per script are kept; older ones of that script are deleted.

Used like this at the bottom of a script:
    if __name__ == "__main__":
        import run_log
        sys.exit(run_log.run("check_milestone1", main))

Command line (from C:\AI\Orchestrator\code):
    python run_log.py            shows the last 15 lines of run_history.log

Colours (1.1.0, the user's request 2026-11-28: he runs the scripts in the VS Code terminal): on SCREEN only, a line
with a problem is RED ([STOP], [HALTED], [FAIL], [BAD], FAILED, ERROR, Traceback, ... CHECKS FAILED) and a line
with a warning is YELLOW (WARNING, [BLAME], "code check:", "review: ... mismatch", "Gemini gets one chance").
A line marked [PASS] or [OK ] is never coloured (it may name a failure that was EXPECTED). The log files stay plain
text. Colours are off when the output is not a terminal, or when the environment variable NO_COLOR is set.

Change log watch (1.2.0, the user's decision 2026-11-28): every run first looks at the change log service's folders
(change_log_service.py in C:\AI\Orchestrator\code). It prints a RED line when
  * a drop file in C:\AI\Orchestrator\data\logs\change_inbox\ is older than 2 minutes (the service should have stored it
    within about 40 seconds: it is probably not running), or
  * the service's flag file C:\AI\Orchestrator\data\logs\CHANGE_LOG_ERROR.txt exists (it lists each problem; delete it
    once you have read it).
Nothing is printed when all is well. This check does not depend on Claude: it runs on your screen, in your orchestrator.
The folders can be changed with the environment variables ORCHESTRATOR_CHANGE_INBOX and ORCHESTRATOR_CHANGE_FLAG.

Pinky flag (1.4.0, CR 113; the user, 2026-12-09): every run also prints a RED line while the file
C:\AI\Orchestrator\data\logs\PINKY_WORKER_ERROR.txt exists. The llama.cpp door (llamacpp_client.py 1.2.0) adds a line
to it at every STOP of its card check (Pinky's worker not answering, Pinky's preset file not the ZenBook's, the card
holding memory before a load, a load not on the card or below its model's own figure). Read it, fix Pinky, then
delete it. ORCHESTRATOR_PINKY_FLAG names another file (the checks use a temporary one).

CHANGELOG
---------
1.4.0  2026-12-09  CR 113: the Pinky flag (see above) - PINKY_FLAG and pinky_flag_warnings(); run() and the history
                   view print its red line next to the change log's. Nothing else changed.
1.3.2  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   the environment variables that can move the change-log folders are now ORCHESTRATOR_CHANGE_INBOX and
                   ORCHESTRATOR_CHANGE_FLAG (were HARNESS_...). Nobody sets them today; the defaults are unchanged.
                   No change in what the program does.
1.3.1  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.3.0  2026-11-29  the NEW FOLDER LAYOUT (CR 21; roadmap.md section 34): C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. logs\ is now the folder "data\logs" beside the code folder (code\..\data\logs),
                   no longer next to the scripts. The change log watch defaults point at data\logs\change_inbox\ and
                   data\logs\CHANGE_LOG_ERROR.txt beside the code folder; HARNESS_CHANGE_INBOX / HARNESS_CHANGE_FLAG
                   still override them. Nothing else changed.
1.2.0  2026-11-28  change log watch (see above). Nothing else changed.
1.1.0  2026-11-28  colours on screen (red = problem, yellow = warning), see above. Log files unchanged.
1.0.0  2026-11-26  new.
"""

import os
import re
import sys
import time
import datetime
import traceback
from pathlib import Path
from typing import Callable, List, Optional

RUN_LOG_VERSION = "1.4.0"
_DATA_DIR = Path(__file__).resolve().parent.parent / "data"   # C:\AI\Orchestrator\data (beside the code folder)
LOG_DIR = _DATA_DIR / "logs"
HISTORY_FILE = "run_history.log"
KEEP_PER_SCRIPT = 50
CHANGE_INBOX = Path(os.environ.get("ORCHESTRATOR_CHANGE_INBOX", str(_DATA_DIR / "logs" / "change_inbox")))
CHANGE_FLAG = Path(os.environ.get("ORCHESTRATOR_CHANGE_FLAG", str(_DATA_DIR / "logs" / "CHANGE_LOG_ERROR.txt")))
CHANGE_STALE_SECONDS = 120
PINKY_FLAG = Path(os.environ.get("ORCHESTRATOR_PINKY_FLAG", str(_DATA_DIR / "logs" / "PINKY_WORKER_ERROR.txt")))  # (1.4.0)
RESULT_MARKERS = ("CHECKS PASSED", "CHECKS FAILED", "self-check:", "[STOP]", "DONE:", "[DONE]", "[HALTED]")


RED, YELLOW, RESET = "\033[91m", "\033[93m", "\033[0m"
_GOOD = re.compile(r"\[PASS\]|\[OK \]")
_RED = re.compile(r"\[STOP\]|\[HALTED\]|\[FAIL\]|\[BAD\]|\bFAILED\b|\bERROR\b|^Traceback|CHECKS FAILED|"
                  r"PREFLIGHT FAILED|\bException\b")
_YELLOW = re.compile(r"\bWARNING\b|\[BLAME\]|code check:|review: \d+ mismatch|Gemini gets one chance")


def colour_line(line: str) -> str:
    """A screen line with its colour (red problem / yellow warning), or unchanged."""
    if not line.strip() or _GOOD.search(line):
        return line
    if _RED.search(line):
        return RED + line + RESET
    if _YELLOW.search(line):
        return YELLOW + line + RESET
    return line


def colour_text(text: str) -> str:
    return "".join(colour_line(part[:-1]) + "\n" if part.endswith("\n") else colour_line(part)
                   for part in text.splitlines(keepends=True))


def colours_wanted(screen) -> bool:
    """True for a real terminal (VS Code, PowerShell, Windows Terminal) unless NO_COLOR is set. On Windows the
    console is switched to understand colour codes (harmless if it already does)."""
    if os.environ.get("NO_COLOR"):
        return False
    try:
        if not screen.isatty():
            return False
    except Exception:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            for which in (-11, -12):                      # stdout, stderr
                h = k.GetStdHandle(which)
                mode = ctypes.c_uint32()
                if k.GetConsoleMode(h, ctypes.byref(mode)):
                    k.SetConsoleMode(h, mode.value | 0x0004)   # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        except Exception:
            pass
    return True


class _Tee:
    """Writes to the screen AND to the log file; remembers the last lines for the history summary.
    (1.1.0) The screen copy may be coloured; the log copy never is."""

    def __init__(self, screen, log_file, tail: List[str], colour: bool = False):
        self.screen = screen
        self.log_file = log_file
        self.tail = tail
        self.colour = colour

    def write(self, text):
        shown = colour_text(text) if self.colour else text
        try:
            self.screen.write(shown)
        except UnicodeEncodeError:           # a Windows console that cannot show a character
            self.screen.write(shown.encode(self.screen.encoding or "ascii", "replace").decode(
                self.screen.encoding or "ascii", "replace"))
        try:
            self.log_file.write(text)
            self.log_file.flush()
        except Exception:
            pass
        for line in text.splitlines():
            if line.strip():
                self.tail.append(line.strip())
                del self.tail[:-200]
        return len(text)

    def flush(self):
        for s in (self.screen, self.log_file):
            try:
                s.flush()
            except Exception:
                pass

    def __getattr__(self, name):             # isatty, encoding, fileno ... come from the real screen
        return getattr(self.screen, name)


def change_log_warnings(inbox: Path = None, flag_file: Path = None, now: float = None) -> List[str]:
    """(1.2.0) The red lines about the change log service; an empty list when all is well. Never raises."""
    inbox = CHANGE_INBOX if inbox is None else inbox
    flag_file = CHANGE_FLAG if flag_file is None else flag_file
    now = time.time() if now is None else now
    out = []
    try:
        if inbox.is_dir():
            stale = []
            for p in inbox.iterdir():
                if p.is_file() and not p.name.startswith("."):
                    age = now - p.stat().st_mtime
                    if age > CHANGE_STALE_SECONDS:
                        stale.append((age, p.name))
            for age, name in sorted(stale, reverse=True):
                out.append(f"[CHANGE LOG] ERROR: {name} has waited {age / 60:.0f} min in {inbox} - "
                           "is the change log service running?")
    except Exception:
        pass
    try:
        if flag_file.is_file():
            n = len([x for x in flag_file.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()])
            out.append(f"[CHANGE LOG] ERROR: the service reported {n} problem(s) - read {flag_file}, "
                       "then delete it")
    except Exception:
        pass
    return out


def pinky_flag_warnings(flag_file: Path = None) -> List[str]:
    """(1.4.0) The red line about the Pinky flag (llamacpp_client's card check); empty when there is no flag.
    Never raises."""
    flag_file = PINKY_FLAG if flag_file is None else flag_file
    try:
        if flag_file.is_file():
            lines = [x for x in flag_file.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()]
            last = lines[-1][:120] if lines else ""
            return [f"[PINKY] ERROR: the llama.cpp door stopped {len(lines)} time(s) on Pinky's card check - read "
                    f"{flag_file}, fix Pinky, then delete it" + (f". Last: {last}" if last else "")]
    except Exception:
        pass
    return []


def _result_line(tail: List[str]) -> str:
    for line in reversed(tail):
        if any(m in line for m in RESULT_MARKERS):
            return line[:160]
    return (tail[-1][:160] if tail else "(no output)")


def _prune(script: str) -> None:
    files = sorted(LOG_DIR.glob(f"{script}_*.log"))
    for old in files[:-KEEP_PER_SCRIPT]:
        try:
            old.unlink()
        except Exception:
            pass


def run(script: str, main: Callable[[], Optional[int]]) -> int:
    """Run main() with its screen output copied into logs\\<script>_<date_time>.log; returns main's exit code."""
    start = datetime.datetime.now()
    stamp = start.strftime("%Y-%m-%d_%H%M%S")
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        path = LOG_DIR / f"{script}_{stamp}.log"
        n = 2
        while path.exists():                 # two runs in the same second must not share a file
            path = LOG_DIR / f"{script}_{stamp}_{n}.log"
            n += 1
        log_file = open(path, "w", encoding="utf-8", newline="\n")
    except Exception as e:                   # logging must never stop the real work
        print(f"[LOG] could not open a log file ({e}); running without a log.")
        return _call(main)

    log_file.write(f"=== {script}  started {start.strftime('%Y-%m-%d %H:%M:%S')}\n"
                   f"=== command: python {' '.join(sys.argv)}\n"
                   f"=== python {sys.version.split()[0]}  run_log {RUN_LOG_VERSION}\n\n")
    tail: List[str] = []
    real_out, real_err = sys.stdout, sys.stderr
    sys.stdout = _Tee(real_out, log_file, tail, colours_wanted(real_out))
    sys.stderr = _Tee(real_err, log_file, tail, colours_wanted(real_err))
    t0 = time.time()
    code = 1
    for warning in change_log_warnings() + pinky_flag_warnings():   # (1.2.0, 1.4.0) on screen in red, and in the log
        print(warning)
    try:
        code = _call(main)
    except KeyboardInterrupt:
        print("\n[LOG] stopped with Ctrl+C.")
        code = 130
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException:
        traceback.print_exc()
        code = 1
    finally:
        sys.stdout, sys.stderr = real_out, real_err
        secs = time.time() - t0
        end = datetime.datetime.now()
        try:
            log_file.write(f"\n=== finished {end.strftime('%Y-%m-%d %H:%M:%S')}  ({secs:.1f} s)  exit code {code}\n")
            log_file.close()
        except Exception:
            pass
        try:
            with open(LOG_DIR / HISTORY_FILE, "a", encoding="utf-8", newline="\n") as h:
                h.write(f"{start.strftime('%Y-%m-%d %H:%M:%S')} | {script:<20} | exit {code:<3} | {secs:7.1f} s | "
                        f"{_result_line(tail)} | {path.name}\n")
        except Exception:
            pass
        _prune(script)
        print(f"[LOG] {path}")
    return code


def _call(main: Callable[[], Optional[int]]) -> int:
    rc = main()
    return rc if isinstance(rc, int) else 0


def show_history(lines: int = 15) -> int:
    for warning in change_log_warnings() + pinky_flag_warnings():
        print(colour_line(warning) if colours_wanted(sys.stdout) else warning)
    f = LOG_DIR / HISTORY_FILE
    if not f.exists():
        print(f"No runs logged yet ({f} does not exist).")
        return 0
    for line in f.read_text(encoding="utf-8").splitlines()[-lines:]:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(show_history())

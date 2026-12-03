r"""engine/finish.py - part of the run engine (run_engine.py): the end of a step: asking before a program runs, committing, the app folder.

VERSION 1.1.1  (harness -> orchestrator, CR 48; 1.1.0 keys pressed earlier no longer answer the Enter question, CR 46; 1.0.0 2026-11-28: split out of
               run_engine.py 1.6.0 word for word)

CHANGELOG
---------
1.1.1  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.1.0  2026-12-03  CR 46 (the user's request): right before "Press Enter to run it now", any keys still waiting in
                   the keyboard buffer (e.g. an extra Enter pressed while the run was busy) are thrown away, so only
                   an Enter pressed AFTER the question can start the program (seen 2026-12-03 17:37: the question was
                   answered at once by a waiting Enter). Only on a real keyboard (the checks' stand-in answers are
                   not touched); any problem while clearing is ignored. Nothing else changed.
1.0.0  2026-11-28  split out of run_engine.py 1.6.0 word for word; no behaviour change.
"""

import re
import sys
import json
import time
import shutil
import hashlib
import datetime
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import conductor_config as cfg
import windows_verify as WV
from engine.basics import _say, _now_stamp, sha256_text

def _clear_waiting_keys() -> None:
    """(1.1.0) Throw away keys typed before a question (Windows console; Linux/macOS terminal). Never fails."""
    try:
        if not sys.stdin.isatty():
            return
        if sys.platform == "win32":
            import msvcrt
            while msvcrt.kbhit():
                msvcrt.getwch()
        else:
            import termios
            termios.tcflush(sys.stdin, termios.TCIFLUSH)
    except Exception:
        pass


class FinishSteps:
    """The run engine's finishing steps (part of RunEngine)."""

    def confirm_run(self, step: Dict[str, Any], expected_times: Optional[List[str]], ui: str) -> bool:
        """Asked right before the entry point's check run (run_mode 'ask'). True = run it now."""
        secs = WV.parse_seconds(expected_times[-1]) if expected_times else None
        what = "a window will open" if ui else "the program runs in this console"
        _say("")
        _say(f"The program is built and ready for its check run ({what}"
             + (f", about {secs:.0f} s" if secs is not None else "") + "; do not click it).")
        if self.ask is input:                 # (1.1.0) a real keyboard: keys pressed earlier do not count
            _clear_waiting_keys()
        try:
            answer = self.ask("Press Enter to run it now, or type S and Enter to stop (nothing is counted): ")
        except (EOFError, KeyboardInterrupt):
            return False
        return str(answer).strip().upper() != "S"

    def publish_program(self, project: Dict[str, Any], paths: Dict[str, Path], step: Dict[str, Any],
                        wv: Dict[str, Any]) -> Optional[Path]:
        """Copy the checked program to projects\\<name>\\app\\ with run_program.bat. Returns the folder, or None."""
        src = Path(wv.get("program_dir") or "")
        if not src.is_dir():
            return None
        app = paths["root"] / cfg.APP_FOLDER_NAME
        if app.exists():
            keep = cfg.BACKUPS_DIR / f"{_now_stamp()}_{project['project_name']}_{cfg.APP_FOLDER_NAME}"
            shutil.copytree(app, keep)
            shutil.rmtree(app)
        shutil.copytree(src, app)
        dll = Path(WV.PROJECT_FILE).stem + ".dll"
        bat = "\r\n".join([
            "@echo off",
            f"rem run_program.bat - starts {project['project_name']} ({step['class_name']}), the program checked and",
            f"rem committed by the orchestrator on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}. Double-click it, or run it",
            "rem from a command prompt. The program's console lines are shown below while it runs.",
            'cd /d "%~dp0"',
            f"dotnet {dll}",
            "echo.",
            "echo Program ended (exit code %ERRORLEVEL%).",
            "pause",
            "",
        ])
        (app / "run_program.bat").write_bytes(bat.encode("ascii", errors="replace"))
        self.db.log_execution_event(project["project_id"], step["step_id"], "LAPTOP", "USER", "APP_PUBLISHED",
                                    description=f"Checked program copied to {app}.")
        return app

    # ------------------------------------------------------------------ commit (only after the Windows check passed)
    def _commit(self, project: Dict[str, Any], paths: Dict[str, Path], step: Dict[str, Any],
                code: str, attempt_id: int) -> None:
        pid, sid = project["project_id"], step["step_id"]
        text = code.replace("\r\n", "\n")
        if not text.endswith("\n"):
            text += "\n"
        staged = paths["staging"] / step["filename"]
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_text(text, encoding="utf-8", newline="\n")
        final = paths["src"] / step["filename"]
        final.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(staged, final)
        staged.unlink()
        size = final.stat().st_size
        if size <= 0:
            raise RuntimeError(f"The committed file {final} is empty.")

        existing = self.db.get_class_by_id_or_name(project_id=pid, class_name=step["class_name"])
        if existing:
            cid = existing["class_id"]
        else:
            cid = self.db.register_class(pid, step["class_name"], step.get("namespace") or "",
                                         step["filename"], unit_type=step["unit_type"],
                                         description=step.get("description") or "")
        self.db.update_class_hash_and_size(cid, sha256_text(text), size)
        self.db.update_class_status(cid, "COMMITTED")
        self.db.update_step_status(sid, "COMPLETED")
        self.db.log_execution_event(pid, sid, "LAPTOP", "LAPTOP", "COMMIT",
                                    payload_json={"file": step["filename"], "attempt_id": attempt_id,
                                                  "bytes": size},
                                    description=f"Committed {step['filename']} ({size} bytes).")

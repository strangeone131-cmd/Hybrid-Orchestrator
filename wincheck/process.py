r"""wincheck/process.py - part of the Windows check (windows_verify.py): running dotnet and the finished program (with a time limit; the program's lines timed as they arrive).

VERSION 1.0.0  (2026-11-28: split out of windows_verify.py 1.3.1 word for word; no behaviour change)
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

import conductor_config as cfg
from wincheck.basics import (VerifyInfra)

# ======================================================================================
# running commands (Windows and Linux)
# ======================================================================================

def dotnet_env() -> Dict[str, str]:
    env = os.environ.copy()
    env["DOTNET_NOLOGO"] = "1"
    env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    env["DOTNET_SKIP_FIRST_TIME_EXPERIENCE"] = "1"
    env["MSBUILDDISABLENODEREUSE"] = "1"
    env["DOTNET_CLI_UI_LANGUAGE"] = "en"
    return env


def _kill_tree(proc: subprocess.Popen) -> None:
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def run_command(args: List[str], cwd: Path, timeout: float) -> Tuple[int, str, bool]:
    """Run a command; returns (exit code, output, timed_out). Raises VerifyInfra(DOTNET_MISSING)."""
    kwargs: Dict[str, Any] = dict(cwd=str(cwd), env=dotnet_env(), stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  encoding="utf-8", errors="replace")
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(args, **kwargs)
    except FileNotFoundError:
        raise VerifyInfra("DOTNET_MISSING", f"The command '{args[0]}' was not found on this computer.")
    except OSError as e:
        raise VerifyInfra("DOTNET_MISSING", f"Could not start '{args[0]}': {e}")
    try:
        out, _ = proc.communicate(timeout=timeout)
        return proc.returncode, out or "", False
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        try:
            out, _ = proc.communicate(timeout=10)
        except Exception:
            out = ""
        return -1, out or "", True


def run_program_timed(args: List[str], cwd: Path, timeout: float,
                      extra_env: Optional[Dict[str, str]] = None) -> Tuple[int, List[Tuple[float, str]], bool]:
    """Run the finished program once. Returns (exit code, [(seconds since start, line)], timed_out).
    The lines are read as they arrive by a small reader thread (needed to know WHEN each line came; it belongs to
    this one run and ends with it - nothing else runs meanwhile). Raises VerifyInfra(DOTNET_MISSING)."""
    import threading
    env = dotnet_env()
    env.update(extra_env or {})
    kwargs: Dict[str, Any] = dict(cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  encoding="utf-8", errors="replace", bufsize=1)
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(args, **kwargs)
    except FileNotFoundError:
        raise VerifyInfra("DOTNET_MISSING", f"The command '{args[0]}' was not found on this computer.")
    except OSError as e:
        raise VerifyInfra("DOTNET_MISSING", f"Could not start '{args[0]}': {e}")
    started = time.monotonic()
    lines: List[Tuple[float, str]] = []

    def reader() -> None:
        try:
            for line in proc.stdout:
                lines.append((time.monotonic() - started, line.rstrip("\r\n")))
        except Exception:
            pass

    th = threading.Thread(target=reader, daemon=True)
    th.start()
    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_tree(proc)
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
    th.join(timeout=10)
    return (proc.returncode if proc.returncode is not None else -1), lines, timed_out

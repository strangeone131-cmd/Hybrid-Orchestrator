r"""engine/basics.py - part of the run engine (run_engine.py): constants and small helpers used by every part.

VERSION 1.0.0  (2026-11-28: split out of run_engine.py 1.6.0 word for word; no behaviour change)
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

from database_manager import DatabaseManager

UI_ROLES = ("window", "entry")        # roles that are "window parts" in a winforms program

# Error kinds whose feedback is compiler output: there the same message repeated at every call site is noise,
# so identical lines are sent only once. Test-failure feedback keeps every line.
DEDUPE_KINDS = {"BUILD_FAILED", "TEST_BUILD_FAILED", "WINDOWS_BUILD_FAILED", "WINDOWS_TEST_BUILD_FAILED"}

# Results of running one step
STEP_DONE = "DONE"            # step COMPLETED

STEP_HALTED = "HALTED"        # all 9 tries used: the user's turn

STEP_STOPPED = "STOPPED"      # machinery problem or the user stopped: step back to PENDING, nothing counted

STEP_NONE = "NONE"            # no step ready

STEP_REOPENED = "REOPENED"    # (1.6.0) the entry point's run found a fault in ANOTHER class: that class is waiting again

def _say(text: str = "") -> None:
    print(text, flush=True)

def _now_stamp() -> str:
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def _stage(value: Any) -> str:
    v = str(value or "").strip().upper()
    return v if v in DatabaseManager.VALID_ATTEMPT_STAGES else ""

def program_kind(step: Dict[str, Any], project: Dict[str, Any]) -> str:
    """console / winforms / ...: the work order's app_kind, else the project's, else console."""
    wo = step.get("work_order") or {}
    kind = str(wo.get("app_kind") or (project.get("config_override") or {}).get("app_kind") or "").strip().lower()
    return kind or "console"

def ui_for(step: Dict[str, Any], kind: str) -> str:
    """'winforms' for a window part of a winforms program (its window class or its entry point), else ''."""
    if kind != "winforms":
        return ""
    role = str((step.get("work_order") or {}).get("role") or "").lower()
    return "winforms" if (role in UI_ROLES or step.get("unit_type") == "ENTRY_POINT") else ""

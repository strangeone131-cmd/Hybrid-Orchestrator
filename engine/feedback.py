r"""engine/feedback.py - part of the run engine (run_engine.py): tidying error text for the next try, and the conductor's own code rules.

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

import conductor_config as cfg
from engine.basics import DEDUPE_KINDS

_MAIN_METHOD = re.compile(r"\bstatic\s+(?:async\s+)?(?:void|int|Task(?:\s*<\s*int\s*>)?)\s+Main\s*\(")

_TOP_LEVEL_HINT = re.compile(r"^\s*(?:Console\.|await\s)", re.MULTILINE)

def tidy_feedback(text: str, max_lines: int = cfg.ERROR_FEEDBACK_MAX_LINES,
                  max_bytes: int = cfg.ERROR_FEEDBACK_MAX_BYTES, dedupe: bool = True) -> str:
    """Error text for the next try: xUnit arrow lines dropped, identical lines only once (when dedupe is on,
    i.e. for compiler output), blank lines dropped, then trimmed."""
    seen = set()
    kept: List[str] = []
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped[:1] in ("\u2191", "\u2193") or re.match(r"^\(pos \d+\)$", stripped):   # xUnit "(pos 7)" markers
            continue
        if dedupe and stripped in seen:
            continue
        seen.add(stripped)
        kept.append(line.rstrip())
    dropped = 0
    if len(kept) > max_lines:
        dropped = len(kept) - max_lines
        kept = kept[:max_lines]
    out = "\n".join(kept)
    raw = out.encode("utf-8")
    if len(raw) > max_bytes:
        out = raw[:max_bytes].decode("utf-8", errors="ignore") + "\n..."
    if dropped:
        out += f"\n(... {dropped} more lines not shown)"
    return out

def check_code_rules(code: str, unit_type: str, class_name: str) -> str:
    """The conductor's own checks on code that Pinky says is good. Returns "" or the reason it fails."""
    kinds = r"(?:class|interface|enum|struct|record(?:\s+(?:class|struct))?)"
    if not re.search(rf"\b{kinds}\s+{re.escape(class_name)}\b", code):
        return (f"The file does not declare the type '{class_name}'. Declare it with exactly that name.")
    has_main = bool(_MAIN_METHOD.search(code))
    if unit_type == "ENTRY_POINT":
        if not has_main:
            return f"The entry point '{class_name}' must contain a static Main method."
    elif has_main:
        return (f"'{class_name}' is part of a library and must NOT contain a Main method. "
                "Remove Main; only the program's entry point class has one.")
    return ""

def kind_of(attempt: Dict[str, Any]) -> str:
    """The error kind stored at the start of an attempt's failure_summary ('KIND: message ...')."""
    return (attempt.get("failure_summary") or "").split(":", 1)[0].strip()

def _feedback_of(attempt: Dict[str, Any]) -> str:
    """The feedback part of a stored failure_summary ('KIND: message' + blank line + feedback)."""
    text = attempt.get("failure_summary") or ""
    parts = text.split("\n\n", 1)
    return parts[1] if len(parts) == 2 else text

def feedback_for_next(attempt: Dict[str, Any]) -> str:
    """The tidied error of a stored failed attempt, as the next try receives it."""
    return tidy_feedback(_feedback_of(attempt), dedupe=kind_of(attempt) in DEDUPE_KINDS)

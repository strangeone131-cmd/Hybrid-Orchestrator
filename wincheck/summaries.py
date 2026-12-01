r"""wincheck/summaries.py - part of the Windows check (windows_verify.py): summaries of build and test output (same rules as Pinky).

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
from wincheck.basics import (FEEDBACK_MAX_LINES, FEEDBACK_MAX_LINES_PER_TEST, _ERROR_LINE)

# ======================================================================================
# summaries (same rules as Pinky, so the feedback looks the same from both machines)
# ======================================================================================

def summarize_build_output(output: str, folder: Path, max_lines: int = FEEDBACK_MAX_LINES) -> str:
    prefixes = [str(folder) + os.sep, str(folder).replace("\\", "/") + "/"]
    cleaned = []
    for line in output.splitlines():
        for pre in prefixes:
            line = line.replace(pre, "")
        line = re.sub(r"\s*\[[^\]]*\.csproj\]\s*$", "", line).rstrip()
        cleaned.append(line)
    errors, seen = [], set()
    for line in cleaned:
        if _ERROR_LINE.search(line) and line not in seen:
            seen.add(line)
            errors.append(line)
    chosen = errors if errors else [ln for ln in cleaned if ln.strip()][-max_lines:]
    return "\n".join(chosen[:max_lines])


def parse_trx(path: Path) -> Optional[List[Dict[str, str]]]:
    try:
        tree = ET.parse(str(path))
    except Exception:
        return None
    results = []
    for el in tree.iter():
        if el.tag.split("}")[-1] != "UnitTestResult":
            continue
        message = ""
        for sub in el.iter():
            if sub.tag.split("}")[-1] == "Message" and sub.text and sub.text.strip():
                message = sub.text.strip()
                break
        results.append({"name": el.get("testName", ""), "outcome": el.get("outcome", ""), "message": message})
    return results


def _test_number(name: str) -> str:
    return name if "(" in name else name.rsplit(".", 1)[-1]


def summarize_test_failures(results: List[Dict[str, str]], max_lines: int = 24) -> str:
    failed = sorted([r for r in results if r["outcome"] not in ("Passed", "NotExecuted")],
                    key=lambda r: _test_number(r["name"]))
    lines = [f"{len(failed)} of {len(results)} tests failed (on Windows)."]
    shown = 0
    for r in failed:
        if len(lines) >= max_lines:
            break
        lines.append(f"FAILED {_test_number(r['name'])}")
        msg = [ln.strip()[:200] for ln in r["message"].splitlines()
               if ln.strip() and not ln.strip().startswith(("\u2191", "\u2193"))]
        for ln in msg[:FEEDBACK_MAX_LINES_PER_TEST]:
            if len(lines) >= max_lines:
                break
            lines.append("  " + ln)
        shown += 1
    if shown < len(failed):
        lines.append(f"... and {len(failed) - shown} more failed tests not shown.")
    return "\n".join(lines)


def _tail(text: str, n: int = 8) -> str:
    return "\n".join([ln for ln in (text or "").splitlines() if ln.strip()][-n:])

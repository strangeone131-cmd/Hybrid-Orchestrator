r"""wincheck/program_check.py - part of the Windows check (windows_verify.py): comparing the program's console lines and their times with the plan.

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
from wincheck.basics import (TIMING_TOLERANCE)


def parse_seconds(text: Any) -> Optional[float]:
    """A timeline time such as '0 s', '1.5 s', '500 ms', '10 seconds' -> seconds; None if it cannot be read."""
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|secs?|seconds?)?\s*$", str(text or ""), re.IGNORECASE)
    if not m:
        return None
    value = float(m.group(1))
    return value / 1000.0 if (m.group(2) or "").lower().startswith("m") else value


def timed_text(lines: List[Tuple[float, str]]) -> str:
    """The run's lines with their arrival time measured from the first line, for the record and the screen."""
    if not lines:
        return ""
    t0 = lines[0][0]
    return "\n".join(f"[+{t - t0:5.2f} s] {text}" for t, text in lines)


def check_program_output(lines: List[Tuple[float, str]], expected_lines: List[str],
                         expected_times: Optional[List[Any]] = None,
                         tolerance: float = TIMING_TOLERANCE) -> Optional[Tuple[str, str, str]]:
    """Compare the run with the plan. Returns None if it matches, else (kind, message, feedback).
    Blank lines are ignored; trailing spaces too. Times are compared from the FIRST line (start-up time of
    the program does not count)."""
    actual = [(t, x.rstrip()) for t, x in lines if x.strip()]
    want = [str(x).rstrip() for x in expected_lines if str(x).strip()]
    got = [x for _, x in actual]
    if got != want:
        first = next((i for i in range(max(len(got), len(want)))
                      if i >= len(got) or i >= len(want) or got[i] != want[i]), 0)
        rows = []
        for i in range(max(len(got), len(want))):
            e = want[i] if i < len(want) else "(nothing)"
            a = got[i] if i < len(got) else "(nothing)"
            rows.append(f"  {i + 1:>2}. expected {e!r:<28} got {a!r}" + ("   <-- differs" if e != a else ""))
        feedback = [f"The program's console output does not match the expected lines (exactly, in this order). "
                    f"First difference at line {first + 1}. Expected {len(want)} lines, got {len(got)}."] + rows[:17]
        if len(rows) > 17:
            feedback.append(f"  ... {len(rows) - 17} more lines not shown.")
        return ("PROGRAM_OUTPUT_MISMATCH", f"Console output differs from the expected lines at line {first + 1}.",
                "\n".join(feedback))
    if not expected_times or len(expected_times) != len(want) or not actual:
        return None
    secs = [parse_seconds(x) for x in expected_times]
    if secs[0] is None:
        return None                                   # no time for the first line: nothing to measure from
    t0, e0 = actual[0][0], secs[0]
    bad = []
    for (t, text), e in zip(actual, secs):
        if e is None:
            continue                                  # 1.3.0: a line without a fixed time ("-"): order only
        dev = (t - t0) - (e - e0)
        if abs(dev) > tolerance:
            bad.append(f"  {text!r} expected at {e - e0:.1f} s, came at {t - t0:.2f} s ({dev:+.2f} s)")
    if not bad:
        return None
    feedback = [f"The console lines are right but {len(bad)} came at the wrong time (allowed: +/- {tolerance} s, "
                "measured from the first line). Check when the timer starts and its interval:"] + bad[:15]
    return ("PROGRAM_TIMING", f"{len(bad)} line(s) more than {tolerance} s away from their time.", "\n".join(feedback))

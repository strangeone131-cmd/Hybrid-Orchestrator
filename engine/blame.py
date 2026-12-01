r"""engine/blame.py - part of the run engine (run_engine.py): blame the right class (milestone 9): who holds a fault found in the entry point's run.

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

from engine.basics import _say, STEP_HALTED, STEP_REOPENED
from engine.feedback import tidy_feedback

# (1.6.0) faults found in the entry point's check run that may belong to another class ("blame the right class")
BLAME_KINDS = {"LAYOUT_FAULT", "PROGRAM_OUTPUT_MISMATCH", "PROGRAM_TIMING", "PROGRAM_TIMEOUT", "PROGRAM_FAILED"}

_FRAME = re.compile(r"^\s*at\s+([A-Za-z_][\w.`+<>]*)\.([A-Za-z_<][\w<>`|]*)\s*\(", re.MULTILINE)

def crash_class(run_output: str, class_names: List[str]) -> str:
    """The project class named in the first frame of an error report ('at Ns.Class.Method(...)'), or ''."""
    names = set(class_names)
    for m in _FRAME.finditer(run_output or ""):
        type_name = m.group(1).split(".")[-1].split("+")[0].split("`")[0]
        if type_name in names:
            return type_name
    return ""

def blame_class(kind: str, wv: Dict[str, Any], steps: List[Dict[str, Any]], entry_class: str) -> Tuple[str, str]:
    """Which class holds a fault found in the entry point's check run, and why (1.6.0).
    LAYOUT_FAULT -> the window that owns the control; wrong lines, timing or a program that never ends -> the class
    that owns the events (the window if there is one); a crash -> the class named in the error report.
    Anything else, or no better candidate -> the entry point itself."""
    by_class = {(s.get("class_name") or s.get("step_name")): s for s in steps}
    if kind == "LAYOUT_FAULT":
        for owner in wv.get("layout_owners") or []:
            if owner in by_class:
                return owner, f"the layout fault is on the window {owner}"
    if kind in ("PROGRAM_OUTPUT_MISMATCH", "PROGRAM_TIMING", "PROGRAM_TIMEOUT"):
        for name, s in by_class.items():
            if (s.get("work_order") or {}).get("event_owner") and name != entry_class:
                return name, f"{name} writes the program's events (it owns the timeline)"
    if kind == "PROGRAM_FAILED":
        name = crash_class(wv.get("run_output") or "", list(by_class))
        if name:
            return name, f"the error report names {name}"
    return entry_class, ""

class BlameSteps:
    """The run engine's blame step (part of RunEngine)."""

    def _fault_elsewhere(self, project: Dict[str, Any], paths: Dict[str, Path], step: Dict[str, Any],
                         attempt_id: int, common: Dict[str, Any], tstep: Dict[str, Any], why: str, kind: str,
                         summary: str, feedback: str, label: str, secs: float) -> str:
        """(1.6.0) The entry point's run found a fault that belongs to another, already committed class (tstep).
        The entry point's try is recorded and NOT counted. The class at fault gets ONE failed try (stage LATE_CHECK)
        holding its committed code and the exact fault, so its next try receives both; normal 3+3+3 rule. The
        class at fault waits again; once it passes, the entry point is re-checked without asking Pinky."""
        pid, sid = project["project_id"], step["step_id"]
        tsid, tname = tstep["step_id"], tstep.get("class_name") or tstep["step_name"]
        self.db.finish_attempt(attempt_id, "NOT_COUNTED",
                               failure_summary=f"FAULT_IN_{tname}: {summary}\n\n{feedback}", **common)
        self.db.abort_current_step(sid)                      # waits again, its counters untouched
        tpath = paths["src"] / (tstep.get("filename") or f"{tname}.cs")
        tcode = tpath.read_text(encoding="utf-8", errors="replace") if tpath.exists() else ""
        tpos = self.db.get_attempt_position(tsid)
        late = self.db.start_attempt(
            tsid, tpos["round_no"], tpos["try_no"],
            f"(no request was sent: this fault was found later, in the check run of step {sid} "
            f"'{step['step_name']}', attempt {attempt_id})", "", "", "")
        self.db.finish_attempt(late, "FAILED", stage_reached="LATE_CHECK", code_returned=tcode,
                               windows_test_output=common.get("windows_test_output") or "",
                               failure_summary=f"{kind}: found when the program ran: {summary.split(':', 1)[-1].strip()}"
                                               f"\n\n{feedback}")
        short = tidy_feedback(feedback)
        round_over = self.db.increment_pinky_retry(tsid, short)
        halted = bool(round_over) and self.db.increment_cloud_retry(tsid, short)
        if not halted:
            self.db.update_step_status(tsid, "PENDING")
        self.db.log_execution_event(pid, tsid, "LAPTOP", "LAPTOP", "FAULT_FOUND_LATER",
                                    payload_json={"kind": kind, "found_in_step": sid, "entry_attempt": attempt_id,
                                                  "late_attempt": late},
                                    description=f"{kind} found in the run of step {sid}; {why}.")
        first = short.splitlines()[0] if short else ""
        _say(f"[{label}] the check run FAILED after {secs:.0f} s ({kind}): {first}")
        _say(f"[BLAME] The fault belongs to '{tname}' ({why}), not to '{step['class_name']}'.")
        _say(f"        '{step['class_name']}': this try is recorded and NOT counted; it will be re-checked unchanged.")
        if halted:
            used = self.db.count_code_attempts(tsid)
            _say(f"        '{tname}': this counts as one of its tries - that was its last one ({used} used). "
                 "HALTED, your turn.")
            _say(f"  See every try:   python run_engine.py --project {project['project_name']} --status")
            _say(f"  Fresh 9 tries:   python run_engine.py --project {project['project_name']} --retry-step {tsid}")
            return STEP_HALTED
        _say(f"        '{tname}': this counts as one of its tries (round {tpos['round_no']}, try {tpos['try_no']}); "
             "it is waiting again with this fault as its feedback.")
        return STEP_REOPENED

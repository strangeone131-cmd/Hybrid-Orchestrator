r"""engine/status.py - part of the run engine (run_engine.py): python run_engine.py --project X --status (steps and tries on screen).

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
from engine.basics import _say, _stage
from engine.feedback import _feedback_of

def show_status(db: DatabaseManager, project_id: int) -> None:
    project = db.get_project(project_id=project_id)
    _say("=" * 78)
    _say(f"  Project '{project['project_name']}' (id {project_id})   folder: {project['root_path']}")
    _say("=" * 78)
    for s in db.get_project_steps(project_id):
        pos = db.get_attempt_position(s["step_id"])
        if s["status"] == "COMPLETED":
            where = "(finished)"
        elif s["status"] == "HALTED_TRIAGE":
            where = "(halted: all tries used)"
        else:
            where = f"next: round {pos['round_no']} try {pos['try_no']}"
        _say(f"STEP {s['step_id']}  {s['step_name']:<20} {s['status']:<14} {s['unit_type']:<11} "
             f"{where:<24} advice given: {len(db.get_all_guidance(s['step_id']))}")
        for a in db.get_attempts(s["step_id"]):
            kind = (a.get("failure_summary") or "").split(":")[0] if a["status"] != "PASSED" else ""
            tests = f"tests {a['tests_passed']}/{a['tests_passed'] + a['tests_failed']}" \
                if (a["tests_passed"] or a["tests_failed"]) else ""
            ms = a["generation_ms"] + a["build_ms"] + a["test_ms"] + int(a.get("windows_ms") or 0)
            _say(f"    try #{a['attempt_id']:<4} r{a['round_no']} t{a['try_no']}  {a['status']:<11} "
                 f"{(a['stage_reached'] or '-'):<10} {kind:<18} {tests:<11} {ms / 1000:5.1f} s"
                 f"{'  +advice' if a['guidance_text'] else ''}")
    _say("=" * 78)
    _say("Counted tries are PASSED and FAILED; INFRA_ERROR tries are machinery problems and never count.")

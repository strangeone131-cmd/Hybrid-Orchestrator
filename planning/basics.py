r"""planning/basics.py - part of ingest.py: settings of the ingestion, the error type and small helpers.

VERSION 1.0.0  (2026-11-28: split out of ingest.py 1.3.4 word for word; no behaviour change)
"""

import re
import sys
import json
import shutil
import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import conductor_config as cfg
import work_order as WO


APP_KINDS = ("console", "winforms", "monogame")

ROLES = ("logic", "data", "window", "entry")

UNIT_TYPES = ("CLASS", "INTERFACE", "ENUM", "STRUCT", "RECORD", "ENTRY_POINT")

MAX_CLASSES = 15

MAX_TIMELINE = 60

MAX_OUTLINE_ROUNDS = 3

TEMP_OUTLINE = 0.0

TEMP_PROMPT = 0.1                 # filling in the work-order form

TEMP_REVIEW = 0.0

APPROVED_FILE = "outline_approved.json"

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_NAMESPACE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")

_CS_KEYWORDS = {"class", "public", "static", "void", "string", "int", "namespace", "object", "event", "base",
                "this", "new", "return", "params", "operator", "default", "internal", "private", "protected"}

def _say(text: str = "") -> None:
    print(text, flush=True)

class IngestError(Exception):
    def __init__(self, kind: str, problems: List[str]):
        super().__init__(kind + ": " + "; ".join(problems))
        self.kind = kind
        self.problems = problems

timeline_log_lines = WO.timeline_log_lines

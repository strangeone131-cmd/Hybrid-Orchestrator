r"""orders/outline.py - part of work_order.py: reading the approved outline (event owner, timeline console lines, one class).

VERSION 1.0.0  (2026-11-28: split out of work_order.py 1.4.4 word for word; no behaviour change)
"""

import re
import sys
import json
from typing import Any, Dict, List, Optional, Tuple


def event_owner(outline: Dict[str, Any]) -> str:
    """The one class that carries the timeline: the window class if there is one, else the entry point."""
    classes = [c for c in outline.get("classes", []) if isinstance(c, dict)]
    for c in classes:
        if str(c.get("role", "")).lower() == "window":
            return str(c.get("class_name"))
    for c in classes:
        if str(c.get("unit_type", "")).upper() == "ENTRY_POINT":
            return str(c.get("class_name"))
    return ""

def timeline_log_lines(outline: Dict[str, Any]) -> List[str]:
    return [str(t.get("console_log", "")).strip() for t in outline.get("timeline", [])
            if isinstance(t, dict) and str(t.get("console_log", "")).strip()]

def outline_class(outline: Dict[str, Any], name: str) -> Optional[Dict[str, Any]]:
    for c in outline.get("classes", []):
        if isinstance(c, dict) and str(c.get("class_name")) == name:
            return c
    return None

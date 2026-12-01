r"""planning/checks.py - part of ingest.py: the code checks of an outline and of a class's work order (the program-kind rules ingestion owns).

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

from planning.basics import APP_KINDS, ROLES, UNIT_TYPES, MAX_CLASSES, MAX_TIMELINE, _IDENT, _NAMESPACE, _CS_KEYWORDS  # noqa: F401


def check_outline(data: Any) -> List[str]:
    problems: List[str] = []
    if not isinstance(data, dict):
        return ["The reply must be one JSON object."]
    kind = str(data.get("app_kind", "")).strip().lower()
    if kind == "unknown":
        problems.append("UNKNOWN_TECHNOLOGY: the design document does not state console / winforms / monogame.")
    elif kind not in APP_KINDS:
        problems.append(f"app_kind '{data.get('app_kind')}' is not one of {list(APP_KINDS)}.")
    ns = str(data.get("namespace", "")).strip()
    if not _NAMESPACE.match(ns):
        problems.append(f"namespace '{ns}' is not a valid C# namespace.")

    tl = data.get("timeline")
    if not isinstance(tl, list) or not tl:
        problems.append("timeline must be a non-empty list of events.")
    else:
        if len(tl) > MAX_TIMELINE:
            problems.append(f"timeline has {len(tl)} events; keep it to {MAX_TIMELINE} or fewer.")
        for i, ev in enumerate(tl, start=1):
            if not isinstance(ev, dict) or not str(ev.get("what_happens", "")).strip():
                problems.append(f"timeline event {i} needs 'what_happens'.")
            elif not isinstance(ev.get("console_log", ""), str):
                problems.append(f"timeline event {i}: console_log must be text.")

    classes = data.get("classes")
    if not isinstance(classes, list) or not classes:
        return problems + ["classes must be a non-empty list."]
    if len(classes) > MAX_CLASSES:
        problems.append(f"{len(classes)} classes; keep it to {MAX_CLASSES} or fewer.")
    seen: Dict[str, int] = {}
    orders, entries = [], []
    for i, c in enumerate(classes, start=1):
        if not isinstance(c, dict):
            problems.append(f"class #{i} is not an object.")
            continue
        name = str(c.get("class_name", "")).strip()
        where = f"class #{i} '{name}'"
        if not _IDENT.match(name) or name.lower() in _CS_KEYWORDS:
            problems.append(f"{where}: class_name is not a valid C# name.")
        if name.lower() in {k.lower() for k in seen}:
            problems.append(f"{where}: class_name used twice.")
        try:
            order = int(c.get("order"))
        except (TypeError, ValueError):
            problems.append(f"{where}: order must be a whole number.")
            order = 0
        orders.append(order)
        seen[name] = order
        ut = str(c.get("unit_type", "")).strip().upper()
        if ut not in UNIT_TYPES:
            problems.append(f"{where}: unit_type '{c.get('unit_type')}' is not one of {list(UNIT_TYPES)}.")
        role = str(c.get("role", "")).strip().lower()
        if role not in ROLES:
            problems.append(f"{where}: role '{c.get('role')}' is not one of {list(ROLES)}.")
        if (ut == "ENTRY_POINT") != (role == "entry"):
            problems.append(f"{where}: unit_type ENTRY_POINT and role 'entry' must go together.")
        if ut == "ENTRY_POINT":
            entries.append((order, name))
            if not any(re.search(r"\bstatic\b.*\bMain\s*\(", str(m)) for m in (c.get("public_members") or [])):
                problems.append(f"{where}: the ENTRY_POINT must list its Main method in public_members "
                                "(e.g. 'public static void Main()'): the members are fixed by the outline.")
        if not str(c.get("purpose", "")).strip():
            problems.append(f"{where}: purpose is empty.")
        if not isinstance(c.get("depends_on", []), list):
            problems.append(f"{where}: depends_on must be a list of class names.")
        if not isinstance(c.get("testable"), bool):
            problems.append(f"{where}: testable must be true or false.")
        elif c["testable"] and role in ("window", "entry"):
            problems.append(f"{where}: a {role} class cannot be testable.")
        if role == "window" and kind == "console":
            problems.append(f"{where}: a console program has no window class.")
        members = [str(m) for m in (c.get("public_members") or [])]
        for m in members:
            problems += [f"{where}: {p}" for p in _signature_problems(m)]
        if role == "window" and kind == "winforms" and not any(_is_constructor(m, name) for m in members):
            problems.append(f"{where}: a winforms window class is the Form itself: list its public constructor "
                            f"'public {name}()' and start it with Application.Run(new {name}()).")
        if c.get("testable") is True and not any(_is_value_method(m) for m in members):
            problems.append(f"{where}: a testable class needs at least one public method that takes a value and "
                            "returns a value (e.g. 'public bool IsFinished(int linesShown)').")
    if len(set(orders)) != len(orders):
        problems.append("order numbers must all be different.")
    if len(entries) != 1:
        problems.append(f"there must be exactly one ENTRY_POINT (found {len(entries)}).")
    elif orders and entries[0][0] != max(orders):
        problems.append(f"the ENTRY_POINT '{entries[0][1]}' must come last in the order.")
    if kind in ("winforms", "monogame") and not any(
            isinstance(c, dict) and str(c.get("role", "")).lower() == "window" for c in classes):
        problems.append(f"a {kind} program needs one class with role 'window'.")
    if kind in ("winforms", "monogame") and not any(
            isinstance(c, dict) and c.get("testable") is True for c in classes):
        problems.append("no class is testable: put the decisions in a logic class with plain inputs and outputs.")
    lower_order = {k.lower(): v for k, v in seen.items()}
    for c in classes:
        if not isinstance(c, dict) or not isinstance(c.get("depends_on", []), list):
            continue
        for dep in c.get("depends_on", []):
            d = str(dep).strip()
            if d.lower() not in lower_order:
                problems.append(f"'{c.get('class_name')}' depends on '{d}', which is not in the plan.")
            elif lower_order[d.lower()] >= (lower_order.get(str(c.get("class_name", "")).lower(), 0) or 0):
                problems.append(f"'{c.get('class_name')}' depends on '{d}', which does not come earlier.")
    return problems

def _signature_problems(sig: str) -> List[str]:
    """A property must have accessors: 'public int MaxLines' alone is ambiguous (field or property)."""
    s = re.sub(r"^[-*\d.)\s]+", "", sig.strip()).rstrip(";").strip()
    if not s or "(" in s or "{" in s or s.startswith("//"):
        return []
    if re.match(r"^(public|internal|protected)\b", s) and not re.search(r"\b(const|readonly|event|enum)\b", s):
        return [f"'{s}' looks like a property without accessors; write it as '{s} {{ get; }}'."]
    return []

def _is_constructor(sig: str, class_name: str) -> bool:
    return bool(re.search(rf"\b{re.escape(class_name)}\s*\(", sig)) and not re.search(
        rf"\b[A-Za-z_<>\[\],?]+\s+{re.escape(class_name)}\s*\(", re.sub(r"^\s*(public|internal|protected|static)\s+", "", sig))

def _is_value_method(sig: str) -> bool:
    """'public bool IsFinished(int linesShown)': returns something (not void) and takes at least one parameter."""
    m = re.search(r"\(([^)]*)\)", sig)
    if not m or not m.group(1).strip():
        return False
    before = sig[:m.start()]
    return not re.search(r"\bvoid\b", before) and len(before.split()) >= 3 - (0 if before.strip().startswith(("public", "internal", "protected")) else 1)

def check_class_work_order(wo: Dict[str, Any], outline: Dict[str, Any]) -> List[str]:
    """work_order.py's form checks + the program-kind rules that ingestion owns."""
    problems = WO.check_work_order(wo, outline)
    if wo["unit_type"] == "ENTRY_POINT" and str(outline.get("app_kind", "")).lower() == "winforms":
        win = next((str(c.get("class_name")) for c in outline.get("classes", [])
                    if isinstance(c, dict) and str(c.get("role", "")).lower() == "window"), "")
        rules = [r for m in wo.get("members", []) for r in m.get("rules", [])]
        if win and not any(re.search(r"Application\.Run\b", r) and re.search(rf"\b{re.escape(win)}\b", r)
                           for r in rules):
            problems.append(f"the entry point must start the window with Application.Run(new {win}(...)): one rule of "
                            f"Main must name both Application.Run and {win}.")
    return problems

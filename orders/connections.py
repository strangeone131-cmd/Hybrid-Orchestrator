r"""orders/connections.py - part of work_order.py: connection points: the exact signatures of the classes a class uses, from committed code.

VERSION 1.0.0  (2026-11-28: split out of work_order.py 1.4.4 word for word; no behaviour change)
"""

import re
import sys
import json
from typing import Any, Dict, List, Optional, Tuple

from orders.basics import WorkOrderError  # noqa: F401
from packs import get_pack  # noqa: F401


def connection_points(wo: Dict[str, Any], committed: Dict[str, Dict[str, str]]) -> Tuple[str, List[str]]:
    """Build the EXISTING TYPES text from code that passed and was committed.

    committed: {class_name: {"code": ..., "filename": ..., "namespace": ..., "unit_type": ...}} (all committed
    classes of the project). Returns (text, problems). A problem means the plan and the finished code disagree
    (a used class is missing, or a member this work order calls does not exist): the conductor must STOP
    without counting a try."""
    pack = get_pack(wo.get("language"))
    problems: List[str] = []
    out: List[str] = []
    used = {u["class"]: u["members"] for u in wo.get("uses", [])}
    for cname, members_called in used.items():
        info = committed.get(cname)
        if not info:
            problems.append(f"{wo['class_name']} uses {cname}, but {cname} is not committed yet.")
            continue
        try:
            header, members = pack.extract_public_members(info["code"], cname)
        except WorkOrderError as e:
            problems.append(f"{cname}: {e.message}")
            continue
        have = {pack.member_name(m) for m in members} | {cname}
        for mem in members_called:
            mname = re.sub(r"\(.*$", "", mem).strip()
            if mname not in have:
                problems.append(f"{wo['class_name']} calls {cname}.{mname}, but the committed {cname} has no public "
                                f"member '{mname}' (it has: {', '.join(sorted(have - {cname})) or 'none'}).")
        ns = info.get("namespace") or wo.get("namespace") or ""
        out.append(f"{header}   (namespace {ns}, file {info.get('filename', '')})")
        if not any(pack.member_kind(m, cname) == "constructor" for m in members) and \
                not re.search(r"\b(static|interface|enum)\b", header):
            out.append(f"    public {cname}()   (no constructor written: the default one)")
        out += [f"    {m}" for m in members] or ["    (no public members)"]
    others = [c for c in committed if c not in used and c != wo["class_name"]]
    for cname in others:
        info = committed[cname]
        out.append(f"{str(info.get('unit_type', 'CLASS')).lower()} {info.get('namespace') or ''}.{cname}"
                   f"   (file {info.get('filename', '')}) - exists; this class does not use it")
    return "\n".join(out), problems

def plan_connection_points(wo: Dict[str, Any]) -> str:
    """The same block, but from the approved outline (used for the readable .md file at ingestion time,
    before any code exists). At run time connection_points() replaces it with the real code."""
    out = []
    for cname, sigs in wo.get("plan_signatures", {}).items():
        out.append(f"public class {cname}   (from the approved outline; replaced by the real code at run time)")
        out += [f"    {s}" for s in sigs] or ["    (no public members)"]
    return "\n".join(out)

def missing_members(wo: Dict[str, Any], code: str) -> List[str]:
    """The work order's public members that the finished code does not declare (by member name).
    Used by the run engine as a rule check on code Pinky reports good (a missing member = FAILED, counted)."""
    pack = get_pack(wo.get("language"))
    try:
        _, members = pack.extract_public_members(code, wo["class_name"])
    except WorkOrderError:
        return []                      # the type itself is missing: the engine's own check reports that
    have = {pack.member_name(m) for m in members}
    missing = []
    for m in wo.get("members", []):
        sig = m["signature"]
        kind = pack.member_kind(sig, wo["class_name"])
        nm = pack.member_name(sig)
        if kind == "constructor":
            if not any(pack.member_kind(x, wo["class_name"]) == "constructor" and
                       len(pack.parameter_names(x)) == len(pack.parameter_names(sig)) for x in members):
                missing.append(sig)
        elif nm not in have:
            missing.append(sig)
    return missing

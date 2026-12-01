r"""planning/files.py - part of ingest.py: the files and screens of an ingestion: outline.md, the outline shown for approval, folder backups.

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


def outline_markdown(outline: Dict[str, Any], doc_name: str, round_no: int, model: str = "") -> str:
    lines = [f"# Outline: {outline.get('project_name', '')}", "",
             f"- Design document: {doc_name}", f"- Outline round: {round_no}",
             f"- Technology (app_kind): **{outline.get('app_kind')}**", f"- Namespace: `{outline.get('namespace')}`",
             f"- Written: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} by {model or 'Gemini'}", "",
             "## Summary", "", str(outline.get("summary", "")).strip(), "",
             "## Behaviour timeline (what the running program does)", "",
             "| # | Time | What happens | Console line |", "|---|---|---|---|"]
    for i, ev in enumerate(outline.get("timeline", []), start=1):
        lines.append(f"| {i} | {ev.get('time', '')} | {str(ev.get('what_happens', '')).strip()} | "
                     f"{str(ev.get('console_log', '')).strip()} |")
    lines += ["", "## Classes (build order)", ""]
    for c in sorted(outline["classes"], key=lambda c: int(c["order"])):
        deps = ", ".join(c.get("depends_on") or []) or "none"
        lines += [f"### {c['order']}. {c['class_name']}  ({c['unit_type']}, role {c['role']}, "
                  f"{'testable' if c['testable'] else 'not unit-tested'})", "",
                  str(c.get("purpose", "")).strip(), "", f"- Depends on: {deps}"]
        for m in c.get("public_members") or []:
            lines.append(f"- `{m}`")
        lines.append("")
    return "\n".join(lines)

def outline_screen(outline: Dict[str, Any]) -> str:
    """The short version shown on screen for approval: timeline first (the logic), then the classes."""
    out = [f"Technology: {outline.get('app_kind')}    Namespace: {outline.get('namespace')}",
           f"Summary: {str(outline.get('summary', '')).strip()}", "", "BEHAVIOUR TIMELINE"]
    for i, ev in enumerate(outline.get("timeline", []), start=1):
        log = str(ev.get("console_log", "")).strip()
        out.append(f"  {i:>2}. {str(ev.get('time', '')):>6}  {str(ev.get('what_happens', '')).strip()}"
                   + (f'   [console: {log}]' if log else ""))
    out += ["", "CLASSES (build order)"]
    for c in sorted(outline["classes"], key=lambda c: int(c["order"])):
        out.append(f"  {c['order']}. {c['class_name']} ({c['role']}{', tested' if c['testable'] else ''}): "
                   f"{str(c.get('purpose', '')).strip()}")
        for m in c.get("public_members") or []:
            out.append(f"       {m}")
    return "\n".join(out)

def _backup_folder(path: Path, project: str, what: str) -> Optional[Path]:
    if path.exists() and any(path.iterdir()):
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        dest = cfg.BACKUPS_DIR / f"{stamp}_{project}_{what}"
        n = 2
        while dest.exists():                      # two backups in the same second must not collide
            dest = cfg.BACKUPS_DIR / f"{stamp}_{project}_{what}_{n}"
            n += 1
        shutil.copytree(path, dest)
        shutil.rmtree(path)
        return dest
    return None

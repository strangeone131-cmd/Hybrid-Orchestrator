r"""orders/prompt.py - part of work_order.py: Pinky's prompt: the fixed layout built from a work order.

VERSION 1.0.1  (harness -> orchestrator, CR 48; 1.0.0 2026-11-28: split out of work_order.py 1.4.4 word for word; no behaviour change)

CHANGELOG
---------
1.0.1  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.0  2026-11-28  split out (see the VERSION line).
"""

import re
import sys
import json
from typing import Any, Dict, List, Optional, Tuple

from orders.basics import FORM_VERSION, WorkOrderError, steps_text, _field_type_and_name  # noqa: F401
from packs import get_pack  # noqa: F401


def render_prompt(wo: Dict[str, Any]) -> str:
    """The exact specification text Pinky's model receives. The connection points (exact signatures of the
    classes used) are NOT in here: they travel in the request field dependency_signatures, which Pinky shows
    under 'EXISTING TYPES YOU MAY USE'."""
    pack = get_pack(wo.get("language"))
    if int(wo.get("form_version", 1)) != FORM_VERSION:
        raise WorkOrderError("OLD_FORM", f"the work order of {wo.get('class_name')} has form version "
                                         f"{wo.get('form_version', 1)}; this orchestrator reads version {FORM_VERSION}. "
                                         "Ingest the project again (python ingest.py ... --replace --reuse-outline).")
    word = pack.unit_word(wo["unit_type"])
    lines = [f"Write the {word} {wo['class_name']} in namespace {wo['namespace']}, file {wo['filename']}."]
    if wo.get("base_type"):
        lines.append(f"It inherits {wo['base_type']}.")
    lines += ["", "PUBLIC MEMBERS (exactly these, no others)"]
    lines += [m["signature"] for m in wo["members"]] or ["(none)"]
    lines += ["", "RULES PER MEMBER"]
    for m in wo["members"]:
        lines.append(m["signature"])
        lines += [f"  - {r}" for r in m["rules"]]
        lines += [f"  - Edge case: {e['input']} -> {e['result']}" for e in m["edge_cases"]]
    # (1.4.3) a field that is a listed control is shown ONCE, under CONTROLS AND POSITIONS, with its declaration
    control_names = {c["name"] for c in wo.get("controls") or []}
    declared = {_field_type_and_name(s["declaration"])[1]: s["declaration"] for s in wo["private_state"]}
    state = [s for s in wo["private_state"] if _field_type_and_name(s["declaration"])[1] not in control_names]
    if state:
        lines += ["", "PRIVATE STATE (fields only this class uses)"]
        lines += [f"- {s['declaration']}: {s['meaning']}" for s in state]
    if wo.get("controls"):
        lines += ["", "CONTROLS AND POSITIONS (private fields of the window, each placed exactly here)"]
        for c in wo["controls"]:
            text = f", starting text {c['text']}" if c["text"] else ""
            if c["name"].endswith("[n]"):
                lines.append(f"- {c['name']}: a {c['type']} created while running, for each n, at {c['position']}, "
                             f"size {c['size']}{text}")
            else:
                lines.append(f"- {declared.get(c['name'], c['type'] + ' ' + c['name'])}: at {c['position']}, "
                             f"size {c['size']}{text}")
    if wo["handlers"]:
        lines += ["", "HANDLERS (what the class does when something happens)"]
        for i, h in enumerate(wo["handlers"], start=1):
            lines.append(f"{i}. {h['trigger'][:1].upper() + h['trigger'][1:]} (timeline steps {steps_text(h['timeline_steps'])}):")
            lines += [f"   - {a}" for a in h["actions"]]
    if wo.get("expected_timeline"):
        lines += ["", "EXPECTED RESULT (time from the start, console line written then; the finished program is "
                  "checked against this - produce it with the rules above, do not hard-code this list)"]
        for t in wo["expected_timeline"]:
            log = t["console_log"]
            lines.append(f"{t['step']:>3}. {t['time']:>5}  " + (log if log else f"({t['what_happens']})"))
    lines += ["", "USES"]
    if wo["uses"]:
        lines += [f"- {u['class']}: {', '.join(u['members'])} (exact signatures under EXISTING TYPES YOU MAY USE)"
                  if u["members"] else f"- {u['class']}: not called directly by this class"
                  for u in wo["uses"]]
    else:
        lines.append("- none")
    lines += ["", "DO NOT"]
    lines += [f"- {x}" for x in wo["standard_prohibitions"] + wo["extra_prohibitions"]]
    return "\n".join(lines)

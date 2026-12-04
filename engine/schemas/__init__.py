r"""engine/schemas - the FIXED JSON ANSWER FORMS of the tree redesign (structure only; never data).

VERSION 1.0.1  (2026-12-04, CR 58; 1.0.0 CR 55; roadmap.md sections 39.3, 39.4, 39.6 and 39.8)

What it is
  Each .json file in this folder is one FORM: the exact shape an answer must have. The same form does two jobs:
    1. it is sent to Ollama as STRUCTURED OUTPUT (the "format" field of /api/chat), so the model can only answer in
       that shape (local_planner_client 1.1.0: generate(..., form=load("split_answer")));
    2. the conductor checks every answer against it with validate() before using it, because a model can still slip.
  The forms are STRUCTURE and live in code\ (rules.md CR 55). The answers themselves are DATA and live in the data
  folder only.

  node.json            one node of the tree, branch or leaf (39.3) - the stored shape
  split_answer.json    the SPLIT station's answer: all children of one branch (39.4)
  specify_answer.json  the SPECIFY station's answer: one child filled in (39.4)
  check_answer.json    the CHECKER's answer for one piece (39.6); (CR 58) version 2: five required check sections
                       (acceptance, constraints, parent_rules, texts, added) BEFORE the verdict, reason code, problem, hint

  load(name)            -> the form as a dict
  validate(answer, form) -> a list of plain problems ([] = the answer fits the form)
  The checker understands the small part of JSON Schema the forms use: type, properties, required,
  additionalProperties false, enum, items, minItems, maxItems, minLength, maxLength. Standard library only.

CHANGELOG
---------
1.0.1  2026-12-04  CR 58: text only - the description of check_answer.json (now version 2). No change in what the code does.
1.0.0  2026-12-04  new (CR 55): phase 2 groundwork of the tree redesign. Not used by the running orchestrator yet.
"""

import json
from pathlib import Path
from typing import Any, Dict, List

FORMS_DIR = Path(__file__).resolve().parent
FORM_NAMES = ("node", "split_answer", "specify_answer", "check_answer")

_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def load(name: str) -> Dict[str, Any]:
    """One form by its name (without .json). Raises ValueError for an unknown name."""
    if name not in FORM_NAMES:
        raise ValueError(f"No answer form called '{name}'. The forms are: {', '.join(FORM_NAMES)}.")
    with open(FORMS_DIR / f"{name}.json", encoding="utf-8") as f:
        return json.load(f)


def for_ollama(form: Dict[str, Any]) -> Dict[str, Any]:
    """The form as sent to Ollama: the same, without the human 'title' and 'description' at the top."""
    return {k: v for k, v in form.items() if k not in ("title", "description")}


def validate(answer: Any, form: Dict[str, Any], where: str = "answer") -> List[str]:
    """Every way the answer does not fit the form, as plain lines. [] = it fits."""
    problems: List[str] = []
    wanted = form.get("type")
    if wanted is not None:
        kinds = wanted if isinstance(wanted, list) else [wanted]
        if not any(_TYPES.get(k, lambda v: False)(answer) for k in kinds):
            return [f"{where}: must be {' or '.join(kinds)}, not {type(answer).__name__}"]
    if "enum" in form and answer not in form["enum"]:
        problems.append(f"{where}: {answer!r} is not one of {', '.join(map(str, form['enum']))}")
    if isinstance(answer, str):
        if len(answer) < int(form.get("minLength", 0)):
            problems.append(f"{where}: is empty or too short")
        if "maxLength" in form and len(answer) > int(form["maxLength"]):
            problems.append(f"{where}: is {len(answer)} characters, more than {form['maxLength']}")
    if isinstance(answer, list):
        if len(answer) < int(form.get("minItems", 0)):
            problems.append(f"{where}: has {len(answer)} entries, fewer than {form['minItems']}")
        if "maxItems" in form and len(answer) > int(form["maxItems"]):
            problems.append(f"{where}: has {len(answer)} entries, more than {form['maxItems']}")
        if isinstance(form.get("items"), dict):
            for i, item in enumerate(answer):
                problems += validate(item, form["items"], f"{where}[{i}]")
    if isinstance(answer, dict):
        props = form.get("properties") or {}
        for key in form.get("required") or []:
            if key not in answer:
                problems.append(f"{where}: the field '{key}' is missing")
        if form.get("additionalProperties") is False:
            for key in answer:
                if key not in props:
                    problems.append(f"{where}: the field '{key}' is not in the form")
        for key, sub in props.items():
            if key in answer:
                problems += validate(answer[key], sub, f"{where}.{key}")
    return problems

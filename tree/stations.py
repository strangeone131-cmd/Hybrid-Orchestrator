r"""tree/stations.py - the model STATIONS of the tree: Split, Specify and Check (one small job per call).

VERSION 1.2.0  (2026-12-04, CR 56; 1.1.0 CR 55; roadmap.md sections 39.4, 39.6 and 39.8)

Each station builds a SMALL prompt that holds only what its job needs - its own node, the parent's contract and the
short registry summary, never the whole project - asks for one fixed JSON form (structured output), and returns the
answer. It does not store anything and does not decide what happens next: tree/planner.py does.

  split(client, parent, design_text, registry, feedback)       -> split_answer   (all children of one branch)
  specify(client, node, parent, siblings, registry, feedback, design_text)  -> specify_answer (one child)
  check(client, node, parent, design_text)                     -> check_answer   (PASS / FAIL by a DIFFERENT model)
  (1.1.0) design_text is given only to parts DIRECTLY under the top node (their parent is the whole program, so the
  design document is their real contract). Deeper parts keep only their parent's contract (small prompts).

Before a call the prompt-size alarm looks at it; at STOP nothing is sent (StationRefused, PROMPT_TOO_LARGE).
A model error (Pinky away, cut-off answer, not JSON) comes back as local_planner_client.PlannerError.

CHANGELOG
---------
1.2.0  2026-12-04  CR 56 (backlog B3; found by the independent review): the CHECKER's instructions say what the design
                   document is for. It is given only to the parts directly under the top node, whose parent is just a
                   label, so there the design document IS the parent's content. The checker is now told so: every
                   number, text, time and rule in the part must match it (the same value in other units matches), and
                   the part may add no feature or behaviour it does not ask for; names of classes and methods are fine
                   (the user chose this wording after the second review). Deeper parts are unchanged (they are checked against their parent only; the user's rule,
                   2026-12-04: values flow down from parent to child). Nothing else changed.
1.1.0  2026-12-04  CR 55: Specify and Check of a part directly under the top node get the design document (the
                   earlier review's note, before phase 5).
1.0.0  2026-12-04  new (first draft, staged but never applied): phase 4 of the tree redesign.
"""

import json
from typing import Any, Dict, List

from engine import schemas, prompt_size


class StationRefused(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message


SPLIT_SYSTEM = (
    "You are the SPLIT station of a software assembly line. You break ONE part of a program into its direct "
    "children. Rules: the children together cover ALL of the part and NOTHING outside it (the 100% rule). Each "
    "child has one job. Each class is owned by exactly one child; never invent a class that the registry already "
    "lists. Every 'needs' entry must be something a sibling 'provides', written exactly the same way. Write "
    "provided methods as Class.Method(parameter types). Answer only in the JSON form you are given.")

SPECIFY_SYSTEM = (
    "You are the SPECIFY station of a software assembly line. You fill in ONE part completely. Keep everything "
    "the part was given: all of its 'provides', exactly its owned classes, and the parent's contract. Use only "
    "what siblings provide. Acceptance items are short checks a tester can answer yes or no. Kind is 'leaf' when "
    "the part is one class with a few small methods, else 'branch'. Answer only in the JSON form you are given.")

CHECK_SYSTEM = (
    "You are the CHECKER of a software assembly line. You did not make this part. Check it against its "
    "parent's contract and its own acceptance items. For each item say ok true or false. Verdict PASS only if "
    "every item is ok and the part keeps the parent's contract. When the design document is given, it is the "
    "parent's content: every number, text, time and rule in the part must match it (the same value in other units, "
    "such as 1000 ms for 1 s, matches), and the part must not add any feature or behaviour it does not ask for; "
    "names of classes and methods are fine. On FAIL give the reason code, the problem in one sentence and, if you "
    "can, a short hint. Answer only in the JSON form you are given.")


def _contract(node: Dict[str, Any]) -> str:
    c = node["contract"]
    return (f"provides: {'; '.join(c['provides']) or '(nothing)'}\n"
            f"needs: {'; '.join(c['needs']) or '(nothing)'}")


def _ask(client, system: str, prompt: str, purpose: str, form_name: str) -> Any:
    alarm = prompt_size.check_prompt(system, prompt, purpose)
    if alarm.level == prompt_size.LEVEL_STOP:
        raise StationRefused("PROMPT_TOO_LARGE", alarm.message)
    return client.generate_json(system, prompt, purpose=purpose, form=schemas.load(form_name))


def split(client, parent: Dict[str, Any], design_text: str, registry: str, feedback: List[str] = ()) -> Any:
    parts = [f"PART TO SPLIT: {parent['id']} - {parent['purpose']}", f"ITS CONTRACT:\n{_contract(parent)}"]
    if parent["constraints"]:
        parts.append("ITS CONSTRAINTS: " + "; ".join(parent["constraints"]))
    if design_text:
        parts.append("THE DESIGN DOCUMENT:\n" + design_text.strip())
    parts.append("REGISTRY (classes that already exist): " + registry)
    if feedback:
        parts.append("YOUR LAST SPLIT WAS REFUSED. Fix exactly these problems:\n- " + "\n- ".join(feedback))
    parts.append(f"Now split {parent['id']} into its children.")
    return _ask(client, SPLIT_SYSTEM, "\n\n".join(parts), f"split {parent['id']}", "split_answer")


def _design(parent: Dict[str, Any], design_text: str) -> List[str]:
    """(1.1.0) The design document, only for a part whose parent is the top node (level 0)."""
    if design_text and int(parent.get("level", 0)) == 0:
        return ["THE DESIGN DOCUMENT (the whole program; the top node above was made from it):\n" + design_text.strip()]
    return []


def specify(client, node: Dict[str, Any], parent: Dict[str, Any], siblings: List[Dict[str, Any]], registry: str,
            feedback: List[str] = (), design_text: str = "") -> Any:
    sib = "\n".join(f"- {s['id']} {s['purpose']}: provides {'; '.join(s['contract']['provides']) or '(nothing)'}"
                    for s in siblings if s["id"] != node["id"]) or "(none)"
    parts = [f"PART TO SPECIFY: {node['id']} - {node['purpose']}",
             f"WHAT THE SPLIT GAVE IT:\n{_contract(node)}\nowned classes: {'; '.join(node['owned_classes']) or '(none)'}",
             f"THE PARENT {parent['id']} - {parent['purpose']}\n{_contract(parent)}",
             f"ITS SIBLINGS:\n{sib}", "REGISTRY: " + registry] + _design(parent, design_text)
    if parent["constraints"]:
        parts.append("THE PARENT'S CONSTRAINTS: " + "; ".join(parent["constraints"]))
    if feedback:
        parts.append("YOUR LAST ANSWER FOR THIS PART WAS SENT BACK. Fix exactly these problems:\n- "
                     + "\n- ".join(feedback))
    parts.append(f"Now specify {node['id']}.")
    return _ask(client, SPECIFY_SYSTEM, "\n\n".join(parts), f"specify {node['id']}", "specify_answer")


def check(client, node: Dict[str, Any], parent: Dict[str, Any], design_text: str = "") -> Any:
    shown = {k: node[k] for k in ("id", "kind", "purpose", "contract", "constraints", "acceptance", "owned_classes")}
    parts = [f"THE PARENT {parent['id']} - {parent['purpose']}\n{_contract(parent)}"] + _design(parent, design_text) + [
             "THE PART TO CHECK (JSON):\n" + json.dumps(shown, ensure_ascii=False, indent=1),
             "Check every acceptance item and the contract. Now check " + node["id"] + "."]
    return _ask(client, CHECK_SYSTEM, "\n\n".join(parts), f"check {node['id']}", "check_answer")

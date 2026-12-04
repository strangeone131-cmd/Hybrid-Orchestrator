r"""tree/stations.py - the model STATIONS of the tree: Split, Specify and Check (one small job per call).

VERSION 1.3.1  (2026-12-04, CR 59; 1.3.0 CR 58; 1.2.0 CR 56; 1.1.0 CR 55; roadmap.md sections 39.4, 39.6 and 39.8)

Each station builds a SMALL prompt that holds only what its job needs - its own node, the parent's contract and the
short registry summary, never the whole project - asks for one fixed JSON form (structured output), and returns the
answer. It does not store anything and does not decide what happens next: tree/planner.py does.

  split(client, parent, design_text, registry, feedback)       -> split_answer   (all children of one branch)
  specify(client, node, parent, siblings, registry, feedback, design_text)  -> specify_answer (one child)
  check(client, node, parent, design_text)                     -> check_answer   (PASS / FAIL by a DIFFERENT model)
  read_check(answer)                                           -> what the checker's answer says, judged by CODE
                                                                  (1.3.0; used by tree/planner.py and checker_trial.py)
  (1.1.0) design_text is given only to parts DIRECTLY under the top node (their parent is the whole program, so the
  design document is their real contract). Deeper parts keep only their parent's contract (small prompts).

Before a call the prompt-size alarm looks at it; at STOP nothing is sent (StationRefused, PROMPT_TOO_LARGE).
A model error (Pinky away, cut-off answer, not JSON) comes back as local_planner_client.PlannerError.

CHANGELOG
---------
1.3.1  2026-12-04  CR 59 (B3 round 2a, read in the real answers): Gemma listed the part's OWN method and class names
                   under "added" (HelloLogic.NextLine(int), HelloWindow.Show()), which made good parts fail. When the
                   node is given, read_check() does not count an "added" entry that is just one of the part's own
                   provided methods with exactly its parameter list, its bare name, or an owned class (spaces, case,
                   quotes and a trailing dot ignored). Any other parameter list or free text still counts (independent
                   review before CR 59). The user's OK after round 2a: (a) THE VERDICT IS TAKEN FROM THE LINES by
                   code (FAIL when a line is not ok or something real is added, else PASS); the checker's own verdict
                   is kept, and a difference is reported as a mismatch; a PASS by the lines that skips some of the
                   part's own lines is still a slip; (b) step 5 says the part's own provided methods and classes are
                   never an addition, and a FAIL must be shown in the lines.
1.3.0  2026-12-04  CR 58 (B3 round 1, the user's findings): the checker had one free list of "items", so it chose what
                   to check: it checked the part's own lines and never asked what the part LEFT OUT or CHANGED (F4) or
                   whether a text was exact (F3). Now (a) the answer form check_answer has five REQUIRED sections,
                   filled in before the verdict: acceptance, constraints, parent_rules (the parent's rules the part
                   must keep: nothing left out, nothing changed), texts (every exact text or value, character for
                   character) and added (anything not asked for); (b) the instructions are the same five numbered
                   steps; (c) the check prompt also shows the PARENT'S constraints and acceptance (deeper parts are
                   checked against their parent only, so the parent's rules must be in front of the checker);
                   (d) read_check(): ONE place where code judges an answer - PASS is accepted only when every line of
                   every section is ok and nothing is added (else a slip), used by the planner and the trial alike.
                   Independent review before CR 58: the check prompt also lists the SIBLING parts and step 3 asks for
                   the parent's rules that touch what this part provides and that no sibling takes care of (a maker
                   cannot dodge a rule by narrowing its purpose; no false alarms for a sibling's rules); the top
                   node's placeholder acceptance is not shown as a rule; "none" / "nothing" / "n/a" in added do not
                   count; a PASS that skips some of the part's own acceptance items or constraints is a slip (counted up to
                   the form's own limit, so a part with more lines than the form allows can still pass).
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
import re
from typing import Any, Dict, List, Optional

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
    "You are the CHECKER of a software assembly line. You did not make this part. The part must match its PARENT; "
    "when the design document is given, it is the parent's content. Fill in the form in this order. "
    "1. acceptance: each of the part's acceptance items; ok is true only if it agrees with the parent. "
    "2. constraints: each of the part's constraints; ok is true only if it agrees with the parent. "
    "3. parent_rules: each rule of the parent that touches what this part provides and that no sibling part takes "
    "care of (every number, limit, text, time and behaviour); ok is true only if the part keeps it exactly. Nothing "
    "may be left out or changed. "
    "4. texts: each exact text or value the part names; ok is true only if it is character for character what the "
    "parent says (the same value in other units, such as 1000 ms for 1 s, matches). "
    "5. added: every feature or behaviour the part adds that the parent does not ask for. The part's own provided "
    "methods and classes are never an addition: do not list them; leave it empty if there is none. "
    "Then the verdict: PASS only if every line is ok and nothing is added; otherwise FAIL. A FAIL must be shown in "
    "the lines above: mark the line that is not ok. Give the reason code, the problem in one sentence and, if you "
    "can, a short hint. Answer only in the JSON form you are given.")

CHECK_SECTIONS = ("acceptance", "constraints", "parent_rules", "texts")    # (1.3.0) the lines with ok true/false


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


def _parent_rules(parent: Dict[str, Any], design_text: str = "") -> str:
    """(1.3.0) The parent's own constraints and acceptance: the rules a child must keep (values flow down). Not for
    the top node when the design document is shown: its acceptance is only a placeholder ("the program does
    everything...") that no single part does (independent review before CR 58)."""
    if design_text and int(parent.get("level", 0)) == 0:
        return ""
    lines = []
    if parent.get("constraints"):
        lines.append("its constraints: " + "; ".join(parent["constraints"]))
    if parent.get("acceptance"):
        lines.append("its acceptance: " + "; ".join(parent["acceptance"]))
    return ("\n" + "\n".join(lines)) if lines else ""


def check(client, node: Dict[str, Any], parent: Dict[str, Any], design_text: str = "",
          siblings: List[Dict[str, Any]] = ()) -> Any:
    shown = {k: node[k] for k in ("id", "kind", "purpose", "contract", "constraints", "acceptance", "owned_classes")}
    sib = "\n".join(f"- {s['id']} {s.get('name', '')}: {s['purpose']} Provides: "
                    f"{'; '.join(s['contract']['provides']) or '(nothing)'}"
                    for s in siblings if s["id"] != node["id"]) or "(none)"
    parts = [f"THE PARENT {parent['id']} - {parent['purpose']}\n{_contract(parent)}{_parent_rules(parent, design_text)}"] + \
        _design(parent, design_text) + ["ITS SIBLING PARTS (they take care of their own rules):\n" + sib] + [
             "THE PART TO CHECK (JSON):\n" + json.dumps(shown, ensure_ascii=False, indent=1),
             "Fill in every section of the form, step by step, then give the verdict. Now check " + node["id"] + "."]
    return _ask(client, CHECK_SYSTEM, "\n\n".join(parts), f"check {node['id']}", "check_answer")


def _sig(text: str) -> str:
    """(1.3.1) A name or signature without spaces, quotes or a trailing dot, in lower case: 'Sum(int, int)' ->
    'sum(int,int)'."""
    return re.sub(r"\s+", "", text.strip().strip(".").strip("`'\"")).lower()


def _own_name(entry: str, node: Dict[str, Any]) -> bool:
    """(1.3.1) True when an 'added' entry is only one of the part's own names: a provided method with exactly its
    parameter list, a provided method's bare name, or an owned class. Any other parameter list or free text still
    counts as an addition (independent review before CR 59: a new overload must never be hidden)."""
    provides = (node.get("contract") or {}).get("provides") or []
    full = {_sig(p) for p in provides}
    bare = {_sig(p).split("(")[0] for p in provides} | {_sig(c) for c in node.get("owned_classes") or []}
    e = _sig(entry)
    return (e in full) if "(" in e else (e in bare)


NOTHING_ADDED = {"none", "nothing", "n/a", "na", "no", "-", "no additions", "nothing added", "none added",
                 "no addition", "nothing is added"}


def read_check(answer: Any, node: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """(1.3.0; 1.3.1) What a checker's answer says, judged by CODE (the one place for this rule).
    (1.3.1) THE VERDICT IS TAKEN FROM THE LINES, not from the checker's own last word: FAIL when a line is not ok
    or something real is added, else PASS. The checker's own verdict is kept as model_verdict; when the two differ,
    mismatch is True and 'why' says so (round 2a: Gemma failed good parts for reasons it never marked in a line).
    Returns {usable, verdict, model_verdict, mismatch, why, not_ok, added}. usable False = the answer is outside the
    form, or (when the node is given) a PASS by the lines that skipped some of the part's own acceptance items or
    constraints - incomplete evidence, a checker slip. not_ok = the lines (with their section) that are not ok;
    added = real additions ("none", "nothing", "n/a" and the part's own names do not count)."""
    bad = schemas.validate(answer, schemas.load("check_answer"))
    if bad:
        return {"usable": False, "verdict": None, "model_verdict": None, "mismatch": False,
                "why": "answer outside the form: " + "; ".join(bad), "not_ok": [], "added": []}
    not_ok = [f"{sec}: {line['item']}" for sec in CHECK_SECTIONS for line in answer[sec] if not line["ok"]]
    added = [a for a in answer["added"] if a.strip().strip(".").lower() not in NOTHING_ADDED
             and not (node is not None and _own_name(a, node))]
    verdict = "FAIL" if (not_ok or added) else "PASS"
    out = {"usable": True, "verdict": verdict, "model_verdict": answer["verdict"],
           "mismatch": answer["verdict"] != verdict, "why": "", "not_ok": not_ok, "added": added}
    if verdict == "PASS" and node is not None:
        form = schemas.load("check_answer")["properties"]
        need = {sec: min(len(node.get(sec) or []), int(form[sec].get("maxItems", 10 ** 6)))     # never more than the
                for sec in ("acceptance", "constraints")}                                      # form allows
        skipped = [f"{sec} ({len(answer[sec])} lines for {need[sec]} in the part)"
                   for sec in ("acceptance", "constraints") if len(answer[sec]) < need[sec]]
        if skipped:
            return dict(out, usable=False, why="it skipped some of the part's own lines: " + "; ".join(skipped))
    if out["mismatch"]:
        evidence = "; ".join(not_ok + [f"added: {a}" for a in added]) or "every line ok and nothing added"
        out["why"] = f"the checker said {answer['verdict']}, its lines say {verdict} ({evidence})"
    return out

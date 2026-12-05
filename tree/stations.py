r"""tree/stations.py - the model STATIONS of the tree: Split, Specify and Check (one small job per call).

VERSION 1.5.0  (2026-12-05, CR 76; 1.4.0 CR 75; 1.3.1 CR 59; 1.3.0 CR 58; 1.2.0 CR 56; 1.1.0 CR 55; roadmap 39.4-39.15)

Each station builds a SMALL prompt that holds only what its job needs - its own node, the parent's contract and the
short registry summary, never the whole project - asks for one fixed JSON form (structured output), and returns the
answer. It does not store anything and does not decide what happens next: tree/planner.py does.

  split(client, parent, design_text, registry, feedback)       -> split_answer   (all children of one branch)
  specify(client, node, parent, siblings, registry, feedback, design_text)  -> specify_answer (one child)
  check(client, node, parent, design_text)                     -> check_answer   (PASS / FAIL by a DIFFERENT model)
  numbered(node, parent, design_text)                          -> (1.4.0) the numbered lines the checker judges:
                                                                  the part's A1.. and C1.., the parent's rules R..
  read_check(answer, node, numbers)                            -> what the checker's answer says, judged by CODE
                                                                  (1.3.0; used by tree/planner.py and checker_trial.py)
  (1.1.0) design_text is given only to parts DIRECTLY under the top node (their parent is the whole program, so the
  design document is their real contract). Deeper parts keep only their parent's contract (small prompts).
  (1.4.0) The checker gets the design document CUT INTO NUMBERED RULES by tree/rules.py (one per sentence,
  R<chapter>.<n>), not the plain text, and answers by number.

Before a call the prompt-size alarm looks at it; at STOP nothing is sent (StationRefused, PROMPT_TOO_LARGE).
A model error (Pinky away, cut-off answer, not JSON) comes back as local_planner_client.PlannerError.

CHANGELOG
---------
1.5.0  2026-12-05  CR 76 (the B3 rerun of CR 75, 16:12-16:22: no false alarm any more, but F2, F4 and F6 missed 3 of 3 -
                   Gemma named the right R numbers and ticked them ok WITHOUT comparing; the same Gemma caught them on
                   2026-12-04 when it copied each rule's text). The user's idea (16:32-16:37: make the checker prove it
                   read the rule, checked by the computer): every answer line is {id, text, ok, note} - the checker
                   COPIES the line's whole text (answer form version 4, up to 1000 characters, so nothing is cut off)
                   BEFORE it judges, and read_check() checks every copy against the real numbered line (spaces and
                   line breaks aside; a leading copy of the number itself is allowed). A copy that differs - shortened,
                   cut, changed, or another line's text - makes the answer not usable (a counted slip), whatever its
                   verdict. The numbers stay (coverage check, feedback by number).
1.4.0  2026-12-05  CR 75 (roadmap 39.15 item 1, backlog A20): THE CHECKER ANSWERS BY NUMBER. Code numbers every line
                   it judges: the part's acceptance (A1 ..), its constraints (C1 ..) and the parent's rules (the design
                   document cut by tree/rules.py into one rule per sentence, R<chapter>.<n>, for parts under the top
                   node; the parent's constraints and acceptance as R1 .. deeper). The prompt shows them numbered and
                   the checker copies no text (a copied rule was cut off at 200 characters: Gemma's G6 false alarms).
                   The answer form (check_answer version 3) has three sections - acceptance, constraints, parent_rules
                   - each line {id, ok, note}; the "texts" section is gone (exact texts and values are inside the
                   numbered rules; escaped quote marks are a code rule since CR 61). Each check sends the form narrowed
                   to the part's numbers (schemas.check_form). read_check() judges by number: every A and C number
                   exactly once (a PASS that skips or doubles one is a slip), every R number named exists; it also
                   returns the R numbers confirmed ok (for the coverage check, 39.15 item 2) and the failed lines as
                   "number: note". The check prompt no longer carries the plain design document (its words are all in
                   the numbered rules, so nothing is lost and the prompt is not doubled). Split and Specify unchanged.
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
from tree import rules as RULES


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
    "You are the CHECKER of a software assembly line. You did not make this part. The part must match its PARENT'S "
    "RULES, which are numbered (R...). The part's own lines are numbered too: acceptance A1, A2 ..., constraints C1, "
    "C2 .... For EVERY line you judge: write its number, then COPY ITS WHOLE TEXT exactly as it is given above, every "
    "character, then compare it with the part, then decide ok. Fill in the form in this order. "
    "1. acceptance: every A number once; ok is true only if that line agrees with the parent's rules. "
    "2. constraints: every C number once; ok is true only if it agrees with the parent's rules. "
    "3. parent_rules: each R number that touches what this part provides and that no sibling part takes care of; ok "
    "is true only if the part keeps that rule exactly - nothing left out or changed. Every exact text or value (a "
    "number, a time, a text in quote marks) must be character for character the same; the same value in other units, "
    "such as 1000 ms for 1 s, matches. "
    "For a line that is not ok, write a short note in your own words saying what is wrong; for an ok line leave the "
    "note empty. A copied text that is shortened or changed makes your whole answer unusable. "
    "4. added: every feature or behaviour the part adds that the parent's rules do not ask for. The part's own "
    "provided methods and classes are never an addition: do not list them; leave it empty if there is none. "
    "Then the verdict: PASS only if every line is ok and nothing is added; otherwise FAIL. A FAIL must be shown in "
    "the lines above: mark the line that is not ok. Give the reason code, the problem in one sentence (name the "
    "numbers) and, if you can, a short hint. Answer only in the JSON form you are given.")

CHECK_SECTIONS = ("acceptance", "constraints", "parent_rules")    # (1.4.0) the lines by number; (1.5.0) {id, text, ok, note}


def _plain(text: str, number: str = "") -> str:
    """(1.5.0) A text for the copy check: spaces and line breaks collapsed; a leading copy of the line's own number
    ("R3.4", "R3.4:", "R3.4 -") dropped."""
    t = " ".join(str(text).split())
    if number:
        t = re.sub(r"^" + re.escape(number) + r"\s*[:.)\-]?\s*", "", t)
    return t


def copy_slips(answer: Dict[str, Any], numbers: Dict[str, List[Dict[str, Any]]]) -> List[str]:
    """(1.5.0) Every answer line whose copied text is not the real text of its numbered line, as plain lines."""
    real = {r["id"]: _plain(r["text"]) for sec in numbers.values() for r in sec}
    out = []
    for sec in CHECK_SECTIONS:
        for line in answer.get(sec) or []:
            want = real.get(line.get("id"))
            if want is None:
                continue                                    # an unknown number is refused by the form already
            got = _plain(line.get("text", ""), line["id"])
            if got != want:
                short = got[:60] + ("..." if len(got) > 60 else "")
                out.append(f"{line['id']}: the copied text is not the line's text (copied: '{short}')")
    return out


def _contract(node: Dict[str, Any]) -> str:
    c = node["contract"]
    return (f"provides: {'; '.join(c['provides']) or '(nothing)'}\n"
            f"needs: {'; '.join(c['needs']) or '(nothing)'}")


def _ask(client, system: str, prompt: str, purpose: str, form: Any) -> Any:
    """form: a form's name, or (1.4.0) the form itself (the check form narrowed to one part)."""
    alarm = prompt_size.check_prompt(system, prompt, purpose)
    if alarm.level == prompt_size.LEVEL_STOP:
        raise StationRefused("PROMPT_TOO_LARGE", alarm.message)
    return client.generate_json(system, prompt, purpose=purpose,
                                form=schemas.load(form) if isinstance(form, str) else form)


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


def numbered(node: Dict[str, Any], parent: Dict[str, Any], design_text: str = "") -> Dict[str, List[Dict[str, Any]]]:
    """(1.4.0) The numbered lines the checker judges, by section: the part's acceptance (A1 ..), its constraints
    (C1 ..) and the parent's rules (tree/rules.parent_rules: the design document's rules under the top node, the
    parent's own constraints and acceptance deeper)."""
    return {"acceptance": RULES.item_rules(node.get("acceptance") or [], "A"),
            "constraints": RULES.item_rules(node.get("constraints") or [], "C"),
            "parent_rules": RULES.parent_rules(parent, design_text)}


def form_for(numbers: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """(1.4.0) The check form narrowed to these numbers."""
    return schemas.check_form(RULES.ids(numbers["acceptance"]), RULES.ids(numbers["constraints"]),
                              RULES.ids(numbers["parent_rules"]))


def check(client, node: Dict[str, Any], parent: Dict[str, Any], design_text: str = "",
          siblings: List[Dict[str, Any]] = ()) -> Any:
    numbers = numbered(node, parent, design_text)
    shown = {k: node[k] for k in ("id", "kind", "purpose", "contract", "owned_classes")}
    sib = "\n".join(f"- {s['id']} {s.get('name', '')}: {s['purpose']} Provides: "
                    f"{'; '.join(s['contract']['provides']) or '(nothing)'}"
                    for s in siblings if s["id"] != node["id"]) or "(none)"
    where = ("the design document, cut into one numbered rule per sentence, under its own headings"
             if design_text and int(parent.get("level", 0)) == 0 else "its constraints and acceptance, numbered")
    rules_text = RULES.show(numbers["parent_rules"]) or "(none)"
    parts = [f"THE PARENT {parent['id']} - {parent['purpose']}\n{_contract(parent)}",
             f"THE PARENT'S RULES ({where}):\n{rules_text}",
             "ITS SIBLING PARTS (they take care of their own rules):\n" + sib,
             "THE PART TO CHECK (JSON):\n" + json.dumps(shown, ensure_ascii=False, indent=1),
             "ITS ACCEPTANCE:\n" + (RULES.show(numbers["acceptance"]) or "(none)"),
             "ITS CONSTRAINTS:\n" + (RULES.show(numbers["constraints"]) or "(none)"),
             "Fill in every section of the form, step by step, BY NUMBER, then give the verdict. Now check "
             + node["id"] + "."]
    return _ask(client, CHECK_SYSTEM, "\n\n".join(parts), f"check {node['id']}", form_for(numbers))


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


def read_check(answer: Any, node: Optional[Dict[str, Any]] = None,
               numbers: Optional[Dict[str, List[Dict[str, Any]]]] = None) -> Dict[str, Any]:
    """(1.3.0; 1.3.1; 1.4.0) What a checker's answer says, judged by CODE (the one place for this rule).
    THE VERDICT IS TAKEN FROM THE LINES, not from the checker's own last word: FAIL when a line is not ok or
    something real is added, else PASS. The checker's own verdict is kept as model_verdict; when the two differ,
    mismatch is True and 'why' says so.
    (1.4.0) numbers = numbered(node, parent, design_text): the answer is checked against the form narrowed to them,
    and a PASS by the lines is a slip (usable False, incomplete evidence) when it skips or doubles one of the part's
    own A or C numbers, or names an R number twice. Without numbers only the plain form is checked.
    (1.5.0) With numbers, every line's copied text must be the real text of its numbered line (copy_slips); one
    wrong copy makes the whole answer not usable (a slip), PASS or FAIL - the copy is the proof the line was read.
    Returns {usable, verdict, model_verdict, mismatch, why, not_ok, not_ok_ids, added, ok_rules}: not_ok = the
    failed lines as "number: note"; not_ok_ids = their numbers; added = real additions ("none", "nothing", "n/a" and
    the part's own names do not count); ok_rules = the R numbers this answer confirms ok (39.15 item 2, coverage)."""
    form = form_for(numbers) if numbers is not None else schemas.load("check_answer")
    bad = schemas.validate(answer, form)
    if bad:
        return {"usable": False, "verdict": None, "model_verdict": None, "mismatch": False,
                "why": "answer outside the form: " + "; ".join(bad), "not_ok": [], "not_ok_ids": [], "added": [],
                "ok_rules": []}
    if numbers is not None:                                          # (1.5.0) the proof of reading
        wrong = copy_slips(answer, numbers)
        if wrong:
            return {"usable": False, "verdict": None, "model_verdict": answer["verdict"], "mismatch": False,
                    "why": "a copied line is wrong: " + "; ".join(wrong), "not_ok": [], "not_ok_ids": [],
                    "added": [], "ok_rules": []}
    lines = [line for sec in CHECK_SECTIONS for line in answer[sec]]
    not_ok = [f"{line['id']}: {line['note'].strip() or 'not ok (no note)'}" for line in lines if not line["ok"]]
    not_ok_ids = [line["id"] for line in lines if not line["ok"]]
    added = [a for a in answer["added"] if a.strip().strip(".").lower() not in NOTHING_ADDED
             and not (node is not None and _own_name(a, node))]
    verdict = "FAIL" if (not_ok or added) else "PASS"
    ok_rules = []
    for line in answer["parent_rules"]:
        if line["ok"] and line["id"] not in ok_rules:
            ok_rules.append(line["id"])
    out = {"usable": True, "verdict": verdict, "model_verdict": answer["verdict"],
           "mismatch": answer["verdict"] != verdict, "why": "", "not_ok": not_ok, "not_ok_ids": not_ok_ids,
           "added": added, "ok_rules": ok_rules}
    if verdict == "PASS" and numbers is not None:
        slips = []
        for sec in ("acceptance", "constraints"):
            got = [line["id"] for line in answer[sec]]
            want = RULES.ids(numbers[sec])
            missing = [i for i in want if i not in got]
            doubled = sorted({i for i in got if got.count(i) > 1})
            if missing:
                slips.append(f"{sec}: {', '.join(missing)} not answered")
            if doubled:
                slips.append(f"{sec}: {', '.join(doubled)} answered twice")
        got_r = [line["id"] for line in answer["parent_rules"]]
        doubled_r = sorted({i for i in got_r if got_r.count(i) > 1})
        if doubled_r:
            slips.append(f"parent_rules: {', '.join(doubled_r)} answered twice")
        if slips:
            return dict(out, usable=False, ok_rules=[],
                        why="it skipped or doubled some of its numbers: " + "; ".join(slips))
    if out["mismatch"]:
        evidence = "; ".join(not_ok + [f"added: {a}" for a in added]) or "every line ok and nothing added"
        out["why"] = f"the checker said {answer['verdict']}, its lines say {verdict} ({evidence})"
    return out

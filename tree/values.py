r"""tree/values.py - the checker in small steps: a CODE VALUE CHECK, then MICRO-CHECKS (roadmap.md 39.16, CR 79).

VERSION 1.6.0  (2026-12-06, CR 90; 1.5.0 CR 85; 1.4.0 CR 83; 1.3.0 CR 82; 1.2.0 CR 81; 1.1.0 CR 80; 1.0.0 CR 79)

Why
  One big check call (a part against about 31 rules at once) let the checker tick rules "ok" without comparing them
  (B3 after CR 75 and CR 76: F2, F4 and F6 missed 3 of 3). Here the work is cut into small pieces: CODE does what
  code can do exactly (find the values, pick the rules, pair the lines, decide the verdict) and the checker model
  only answers short yes/no questions, one per call. For the B3 trial only (checker_trial.py --micro); the tree's
  planner keeps its one big check call until this has passed B3 (the user, 2026-12-05).

The steps for one part (the code rules of tree/inspection run before, as always)
  1. VALUE CHECK (code, no model) - values_of(), value_flags()
     From every line of the part (acceptance A1.., constraints C1..) and every rule of the parent (R..), code takes
     the VALUES: numbers, with "ms", "s" and "second(s)" turned into milliseconds, and texts in quote marks. Numbers
     inside a method call - the 999 of LinesDueAt(999) - are test inputs, not claims, and are skipped. A value of
     the part that is also in the parent's rules (in any of its units) is fine. A value that is NOT there becomes a
     QUESTION for step 2 - never a FAIL on its own, because some right values are worked out, not written (11
     characters = the length of "Hello world"; 12 log lines = 1 + 10 + 1).
  2. MICRO-CHECKS (the checker model, one short question per call) - questions(), micro_check()
     V  VALUE question, one per flagged value: the rules picked for the part, the part's line, "does this value
        follow from the rules?" -> yes / no. A "yes" must name the rule it follows from (the user, 2026-12-05);
        code checks that the number is one of the rules shown.
     P  AGREE question, one per pair of the part's own lines that name the same method of the part (F2: C3 and A4
        both name IsFinished) -> "can both be true at once?" yes / no.
     K  KEEP question, one per rule picked for the part -> keep / break / not mine. "keep" must name the part's
        line that keeps the rule (A.. or C..); code checks that the line exists.
     How code picks a part's rules - pick_rules(): the PICK_TOP rules that share the most words with the part (its
     name, purpose, provided methods and lines), plus every rule that shares a TIME value with the part (small
     shared numbers such as 1 or 25 would pick too much, so only times count). Code only - the user, 2026-12-05.
     The V questions show the picked rules, or every rule when none was picked. A part with no question at all (no
     value outside the rules, no pair, no rule picked) PASSES with the note "no question was asked": the coverage
     check at the level gate (CR 75) is what notices a rule that no part takes care of.
     D  ADDED question (1.2.0), one per part, WIDE: every rule of the program, the other parts, the whole part ->
        "does any line do something no rule asks for?" yes / no; "yes" fails and must cite the part's line.
     J  WHOSE JOB? (1.3.0), asked only after a K "break" that cites no line: every part listed, "which part's
        job is this rule?" -> a part's id. Another part -> the break is overruled; this part -> it stands.
  3. VERDICT BY CODE - verdict()
     FAIL when any V or P question is answered "no" or any K question "break"; PASS otherwise. An answer outside its
     little form, or a "yes" / "keep" that names no valid number, makes the part's answer NOT USABLE (as a wrong
     copy did in CR 76). The failed questions and the checker's one line go to whoever reads the result.

Each question's answer form is made by code for that question (micro_form): the answer word is one of a fixed
list, the cited number one of the numbers shown, the reason at most WHY_MAX characters - so the reply stays tiny
whatever the profile's reply cap. The form lives here, not in engine\schemas, until the tree's planner uses it
(engine\schemas' form list is read by check_tree_groundwork.py, which is not part of this change).

For the user: python -m tree.values b3_known_faults     shows, for every part of a checker test set, the flagged
              values, the picked rules and every question - it only reads; nothing is sent to any model.

CHANGELOG
---------
1.6.0  2026-12-06  CR 90: the trial copy tree/values_ab.py (CR 86, values.py 1.5.0 with changes A and B) becomes
                   values.py, word for word apart from this header, the VERSION lines and VALUES_VERSION. Chosen after
                   the B3 --dispute runs with Qwen's thinking OFF: A alone missed the bar (G2, G6), B met it (G6),
                   A+B met it best (G6 only; 2026-12-06 03:49, again at 13:31, and on the labelled test set
                   b3_known_faults_v2 at 14:47). The code is marked "(CR 86 A)" and "(CR 86 B)":
                   A - the MAKER must check the rule itself and, before a FIX, copy into rule_words the exact words
                     of the rule its line breaks; code checks those words are in a rule (quotes_a_rule) and refuses
                     a fix without them; a fix for the "added" question needs none (it takes something out).
                   B - fewer false alarms from the checker: the whose-job question follows EVERY keep "break" (also
                     one that cites a line); a value question's reason works the count out step by step (up to 320
                     characters); quote marks alone never make a break (in the keep question, and code overrules a
                     break about quote marks when the cited line holds the rule's quoted text).
                   Still for the B3 trial only (checker_trial.py --micro / --dispute); the tree's planner does not
                   use the micro-checks yet.
1.5.0  2026-12-06  CR 85, after the B3 --dispute run with Qwen's thinking OFF (00:08-00:44: G1 failed 2 of 3): the
                   maker's FIX is read more carefully - read_maker(). Qwen sometimes repeats the line's id in front
                   of its new text ("A3  LinesDueAt(0) is 1, ..." for line A3, even "A3  A3  ..."): that id is
                   taken off, and spacing does not count when the new text is compared with the old line. G1's
                   "fix" was word for word the old A3 with "A3" in front - it is now refused as "the same text", so
                   a good line is not replaced by itself. A fix that ADDS to a line is still a fix (F4's missing
                   range is fixed that way).
1.4.0  2026-12-05  CR 83 - THE BACK-AND-FORTH (backlog A21, roadmap 39.15 item 3, on the micro-checks; the user,
                   21:43-21:47: "sending the 'wrong' answers to Qwen with the answer Gemma gave"): pieces for the
                   trial's rounds (checker_trial.py --dispute). A failed question goes to the MAKER (Qwen) with the
                   checker's answer and reason: dispute_question(). The maker answers FIX (the corrected text of one
                   line of the part) or DISPUTE (why the checker is wrong, citing the part's line that meets the
                   rule) - read_maker(). A fix is applied by code - apply_fix() - and the whole part is checked
                   again; a dispute goes back to the checker with the same question plus the maker's argument -
                   recheck_question(). The rounds, the model switches and the scoring are in checker_trial.py.
1.3.0  2026-12-05  CR 82, after the third B3 run with --micro (21:10-21:21: all 6 faults caught 3 of 3 with the right
                   reason; G1, G3, G4 clean; G2, G5, G6 still failed 3 of 3):
                   - QUOTE MARKS only mark where a text starts and ends; they are not part of the text (G5: "A4
                     omits the quotes"). In the system text.
                   - ADDED (D1): a count, number or time WORKED OUT from the rules (e.g. how many lines a log has)
                     is not an addition (G2: "the count of 12 lines is not specified").
                   - WHOSE JOB? (J): when a keep question is answered "break" WITHOUT citing a line ("the part
                     leaves the rule out"), code asks one more short question: "which part's job is this rule?"
                     with every part of the program listed. Another part named -> code OVERRULES the break (it
                     counts as "not mine"); this part named -> the break stands. (G5's "show the result for 5 s"
                     and G6's "the question at 12.75 s" were breaks for rules of another part's job; F4's missing
                     1-to-100 range is a break of NumberRules' own job.) A break that cites a line (a contradiction)
                     is never asked again.
1.2.0  2026-12-05  CR 81, after the second B3 run with --micro (20:50-20:58: all 6 faults caught 3 of 3 for the
                   first time, but G1, G5, G6 failed 3 of 3 and G2, G4 once; F5 "caught" only for wrong reasons):
                   ROUTING BY CHECK TYPE (the user's idea, 21:05): each kind of check gets the prompt made for it.
                   - NARROW (as before): V value, P agree, K keep - exact comparisons, one rule or two lines at a time.
                   - WIDE, new: D ADDED, one per part - "does any line of this part do something NO rule of the
                     program asks for?" Only answerable with ALL the rules in view (the picked rules cannot show
                     that nothing asks for "save the result to a file" - F5). The prompt starts with every rule of
                     the program, the same text for every part of one program (so Ollama can reuse its work on that
                     opening), then the other parts, then the whole part. "yes" fails the part and must cite the
                     part's line that adds it; ways of doing an asked-for job (helpers, test examples, how a value
                     is worked out) are not additions.
                   - K keep question shows what the part USES from other parts (its needs) and says that a rule kept
                     through a part it uses is kept (G6: the window takes its times from AlphabetLetters).
                   - Quote marks ' and " count as the same (G5: ' 7 ' against " 7 "). In the system text.
1.1.0  2026-12-05  CR 80, after the first B3 run with --micro (20:33-20:40: F2 and F4 caught 3 of 3 for the first
                   time, 12.7 s per part, but 5 of 6 good parts failed and F6 was missed):
                   - REASON FIRST: the answer form asks for "why" BEFORE "answer" and "cite" (it was answer, cite,
                     why). F6: Gemma wrote "12500 ms is 12.5 s, but the rule says 12.75 s" and still answered "keep"
                     / "yes" - the word came before the thinking. The system text says so too.
                   - KEEP question: "break" only when a line of the part CONTRADICTS the rule, or when the part's own
                     job needs the rule and no line of the part covers it. A detail the part adds that the rule does
                     not mention is not a break; a rule (or the part of a rule) that is another part's job is "not
                     mine". (G4, G5, G6 failed on "the rule does not specify ..." and on other parts' jobs.)
                   The value and agree questions are unchanged in wording (G1, G2: next, if still needed).
1.0.0  2026-12-05  new (CR 79; roadmap 39.16, the user's answers of 19:19 and 19:23).
"""

import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from engine import prompt_size
from tree import rules as RULES

VALUES_VERSION = "1.6.0"

PICK_TOP = 5            # rules picked by shared words (a setting; the design note's starting value)
PAIRS_MAX = 6           # at most this many AGREE pairs per part (the first ones, in line order)
WHY_MAX = 200           # the checker's one-line reason, in characters
WHY_MAX_WORKING = 320   # (CR 86 B) a value question's reason holds the working out

MICRO_SYSTEM = (
    "You are the CHECKER of a software assembly line. You answer ONE short question about ONE part of a program. "
    "Read the lines you are given and compare them exactly: numbers, times (1 s = 1000 ms) and texts in quote marks "
    "must agree. Answer only in the JSON form you are given, in its order: FIRST one short line of reasoning (why), "
    "THEN the answer word that follows from that reasoning, THEN the number you cite (or an empty text when you "
    "cite none). If your reasoning finds a difference, the answer must say so. Quote marks (' or \") only show where a "
    "text starts and ends; they are not part of the text: 'abc', \"abc\" and abc written between quote marks of "
    "either kind are the same text.")

_TIME = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|secs?|seconds?)(?![A-Za-z])")
_NUM = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)(?![\w])")
_CALL = re.compile(r"\b[A-Za-z_]\w*\(([^()]*)\)")
_QUOTED = re.compile(r"[\"“]([^\"”]{1,200})[\"”]")
_STOP = set("a an the is are be of to and or in on at by for from with as it its this that then each one only no not "
            "any after before when what which window program part line lines must should can will all every "
            "same other than into out has have does".split())


# ====================================================================================== values
def _amount(text: str) -> float:
    return float(text)


def values_of(text: str, skip_calls: bool = True) -> List[Tuple[str, Any, str]]:
    """The values in one line as (kind, amount, as written). kind "time" = milliseconds, "number" = a bare number,
    "text" = a text in quote marks. With skip_calls the arguments inside a method call are left out (test inputs)."""
    t = str(text)
    out: List[Tuple[str, Any, str]] = []
    for m in _QUOTED.finditer(t):
        out.append(("text", m.group(1).strip(), m.group(0)))
    t = _QUOTED.sub(" ", t)
    if skip_calls:
        t = _CALL.sub(lambda m: "()", t)
    taken = []
    for m in _TIME.finditer(t):
        v, unit = _amount(m.group(1)), m.group(2).lower()
        ms = v if unit.startswith("m") else v * 1000
        out.append(("time", round(ms, 3), m.group(0)))
        taken.append(m.span())
    for m in _NUM.finditer(t):
        if any(a <= m.start() < b for a, b in taken):
            continue
        out.append(("number", _amount(m.group(1)), m.group(0)))
    return out


def _pool(rules: List[Dict[str, Any]]) -> Dict[str, set]:
    """Every value of the rules, by kind, for looking up. A bare number in a rule may also be read as seconds or ms."""
    pool = {"time": set(), "number": set(), "text": set()}
    for r in rules:
        for kind, amount, _ in values_of(r["text"], skip_calls=False):
            if kind == "text":
                pool["text"].add(str(amount).lower())
            else:
                pool[kind].add(round(float(amount), 3))
    return pool


def _found(value: Tuple[str, Any, str], pool: Dict[str, set], rules_text: str) -> bool:
    kind, amount, _ = value
    if kind == "text":
        return str(amount).lower() in pool["text"] or str(amount).lower() in rules_text
    a = round(float(amount), 3)
    if kind == "time":
        return a in pool["time"] or round(a / 1000, 3) in pool["number"] or a in pool["number"]
    return (a in pool["number"] or round(a * 1000, 3) in pool["time"] or a in pool["time"])


def part_lines(numbers: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """The part's own numbered lines, acceptance first, then constraints (A1.., C1..)."""
    return list(numbers.get("acceptance") or []) + list(numbers.get("constraints") or [])


def value_flags(numbers: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Step 1: every value of the part's lines that is NOT in the parent's rules: [{line, text, value}], one per line
    and value (a value written twice in one line counts once)."""
    rules = numbers.get("parent_rules") or []
    pool = _pool(rules)
    rules_text = " ".join(r["text"] for r in rules).lower()
    flags: List[Dict[str, Any]] = []
    for line in part_lines(numbers):
        seen = set()
        for value in values_of(line["text"]):
            key = (value[0], value[1])
            if key in seen or _found(value, pool, rules_text):
                continue
            seen.add(key)
            flags.append({"line": line["id"], "text": line["text"], "value": value[2].strip(), "kind": value[0]})
    return flags


# ====================================================================================== picking and pairing
def _words(text: str) -> set:
    t = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(text))
    return {w for w in re.findall(r"[a-z]+", t.lower()) if w not in _STOP and len(w) > 2}


def _times(text: str, skip_calls: bool) -> set:
    return {round(float(a), 3) for k, a, _ in values_of(text, skip_calls) if k == "time" and float(a) > 0}


def pick_rules(node: Dict[str, Any], numbers: Dict[str, List[Dict[str, Any]]], top: int = PICK_TOP) -> List[Dict[str, Any]]:
    """The rules a part is asked about (code only): the `top` rules sharing the most words with the part (ties in
    rule order; a rule sharing no word is never picked by words), plus every rule sharing a time with the part's
    lines. Returned in rule order."""
    rules = numbers.get("parent_rules") or []
    lines = part_lines(numbers)
    pw = _words(" ".join([str(node.get("name") or ""), str(node.get("purpose") or "")]
                         + list((node.get("contract") or {}).get("provides") or []) + [ln["text"] for ln in lines]))
    scored = sorted(((len(_words(r["text"]) & pw), i) for i, r in enumerate(rules)), key=lambda x: (-x[0], x[1]))
    chosen = {i for score, i in scored[:top] if score > 0}
    part_times = set().union(*[_times(ln["text"], True) for ln in lines]) if lines else set()
    for i, r in enumerate(rules):
        if part_times & _times(r["text"], False):
            chosen.add(i)
    return [rules[i] for i in sorted(chosen)]


def _method_names(node: Dict[str, Any]) -> List[str]:
    names = []
    for p in (node.get("contract") or {}).get("provides") or []:
        m = re.match(r"\s*(?:[\w]+\.)?([A-Za-z_]\w*)", str(p))
        if m and m.group(1) not in names:
            names.append(m.group(1))
    return names


def agree_pairs(node: Dict[str, Any], numbers: Dict[str, List[Dict[str, Any]]], limit: int = PAIRS_MAX
                ) -> List[Tuple[Dict[str, Any], Dict[str, Any], str]]:
    """Pairs of the part's own lines that name the same provided method (a whole word), in line order, at most
    `limit`. Each pair once, even when the two lines share several methods."""
    lines = part_lines(numbers)
    pairs, seen = [], set()
    for name in _method_names(node):
        hit = [ln for ln in lines if re.search(rf"\b{re.escape(name)}\b", ln["text"])]
        for i in range(len(hit)):
            for j in range(i + 1, len(hit)):
                key = (hit[i]["id"], hit[j]["id"])
                if key not in seen:
                    seen.add(key)
                    pairs.append((hit[i], hit[j], name))
    order = {ln["id"]: k for k, ln in enumerate(lines)}
    pairs.sort(key=lambda p: (order[p[0]["id"]], order[p[1]["id"]]))
    return pairs[:limit]


# ====================================================================================== the questions
def micro_form(words: List[str], cite_ids: List[str], why_max: int = WHY_MAX) -> Dict[str, Any]:
    """The answer form of one question, IN THIS ORDER (1.1.0: reason first): {why: one short line, answer: one of
    words, cite: one of cite_ids or ""}. Ollama's structured output writes the fields in the form's order, so the
    model reasons before it commits to the answer word."""
    return {"type": "object", "additionalProperties": False, "required": ["why", "answer", "cite"],
            "properties": {"why": {"type": "string", "maxLength": why_max},
                           "answer": {"type": "string", "enum": list(words)},
                           "cite": {"type": "string", "enum": list(cite_ids) + [""]}}}


def _part_block(node: Dict[str, Any], numbers: Dict[str, List[Dict[str, Any]]]) -> str:
    contract = node.get("contract") or {}
    provides = "; ".join(contract.get("provides") or []) or "(nothing)"
    uses = "; ".join(contract.get("needs") or []) or "(nothing)"
    lines = "\n".join(f"{ln['id']}  {ln['text']}" for ln in part_lines(numbers)) or "(none)"
    return (f"THE PART {node.get('id', '')} {node.get('name', '')}: {node.get('purpose', '')}\n"
            f"It provides: {provides}\nIt uses from other parts: {uses}\nIts lines:\n{lines}")


def questions(node: Dict[str, Any], numbers: Dict[str, List[Dict[str, Any]]],
              siblings: List[Dict[str, Any]] = ()) -> List[Dict[str, Any]]:
    """Every question for one part, in the order V, P, K, D: [{qid, kind, purpose, prompt, form, words, fail_on,
    cite_ids, cite_needed_for, about}]. Code only - nothing is sent."""
    picked = pick_rules(node, numbers)
    # a value question needs rules to compare with: the picked ones, or every rule when none was picked
    for_values = picked or list(numbers.get("parent_rules") or [])
    shown_rules = RULES.show(for_values) or "(the parent has no rules)"
    rule_ids = RULES.ids(for_values)
    line_ids = [ln["id"] for ln in part_lines(numbers)]
    nid = node.get("id", "")
    out: List[Dict[str, Any]] = []
    for k, f in enumerate(value_flags(numbers), 1):
        prompt = (f"THE RULES OF THE PROGRAM (numbered):\n{shown_rules}\n\n"
                  f"THE PART'S LINE {f['line']}:  {f['text']}\n\n"
                  f"QUESTION: The value {f['value']} in line {f['line']} is not written in the rules. Does it follow "
                  "from the rules above - by simple working out (a count, a sum, a length of a text, the same time in "
                  "other units) - and agree with them? Answer yes or no. For yes, cite the number of the rule it "
                  "follows from. For no, cite the rule it breaks, or nothing.\n"
                  # (CR 86 B) the working is written out in the reason, step by step
                  "In your reason, WORK IT OUT step by step before you answer. For a count, count every item: an "
                  "item before a range, the range itself (from a to b is b - a + 1 items), an item after it - "
                  "for example 'START, then ITEM 1 up to ITEM 10, then END' is 1 + 10 + 1 = 12.")
        out.append({"qid": f"V{k}", "kind": "value", "purpose": f"micro {nid} V{k}", "prompt": prompt,
                    "form": micro_form(["yes", "no"], rule_ids, WHY_MAX_WORKING), "words": ["yes", "no"], "fail_on": "no",
                    "cite_ids": rule_ids, "cite_needed_for": "yes",
                    "about": f"{f['line']}: value {f['value']}"})
    for k, (a, b, name) in enumerate(agree_pairs(node, numbers), 1):
        prompt = (f"THE PART {nid} {node.get('name', '')}: {node.get('purpose', '')}\n\n"
                  f"LINE {a['id']}:  {a['text']}\nLINE {b['id']}:  {b['text']}\n\n"
                  f"QUESTION: Both lines say something about {name}. Can both lines be true at the same time, with "
                  "every number and time as written? Answer yes or no; cite nothing.")
        out.append({"qid": f"P{k}", "kind": "agree", "purpose": f"micro {nid} P{k}", "prompt": prompt,
                    "form": micro_form(["yes", "no"], []), "words": ["yes", "no"], "fail_on": "no",
                    "cite_ids": [], "cite_needed_for": "",
                    "about": f"{a['id']} and {b['id']} ({name})"})
    sib = "\n".join(f"- {s.get('id', '')} {s.get('name', '')}: {s.get('purpose', '')}"
                    for s in siblings if s.get("id") != nid) or "(none)"
    for k, r in enumerate(picked, 1):
        prompt = (f"THE RULE {r['id']}:  {r['text']}\n\n{_part_block(node, numbers)}\n\n"
                  f"THE OTHER PARTS (they do their own jobs):\n{sib}\n\n"
                  f"QUESTION: Does this part keep rule {r['id']}? First say in one line what the rule asks of THIS "
                  "part (by its purpose) and what the part's lines say about it. Then answer:\n"
                  "- break: a line of the part CONTRADICTS the rule (a different number, time or text), or the "
                  "part's own job needs the rule and NO line of the part covers it. Cite the line that contradicts "
                  "it, or nothing when it is left out.\n"
                  "- keep: the part's lines agree with the rule. Cite the line that keeps it. Extra details in the "
                  "part that the rule does not mention are NOT a break, as long as they do not contradict it. A rule "
                  "the part keeps by USING another part (see 'It uses from other parts') is kept: cite the line "
                  "that uses it.\n"
                  "- not mine: the rule is another part's job (see the other parts). Cite nothing.\n"
                  "Quote marks alone never make a break: 'abc', \"abc\" and abc are the same text.")  # (CR 86 B)
        out.append({"qid": f"K{k}", "kind": "keep", "purpose": f"micro {nid} K{k}", "prompt": prompt,
                    "form": micro_form(["keep", "break", "not mine"], line_ids),
                    "words": ["keep", "break", "not mine"], "fail_on": "break",
                    "cite_ids": line_ids, "cite_needed_for": "keep", "about": f"rule {r['id']}", "rule": r})
    all_rules = list(numbers.get("parent_rules") or [])
    if all_rules or line_ids:                     # (1.2.0) the WIDE question: every rule first, the part last
        prompt = (f"EVERY RULE OF THE PROGRAM (numbered):\n{RULES.show(all_rules) or '(the parent has no rules)'}"
                  f"\n\nTHE OTHER PARTS (they do their own jobs):\n{sib}\n\n{_part_block(node, numbers)}\n\n"
                  "QUESTION: Does any line of this part do something that NO rule of the program asks for - an extra "
                  "feature, behaviour, output, file, message or window? Ways of doing a job the rules do ask for "
                  "(method names, helper steps, test examples, how a value is worked out) are NOT additions, and "
                  "neither is a count, number or time that can be worked out from the rules (for example how many "
                  "lines a log has in all). Answer "
                  "yes (cite the part's line that adds it) or no (cite nothing).")
        out.append({"qid": "D1", "kind": "added", "purpose": f"micro {nid} D1", "prompt": prompt,
                    "form": micro_form(["yes", "no"], line_ids), "words": ["yes", "no"], "fail_on": "yes",
                    "cite_ids": line_ids, "cite_needed_for": "yes", "about": "added (the whole part)"})
    return out


def job_question(node: Dict[str, Any], rule: Dict[str, Any], siblings: List[Dict[str, Any]] = (),
                 k_qid: str = "K") -> Dict[str, Any]:
    """(1.3.0) WHOSE JOB? - asked after a keep question answered "break" with no line cited: every part of the
    program (this one and its siblings, in id order) with its purpose, what it provides and uses; the answer is
    one part's id. Never fails a part by itself; its answer decides whether the break stands (verdict by code)."""
    parts = [node] + [s for s in siblings if s.get("id") != node.get("id")]
    parts.sort(key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"[.]", str(n.get("id", "")).lstrip("N"))])
    listing = "\n".join(
        f"- {n.get('id', '')} {n.get('name', '')}: {n.get('purpose', '')}"
        f" (provides: {'; '.join((n.get('contract') or {}).get('provides') or []) or 'nothing'};"
        f" uses: {'; '.join((n.get('contract') or {}).get('needs') or []) or 'nothing'})" for n in parts)
    ids = [str(n.get("id", "")) for n in parts]
    prompt = (f"THE RULE {rule['id']}:  {rule['text']}\n\nTHE PARTS OF THE PROGRAM:\n{listing}\n\n"
              "QUESTION: Which ONE part's job is it to make this rule come true - the part that actually does it "
              "(shows it on the screen, works it out, waits for the time), not a part that only supplies a value "
              "to it? Answer with that part's id; cite nothing.")
    jq = "J" + k_qid[1:]
    return {"qid": jq, "kind": "job", "purpose": f"micro {node.get('id', '')} {jq}", "prompt": prompt,
            "form": micro_form(ids, []), "words": ids, "fail_on": None, "cite_ids": [], "cite_needed_for": "",
            "about": f"whose job is rule {rule['id']} (after {k_qid})"}


# ====================================================================================== the back-and-forth (1.4.0)
MAKER_SYSTEM = (
    "You are the MAKER of one part of a program on a software assembly line. A checker has found a problem in your "
    "part. Answer only in the JSON form you are given, in its order: FIRST one short line of reasoning (why), THEN "
    "your answer word, THEN the line you cite, THEN the new text. Answer fix when the checker is right: cite the ONE "
    "line of your part to change and give its complete corrected text. Answer dispute when the checker is wrong: say "
    "why in one line, cite the line of your part that already meets the rule, and leave the new text empty. Do not "
    "give way to be polite and do not dispute out of pride: compare numbers, times and texts exactly. Quote marks "
    "(' or \") only show where a text starts and ends; they are not part of the text. "
    # (CR 86 A)
    "The checker being sure is NOT a reason: check the rule yourself. Before you answer fix, copy into rule_words the "
    "exact words of the rule that your line breaks (code checks that those words are in a rule); if you cannot find "
    "such words, the checker is wrong: answer dispute.")
NEW_TEXT_MAX = 400
RULE_WORDS_MAX = 200      # (CR 86 A) the rule words the maker copies before a fix
RULE_WORDS_MIN = 8        # (CR 86 A) fewer characters than this is not a quote of a rule


def _plain(text: Any) -> str:
    """(CR 86 A) a text compared without case, quote marks, a leading rule number (R1.3) and extra spacing."""
    t = re.sub(r"[\"'\u2018\u2019\u201c\u201d`]", "", str(text or "")).lower()
    t = re.sub(r"^\s*r\d+(?:\.\d+)*\s*[:.\-]?\s*", "", t)
    return " ".join(t.split()).strip(" .,;:")


def quotes_a_rule(words: Any, rules: List[Dict[str, Any]]) -> bool:
    """(CR 86 A) True when the maker's rule_words are really words of one of the rules (code only)."""
    w = _plain(words)
    return len(w) >= RULE_WORDS_MIN and any(w in _plain(r["text"]) for r in rules or [])


def line_text(numbers: Dict[str, List[Dict[str, Any]]], line_id: str) -> str:
    for ln in part_lines(numbers):
        if ln["id"] == line_id:
            return ln["text"]
    return ""


def dispute_question(node: Dict[str, Any], numbers: Dict[str, List[Dict[str, Any]]], q: Dict[str, Any],
                     read: Dict[str, Any], round_no: int = 1) -> Dict[str, Any]:
    """The question to the MAKER about one failed question q (as made by questions()) and the checker's reading of
    it (read_answer: word, cite, why). The answer form: {why, answer: fix | dispute, cite: one of the part's lines,
    new_text}."""
    line_ids = [ln["id"] for ln in part_lines(numbers)]
    cited = read.get("cite") or ""
    cited_text = line_text(numbers, cited) if cited in line_ids else ""
    prompt = (f"{_part_block(node, numbers)}\n\n"
              f"THE CHECKER WAS ASKED ({q['kind']} question {q['qid']}, about {q['about']}):\n{q['prompt']}\n\n"
              f"THE CHECKER ANSWERED: {read.get('word', '')}"
              + (f", citing {cited}" + (f" ({cited_text})" if cited_text else "") if cited else "")
              + f"\nITS REASON: {read.get('why', '') or '(none given)'}\n\n"
              "QUESTION: Is the checker right? Check the rule yourself; the checker being sure is not a reason. "
              "Answer fix (copy into rule_words the exact words of the rule your line breaks, cite the one line of "
              "your part to change and give its complete new text) or dispute (cite the line of your part that "
              "already meets the rule; rule_words and new text may be empty)."
              + (" For this question a fix takes the extra feature OUT of the line; rule_words may be empty."
                 if q["kind"] == "added" else ""))
    # (CR 86 A) rule_words after why: the maker copies the rule's words BEFORE it commits to fix or dispute
    form = {"type": "object", "additionalProperties": False,
            "required": ["why", "rule_words", "answer", "cite", "new_text"],
            "properties": {"why": {"type": "string", "maxLength": WHY_MAX},
                           "rule_words": {"type": "string", "maxLength": RULE_WORDS_MAX},
                           "answer": {"type": "string", "enum": ["fix", "dispute"]},
                           "cite": {"type": "string", "enum": line_ids},
                           "new_text": {"type": "string", "maxLength": NEW_TEXT_MAX}}}
    return {"qid": f"M{round_no}.{q['qid']}", "kind": "maker", "purpose": f"maker {node.get('id', '')} {q['qid']} "
            f"round {round_no}", "prompt": prompt, "form": form, "line_ids": line_ids, "about": q["about"],
            "for_qid": q["qid"], "for_kind": q["kind"]}


def fix_text(text: Any, line_id: str) -> str:
    """(1.5.0) The maker's new text without the line's id repeated in front of it: "A3  x", "A3: x", "A3 - x" and
    "A3  A3  x" all give "x" for line A3. Only the cited line's own id is taken off."""
    out = str(text or "").strip()
    if line_id:
        out = re.sub(r"^(?:" + re.escape(line_id) + r"(?![0-9A-Za-z])[\s:.\-\u2013\u2014]*)+", "", out).strip()
    return out


def read_maker(mq: Dict[str, Any], answer: Any, numbers: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """The maker's answer judged by code: {usable, word, cite, why, new_text, problem}. A fix must give a new text
    that differs from the line's text; a dispute must cite a line (the form makes sure of that)."""
    from engine import schemas
    out = {"usable": False, "word": "", "cite": "", "why": "", "new_text": "", "problem": ""}
    problems = schemas.validate(answer, mq["form"])
    if problems:
        out["problem"] = "outside the form: " + "; ".join(problems[:3])
        return out
    out.update(word=answer["answer"], cite=answer["cite"], why=str(answer.get("why") or "").strip(),
               new_text=fix_text(answer.get("new_text"), answer["cite"]))
    if out["word"] == "fix":
        if not out["new_text"]:
            out["problem"] = "'fix' gives no new text"
            return out
        if " ".join(out["new_text"].split()) == " ".join(line_text(numbers, out["cite"]).split()):
            out["problem"] = f"'fix' gives the same text as {out['cite']}"
            return out
        # (CR 86 A) a fix of a value, keep or agree question must quote words of a rule; an "added" fix takes
        # something out, so it has no rule to quote
        out["rule_words"] = str(answer.get("rule_words") or "").strip()
        if mq.get("for_kind") != "added" and not quotes_a_rule(out["rule_words"], numbers.get("parent_rules")):
            out["problem"] = ("'fix' quotes no words of a rule (rule_words: "
                              + (repr(out["rule_words"][:80]) if out["rule_words"] else "empty") + ")")
            return out
    out["usable"] = True
    return out


def apply_fix(node: Dict[str, Any], line_id: str, new_text: str) -> Dict[str, Any]:
    """A copy of the node with one line (A<n> = acceptance item n, C<n> = constraint n) replaced. Code only."""
    out = json.loads(json.dumps(node))
    field = {"A": "acceptance", "C": "constraints"}.get(line_id[:1])
    if field is None or not line_id[1:].isdigit():
        raise ValueError(f"not a line of the part: {line_id}")
    k = int(line_id[1:]) - 1
    items = list(out.get(field) or [])
    if not 0 <= k < len(items):
        raise ValueError(f"not a line of the part: {line_id}")
    items[k] = new_text
    out[field] = items
    return out


def recheck_question(q: Dict[str, Any], read: Dict[str, Any], maker: Dict[str, Any],
                     numbers: Dict[str, List[Dict[str, Any]]], round_no: int = 1) -> Dict[str, Any]:
    """The same question q to the CHECKER again, with its own earlier answer and the maker's DISPUTE added.
    Same answer form; the verdict is read by read_answer() as before."""
    cited = maker.get("cite") or ""
    prompt = (f"{q['prompt']}\n\n"
              f"YOUR EARLIER ANSWER: {read.get('word', '')}"
              + (f", citing {read['cite']}" if read.get("cite") else "")
              + f" - {read.get('why', '') or '(no reason given)'}\n"
              f"THE MAKER DISPUTES IT: {maker.get('why', '')} (the maker cites {cited}: "
              f"{line_text(numbers, cited)})\n\n"
              "Check again, exactly. If the maker is right, change your answer. If the maker is wrong, keep your "
              "answer and say why. Do not give way only because the maker disagrees.")
    out = dict(q)
    out.update(qid=f"R{round_no}.{q['qid']}", prompt=prompt, purpose=f"recheck {q['purpose']} round {round_no}")
    return out


# ====================================================================================== reading the answers
def read_answer(q: Dict[str, Any], answer: Any) -> Dict[str, Any]:
    """One answer judged by code: {usable, word, cite, why, failed, problem}."""
    from engine import schemas
    out = {"usable": False, "word": "", "cite": "", "why": "", "failed": False, "problem": ""}
    problems = schemas.validate(answer, q["form"])
    if problems:
        out["problem"] = "outside the form: " + "; ".join(problems[:3])
        return out
    word, cite = answer["answer"], answer["cite"]
    out.update(word=word, cite=cite, why=str(answer.get("why") or "").strip())
    if q["cite_needed_for"] and word == q["cite_needed_for"] and cite not in q["cite_ids"]:
        out["problem"] = f"'{word}' must cite one of {', '.join(q['cite_ids']) or '(none shown)'}"
        return out
    out["usable"] = True
    out["failed"] = q["fail_on"] is not None and word == q["fail_on"]
    return out


def verdict(asked: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Step 3, by code, from every asked question ({q..., read}): {usable, verdict, why, failed: [qid]}."""
    bad = [a for a in asked if not a["read"]["usable"]]
    if bad:
        return {"usable": False, "verdict": None, "failed": [],
                "why": "; ".join(f"{a['qid']}: {a['read']['problem']}" for a in bad[:3])}
    failed = [a for a in asked if a["read"]["failed"]]
    if failed:
        return {"usable": True, "verdict": "FAIL", "failed": [a["qid"] for a in failed],
                "why": "; ".join(f"{a['qid']} ({a['about']}): {a['read']['word']}"
                                 + (f" {a['read']['cite']}" if a["read"]["cite"] else "")
                                 + (f" - {a['read']['why']}" if a["read"]["why"] else "") for a in failed)}
    return {"usable": True, "verdict": "PASS", "failed": [], "why": "" if asked else "no question was asked"}


# ====================================================================================== the run for one part
class MicroRefused(Exception):
    """A question that cannot be sent (PROMPT_TOO_LARGE) - the part's answer is then not usable (a cut-off)."""

    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message


def _only_quote_marks(rule: Dict[str, Any], rd: Dict[str, Any], numbers: Dict[str, List[Dict[str, Any]]]) -> bool:
    """(CR 86 B) True when a break's reason is about quote marks and the cited line already holds a quoted text of
    the rule (compared without quote marks, case and spacing): the line has the text, only the marks differ. A
    reason about anything else, or a line without any of the rule's texts, is left as it is. Code only."""
    if not re.search(r"quot", rd.get("why") or "", re.I) or not rd.get("cite"):
        return False
    texts = [str(a) for k, a, _ in values_of(rule.get("text", ""), skip_calls=False) if k == "text"]
    plain = lambda t: " ".join(re.sub(r"[\"'\u2018\u2019\u201c\u201d`]", " ", str(t)).lower().split())
    line = plain(line_text(numbers, rd["cite"]))
    return bool(line) and any(plain(t) and plain(t) in line for t in texts)


def micro_check(client, node: Dict[str, Any], numbers: Dict[str, List[Dict[str, Any]]],
                siblings: List[Dict[str, Any]] = (), on_call=None) -> Dict[str, Any]:
    """Steps 1-3 for one part. Every question is one call to the client (generate_json with the question's form).
    A PlannerError from the client is passed on (the caller decides: a machine stop, or a not usable answer).
    on_call(question, reply_info) is told after each call (for the trial's times and token counts).
    Returns {flags, picked, asked: [{qid, kind, about, purpose, answer, read}], usable, verdict, why, failed,
    calls, seconds}."""
    qs = questions(node, numbers, siblings)
    asked: List[Dict[str, Any]] = []
    seconds = 0.0
    for q in qs:
        alarm = prompt_size.check_prompt(MICRO_SYSTEM, q["prompt"], q["purpose"])
        if alarm.level == prompt_size.LEVEL_STOP:
            raise MicroRefused("PROMPT_TOO_LARGE", alarm.message)
        started = time.monotonic()
        answer = client.generate_json(MICRO_SYSTEM, q["prompt"], purpose=q["purpose"], form=q["form"])
        seconds += time.monotonic() - started
        if on_call is not None:
            on_call(q)
        entry = {"qid": q["qid"], "kind": q["kind"], "about": q["about"], "purpose": q["purpose"],
                 "answer": answer, "read": read_answer(q, answer)}
        asked.append(entry)
        rd = entry["read"]
        if q["kind"] == "keep" and rd["usable"] and rd["word"] == "break" and _only_quote_marks(q["rule"], rd, numbers):
            # (CR 86 B) the cited line has a quoted text of the rule, the reason is about quote marks: no break
            rd["failed"] = False
            rd["overruled"] = "only quote marks differ (code)"
            entry["about"] += " - break overruled: only quote marks differ"
        elif q["kind"] == "keep" and rd["usable"] and rd["word"] == "break":
            # (1.3.0) a break with no line cited = "left out": whose job is the rule? (one more short question)
            # (CR 86 B) asked after EVERY break, also one that cites a line (G6: a line about another part's time)
            jq = job_question(node, q["rule"], siblings, q["qid"])
            alarm = prompt_size.check_prompt(MICRO_SYSTEM, jq["prompt"], jq["purpose"])
            if alarm.level == prompt_size.LEVEL_STOP:
                raise MicroRefused("PROMPT_TOO_LARGE", alarm.message)
            started = time.monotonic()
            janswer = client.generate_json(MICRO_SYSTEM, jq["prompt"], purpose=jq["purpose"], form=jq["form"])
            seconds += time.monotonic() - started
            if on_call is not None:
                on_call(jq)
            jread = read_answer(jq, janswer)
            asked.append({"qid": jq["qid"], "kind": "job", "about": jq["about"], "purpose": jq["purpose"],
                          "answer": janswer, "read": jread})
            if jread["usable"] and jread["word"] != str(node.get("id", "")):
                rd["failed"] = False
                rd["overruled"] = f"the rule is {jread['word']}'s job ({jq['qid']})"
                entry["about"] += f" - break overruled: {jread['word']}'s job"
    v = verdict(asked)
    return {"flags": value_flags(numbers), "picked": RULES.ids(pick_rules(node, numbers)), "asked": asked,
            "calls": len(asked), "seconds": round(seconds, 2), **v}


# ====================================================================================== for the user
def _main(argv: List[str]) -> int:
    here = Path(__file__).resolve().parent.parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    if len(argv) != 1:
        print("Usage: python -m tree.values SET   (a checker test set in data\\checker_tests\\, e.g. b3_known_faults)")
        return 2
    import checker_trial as CT
    try:
        test_set = CT.load_set(CT.set_path(argv[0]))
    except CT.TrialError as e:
        print(f"[STOP] {e}")
        return 1
    print(f"tree/values.py {VALUES_VERSION}: {test_set['name']} - nothing is sent to any model\n")
    total = 0
    for p in test_set["pieces"]:
        numbers = CT.numbers_for(test_set, p)
        node = CT.full_node(p["node"])
        qs = questions(node, numbers, CT.siblings(test_set, p))
        total += len(qs)
        flags = value_flags(numbers)
        print(f"{p['id']} ({p['expect']}) {node.get('name', '')}: {len(qs)} questions; values not in the rules: "
              + (", ".join(f"{f['line']} {f['value']}" for f in flags) or "none")
              + f"; rules picked: {', '.join(RULES.ids(pick_rules(node, numbers))) or 'none'}")
        for q in qs:
            print(f"   {q['qid']:<4} {q['kind']:<6} {q['about']}")
    print(f"\n{total} questions for {len(test_set['pieces'])} parts (one repeat).")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))

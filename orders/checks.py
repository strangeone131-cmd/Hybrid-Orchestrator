r"""orders/checks.py - part of work_order.py: the checks of a work order (stops) and its warnings.

VERSION 1.0.1  (2026-11-29, CR 18; 1.0.0 2026-11-28: split out of work_order.py 1.4.4 word for word)

CHANGELOG
---------
1.0.1  2026-11-29  CR 18, CLEARER MESSAGE ONLY (no change to what is accepted or refused): an edge case with an empty
                   result now says how an empty text is written ("result": "\"\"", the two quotes are part of it).
                   The local planner wrote "result": "" twice on 2026-11-29 01:38-01:44 and stopped with the old,
                   unhelpful message ("an empty text"). The duplicate "an empty text" line for an empty edge-case
                   input or result is no longer added (the edge-case message above already names it).
1.0.0  2026-11-28  split out of work_order.py 1.4.4 word for word; no behaviour change.
"""

import re
import sys
import json
from typing import Any, Dict, List, Optional, Tuple

from orders.basics import MIN_TESTS_TESTABLE, MAX_RULE_CHARS, MAX_PROMPT_CHARS, REPEAT_LIMIT, WorkOrderError, steps_text, _shape, repeated_texts, vague_phrases_in, _field_type_and_name  # noqa: F401
from packs import get_pack  # noqa: F401
from orders.outline import event_owner, outline_class  # noqa: F401
from orders.prompt import render_prompt  # noqa: F401


def _known_names(wo: Dict[str, Any], pack) -> set:
    names = {wo["class_name"]}
    for m in wo["members"]:
        names.add(pack.member_name(m["signature"]))
        names.update(pack.parameter_names(m["signature"]))
    for s in wo["private_state"]:
        names.add(pack.member_name(s["declaration"]))
    for u in wo["uses"]:
        names.add(u["class"])
        names.update(u["members"])
    if wo.get("base_type"):
        names.add(wo["base_type"].split(".")[-1])
    return {n for n in names if n}

def _is_concrete(text: str, known: set) -> bool:
    """Layer 3 structural check: a rule must name a member, a value or a known name."""
    t = str(text)
    if re.search(r"\d|\"|'|\btrue\b|\bfalse\b|\bnull\b", t, re.IGNORECASE):
        return True
    if re.search(r"\b[A-Za-z_]\w*\.[A-Za-z_]\w*", t) or re.search(r"\b[A-Za-z_]\w*\s*\(", t):
        return True
    words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", t))
    if words & known:
        return True
    if re.search(r"\[[A-Za-z_]\w*\]", t):                                     # an attribute such as [STAThread]
        return True
    return bool(re.search(r"\b[a-z]+[A-Z]\w*|\b\w*[A-Z]\w*[A-Z]\w*", t))       # camelCase / PascalCase name

def check_work_order(wo: Dict[str, Any], outline: Dict[str, Any]) -> List[str]:
    """Every problem a reader who knows nothing else would trip over, found by code. [] = the form is complete."""
    pack = get_pack(wo.get("language"))
    p: List[str] = []
    name = wo["class_name"]
    if wo.get("_form_class_name") != name:
        p.append(f"class_name must be '{name}' (got '{wo.get('_form_class_name')}').")

    # ---- members: locked to the approved outline ----------------------------------------------------
    sigs = [m["signature"] for m in wo["members"]]
    want = [pack.normalize(s) for s in wo["outline_members"]]
    got = [pack.normalize(s) for s in sigs]
    for s in want:
        if s not in got:
            p.append(f"member '{s}' from the approved outline is missing (the members are fixed by the outline).")
    for s in got:
        if s and s not in want:
            p.append(f"member '{s}' is not in the approved outline; use exactly the outline's members "
                     f"({'; '.join(want) or 'none'}).")
    if len(set(got)) != len(got):
        p.append("a member is listed twice.")
    for m in wo["members"]:
        sig = m["signature"]
        p += pack.signature_problems(sig, name)
        if not m["rules"]:
            p.append(f"'{sig}': give at least one rule (what it does / returns, with exact values).")
        kind = pack.member_kind(sig, name)
        if kind == "method" and pack.parameter_names(sig) and not m["edge_cases"]:
            p.append(f"'{sig}': give edge cases as input -> exact result (first, last, beyond the last, zero, "
                     "negative, null where it makes sense).")
        for e in m["edge_cases"]:
            if e["input"] and not e["result"]:      # (1.0.1) say how an empty text is written
                p.append(f"'{sig}': every edge case needs both an input and an exact result. The edge case "
                         f"'{e['input']}' has an empty result: if the method returns an empty text, write it as two "
                         'double quotes inside the value, "result": "\\"\\"" (the quotes are part of it); '
                         "otherwise give the exact value (a number, true/false, null or an exception type).")
            elif not e["input"] or not e["result"]:
                p.append(f"'{sig}': every edge case needs both an input and an exact result.")

    # ---- texts: vague phrases and concreteness -------------------------------------------------------
    known = _known_names(wo, pack)
    texts: List[Tuple[str, str, bool]] = []          # (where, text, must be concrete)
    for m in wo["members"]:
        texts += [(f"rule of '{m['signature']}'", r, True) for r in m["rules"]]
        for e in m["edge_cases"]:
            texts += [(f"edge case of '{m['signature']}'", e["input"], False),
                      (f"edge case of '{m['signature']}'", e["result"], True)]
    for s in wo["private_state"]:
        texts.append((f"private state '{s['declaration']}'", s["meaning"], False))
    for n, h in enumerate(wo["handlers"], start=1):
        texts.append((f"handler {n} trigger", h["trigger"], False))
        texts += [(f"handler {n} ('{h['trigger']}')", a, True) for a in h["actions"]]
    texts += [("extra prohibition", x, False) for x in wo["extra_prohibitions"]]
    for where, text, concrete in texts:
        if not text:
            if not where.startswith("edge case"):    # (1.0.1) an empty edge case is already reported above
                p.append(f"{where}: an empty text.")
            continue
        vague = vague_phrases_in(text)
        if vague:
            p.append(f"{where}: vague wording {vague!r} in \"{text}\"; say exactly what happens, with values.")
        elif concrete and not _is_concrete(text, known):
            if where.startswith("edge case"):
                p.append(f"{where}: the result {text} names no member, value or class. If it is a text, write it in "
                         f"double quotes, exactly as returned (\"{text}\"); otherwise a number, true/false, null or an "
                         "exception type.")
            else:
                p.append(f"{where}: \"{text}\" names no member, value or class; say exactly what, with values.")
        if "```" in text:
            p.append(f"{where}: no code blocks; plain text only.")
    for x in wo["extra_prohibitions"]:
        if re.search(rf"\b(rewrite|redefine|write)\b.*\b{re.escape(name)}\b", x, re.IGNORECASE):
            p.append(f"extra prohibition \"{x}\" tells {name} not to write itself.")

    # ---- base type and private state ------------------------------------------------------------------
    if wo["role"] == "window" and wo["app_kind"] == "winforms":
        if not re.search(r"(^|\.)Form$", wo["base_type"]):
            p.append(f"{name} is the window of a winforms program: base_type must be System.Windows.Forms.Form.")
        for m in wo["members"]:
            if pack.member_kind(m["signature"], name) != "constructor":
                continue
            for r in m["rules"]:
                if pack.constructor_starts_timer(r):
                    p.append(f"rule of '{m['signature']}': \"{r}\" starts the timer in the constructor. The constructor "
                             "only creates and sets up the timer; start it when the window is first shown (a handler "
                             "for the Shown event).")
    if wo["base_type"] and not re.match(r"^[A-Za-z_][A-Za-z0-9_.]*(<[^>]+>)?$", wo["base_type"]):
        p.append(f"base_type '{wo['base_type']}' is not a valid type name.")
    for s in wo["private_state"]:
        if not s["declaration"].startswith("private "):
            p.append(f"private state '{s['declaration']}' must start with 'private' (public members are fixed).")
        if not s["meaning"]:
            p.append(f"private state '{s['declaration']}': say what it holds and its starting value.")
    p += controls_problems(wo, pack)

    # ---- handlers: rules per trigger; together they produce the timeline ----------------------------
    timeline = [t for t in outline.get("timeline", []) if isinstance(t, dict)]
    owner = event_owner(outline)
    if wo["event_owner"]:
        if not wo["handlers"]:
            p.append(f"handlers: {name} carries the timeline: describe what it does per trigger (e.g. 'the window is "
                     "first shown', 'each tick of the timer'), with the timeline steps each trigger produces.")
        produced: Dict[int, int] = {}
        for n, h in enumerate(wo["handlers"], start=1):
            where = f"handler {n} ('{h['trigger'] or '?'}')"
            p += [f"{where}: {x}" for x in h.get("_step_problems", [])]
            if not h["trigger"]:
                p.append(f"handler {n}: say what triggers it (e.g. the window is first shown, each timer tick).")
            if not h["actions"]:
                p.append(f"{where}: list what the class does then.")
            if not h["timeline_steps"]:
                p.append(f"{where}: give the timeline steps it produces (e.g. [\"3-12\"]).")
            for st in h["timeline_steps"]:
                if not 1 <= st <= len(timeline):
                    p.append(f"{where}: timeline step {st} does not exist (the timeline has steps 1-{len(timeline)}).")
                elif st in produced:
                    p.append(f"timeline step {st} is produced by handler {produced[st]} AND handler {n}; each step "
                             "by exactly one handler.")
                else:
                    produced[st] = n
            logs = [timeline[st - 1].get("console_log") for st in h["timeline_steps"]
                    if 1 <= st <= len(timeline) and str(timeline[st - 1].get("console_log", "")).strip()]
            if logs and not any(re.search(r"console", a, re.IGNORECASE) for a in h["actions"]):
                p.append(f"{where}: its timeline steps write console lines ({logs[0]!r} ...): say in the actions how "
                         "each line is written (e.g. Console.WriteLine(logic.GetLineLogText(linesShown))).")
        missing = [st for st in range(1, len(timeline) + 1) if st not in produced]
        if missing:
            p.append(f"timeline step(s) {steps_text(missing)} are produced by no handler; every step must be produced "
                     "by exactly one handler.")
    elif wo["handlers"]:
        p.append(f"handlers must be empty for {name}: the timeline is carried by {owner or 'another class'}.")

    # ---- repetition: a repeated behaviour is ONE rule ------------------------------------------------
    for m in wo["members"]:
        for shape in repeated_texts(m["rules"]):
            p.append(f"'{m['signature']}': the same rule is written {REPEAT_LIMIT}+ times with only the numbers changed "
                     f"(\"{shape}\"); state it once as a general rule.")
    for n, h in enumerate(wo["handlers"], start=1):
        for shape in repeated_texts(h["actions"]):
            p.append(f"handler {n}: the same action is written {REPEAT_LIMIT}+ times with only the numbers changed "
                     f"(\"{shape}\"); state it once with the changing value (e.g. linesShown).")
    shapes: Dict[str, int] = {}
    for n, h in enumerate(wo["handlers"], start=1):
        key = _shape(h["trigger"] + " | " + " | ".join(h["actions"]))
        if key in shapes:
            p.append(f"handlers {shapes[key]} and {n} are the same rule with different numbers; make them ONE handler "
                     "that covers both sets of timeline steps.")
        else:
            shapes[key] = n

    # ---- uses: only dependencies, only their members ---------------------------------------------------
    for u in wo["uses"]:
        if u["class"] not in wo["depends_on"]:
            p.append(f"uses '{u['class']}', which is not one of its dependencies in the approved outline "
                     f"({', '.join(wo['depends_on']) or 'none'}).")
            continue
        # (1.4.4) a dependency whose members this class does not call: a WARNING (warnings_for), not a stop
        oc = outline_class(outline, u["class"]) or {}
        have = {pack.member_name(s) for s in (oc.get("public_members") or [])}
        have.add(u["class"])                                # its constructor
        for mem in u["members"]:
            mname = re.sub(r"\(.*$", "", mem).strip()
            if mname not in have:
                p.append(f"uses '{u['class']}.{mem}', but {u['class']} has no such member in the approved outline "
                         f"({', '.join(sorted(have))}).")
    for d in wo["depends_on"]:
        if d not in [u["class"] for u in wo["uses"]]:
            p.append(f"'{d}' is a dependency in the approved outline: list it under uses with the members called.")

    # ---- tests -----------------------------------------------------------------------------------------
    tests = wo["test_cases"]
    if wo["testable"]:
        if len(tests) < MIN_TESTS_TESTABLE:
            p.append(f"{name} is testable: give at least {MIN_TESTS_TESTABLE} test cases (got {len(tests)}).")
        else:
            try:
                pack.make_test_file(name, wo["namespace"], tests)
            except Exception as e:
                p.append(f"test_cases cannot be turned into a test file: {e}")
            tnames = [str(t.get("name", "")).strip().lower() for t in tests if isinstance(t, dict)]
            if len(set(tnames)) != len(tnames):
                p.append("test case names must all differ.")
            methods = [pack.member_name(s) for s in sigs if pack.member_kind(s, name) == "method"]
            tested = {str(t.get("method", "")) for t in tests if isinstance(t, dict)}
            untested = [m for m in methods if m not in tested]
            if untested:
                p.append(f"public method(s) without a test: {', '.join(untested)}.")
            wrong = sorted(m for m in tested if m and m not in methods)
            if wrong:
                p.append(f"test case(s) call {', '.join(wrong)}, which is not a method of {name} (properties and "
                         "constructors cannot be tested; tests can only call methods).")
    elif tests:
        p.append(f"{name} is not testable: test_cases must be an empty list.")

    # (1.4.3) the length of a rule and of the whole prompt are WARNINGS (warnings_for), not stops: they are
    # checks on wording. The real size limit is Pinky's own check of the complete request.
    return p

def warnings_for(wo: Dict[str, Any]) -> List[str]:
    """(1.4.3) Things worth a look that do NOT stop the ingestion: a very long rule or action, a long prompt.
    Shown on screen as WARNING lines and listed in the work order's .md file."""
    w: List[str] = []
    texts = [(f"rule of '{m['signature']}'", r) for m in wo.get("members", []) for r in m.get("rules", [])]
    for n, h in enumerate(wo.get("handlers", []), start=1):
        texts += [(f"handler {n} ('{h['trigger']}')", a) for a in h.get("actions", [])]
    for u in wo.get("uses", []):
        if not u.get("members"):
            w.append(f"uses '{u['class']}' but calls none of its members (it is a dependency in the outline; e.g. "
                     "another class it creates uses it).")
    for where, text in texts:
        if len(text) > MAX_RULE_CHARS:
            w.append(f"{where}: one action of {len(text)} characters (over {MAX_RULE_CHARS}); a long line is harder "
                     "for the code model to follow.")
    try:
        size = len(render_prompt(wo))
    except WorkOrderError:
        return w
    if size > MAX_PROMPT_CHARS:
        w.append(f"the prompt is {size} characters (over {MAX_PROMPT_CHARS}); Pinky's own size check decides whether "
                 "the whole request fits.")
    return w

def controls_problems(wo: Dict[str, Any], pack) -> List[str]:
    """(1.3.0) The window's CONTROLS AND POSITIONS (structure only: names, types, x/y, a size, the link to the
    private fields). Checked for the window class of a winforms program; any other class must have none."""
    p: List[str] = []
    controls = wo.get("controls") or []
    name = wo["class_name"]
    window = wo.get("role") == "window" and wo.get("app_kind") == "winforms"
    if not window:
        if controls:
            p.append(f"controls: only the window class of a winforms program places controls; {name} must have [].")
        return p
    types = getattr(pack, "CONTROL_TYPES", ())
    fields = {}
    for s in wo["private_state"]:
        t, n = _field_type_and_name(s["declaration"])
        fields[n] = t
    if any(t == "Timer" for t in fields.values()) and not any(t == "Stopwatch" for t in fields.values()):
        p.append("private_state has a timer but no clock: add 'private System.Diagnostics.Stopwatch clock' (started when "
                 "the window is first shown); the timer only looks at the clock.")
    if not controls:
        p.append(f"controls: list every control of {name} with its position and size (the window must say where "
                 "everything goes).")
    seen = set()
    for i, c in enumerate(controls, start=1):
        where = f"control {i} ('{c['name'] or '?'}')"
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)(\[n\])?$", c["name"])
        if not m:
            p.append(f"{where}: the name must be the field's name (e.g. promptLabel), or name[n] for controls created "
                     "while the program runs (one per line, item ...).")
        elif c["name"] in seen:
            p.append(f"{where}: the name is listed twice.")
        seen.add(c["name"])
        repeated = bool(m and m.group(2))
        if c["type"] not in types:
            p.append(f"{where}: type '{c['type']}' is not a known control (one of: {', '.join(types)}).")
        pos = c["position"]
        if not (re.search(r"\bx\s*=\s*[^,;]*\d", pos) and re.search(r"\by\s*=\s*[^,;]*\d", pos)):
            p.append(f"{where}: position must give x and y in pixels, e.g. \"x = 10, y = 80\""
                     + (" (with n for the repeated control, e.g. \"x = 10, y = 10 + 25 * n\")" if repeated else "") + ".")
        elif repeated and not re.search(r"\bn\b", pos):
            p.append(f"{where}: a control created while running needs its position in terms of n, "
                     "e.g. \"x = 10, y = 10 + 25 * n\".")
        if not (re.search(r"auto\s*size", c["size"], re.IGNORECASE) or re.search(r"\d+\s*x\s*\d+", c["size"])):
            p.append(f"{where}: size must be \"AutoSize\" or width x height in pixels, e.g. \"200 x 23\".")
        if m and not repeated:
            if c["name"] not in fields:
                p.append(f"{where}: there is no private field '{c['name']}'; declare it under private_state "
                         f"(e.g. 'private System.Windows.Forms.{c['type'] or 'Label'} {c['name']}').")
            elif fields[c["name"]] and c["type"] and fields[c["name"]] != c["type"]:
                p.append(f"{where}: the field '{c['name']}' is a {fields[c['name']]}, not a {c['type']}.")
    for n, t in fields.items():
        if t in types and n not in seen:
            p.append(f"private field '{n}' is a {t}: list it under controls with its position and size.")
    return p

r"""stepwise_branch_trial.py - the LEVEL 2 TEST done STEP BY STEP: the writer model makes one small decision per call,
and code does the bookkeeping and puts the chapter's branches together (the user's "do while", 2026-12-17).

VERSION 1.6.0  (2026-12-19, CR 174)

Why
  On the frozen test (chapter_to_branches_low_letters_v4) one call writes a whole chapter's branches, and the
  failures seen were bookkeeping across the whole answer: a branch uses a sibling's item but the sibling does not
  list it under provides (B3), and values lost when the model retypes a requirement into a branch's job (B4). Here
  the model only DECIDES; code writes everything that can be written without a decision:
    - the provides of a branch that another branch of the chapter uses (B3 cannot fail);
    - the requirement texts (appended to each branch's job), the acceptance checks and the open point, copied word
      for word from level 1 (the model never retypes a value, so B4 and B7 cannot lose one);
    - every requirement and every acceptance check goes to at least one branch, every linked chapter gets a link
      (B1, B2 cannot fail).

The steps per chapter (each call: the same system text and the same design-document block first - so llama.cpp can
reuse its prompt cache - and the one decision LAST, where small models look most):
    1. PLAN        one call: the branch names and a one-sentence job each (or questions: then the run stops).
    2. ASSIGN      one call per requirement: which branch(es) build it (chosen from the plan's names only).
                   A branch that receives no requirement is dropped (recorded).
       PARTS       (tests with a "parts" text, stepwise_v6 on) one call per requirement that got two or more branches:
                   each branch copies the words of the requirement it builds. CODE decides (check_parts): the words
                   must be the requirement's own, no word may belong to two branches, and together they hold the whole
                   requirement; a branch that takes no words does not build it. Refused = sent back, as every step.
    3. CHECKS      one call per check of the chapter's Acceptance line (split by code at "; "; a lead-in before the
                   first ": " stays with every check): which branch's test decides it.
    4. OPEN POINT  when the chapter has one: one call - which branch holds it.
    5. LINKS       one call per other chapter that level 1 links this chapter to: which branch uses something from
                   it or provides something to it, and what (the form offers only level 1's directions for the pair).
    6. BRANCH      one call per branch: what it uses from a sibling, a Shared number or a chapter on this chapter's
                   Uses line (code allows only those), and leaf or split. A use that closes a circle (the sibling
                   already needs this branch, directly or through others) is refused and sent back.
  Code then assembles the answer in the frozen test's answer form and runs branch_trial's own code checks (B1-B3)
  on it, so the result is comparable with the one-call runs. Every reply of every step is checked by code first; a
  refused reply goes back with its problems named (as the real planner and branch_repair_trial do), up to --repairs
  times per step; then the run fails at that step.

The step texts come from the test file's "steps" (data\level_tests\chapter_to_branches_low_letters_stepwise_v1.json,
then _v2, _v3 and _v4, the default test); on a one-call test without "steps" (such as v4) the program's built-in texts are used - the same
texts as 1.0.0's.

Usage (from C:\AI\Orchestrator\code):
    python stepwise_branch_trial.py --writer PROFILE --chapter C4 --show-prompt     the texts of each step; sends nothing
    python stepwise_branch_trial.py --writer qwen4-llama-... --chapter C4 --runs 3 --setting think=true
                                    --setting think_budget=1024 --setting temperature=0.1
Results: data\level_tests\results\<test>_<profile>_stepwise_<stamp>.json / .md / _prompts.jsonl

CHANGELOG
---------
1.6.0  2026-12-19  (CR 174, backlog A49 and A50) NEW step PARTS: a requirement given to two or more branches is cut into
                   word-for-word pieces, one owner per word, checked by code (the double build of RunClock / RunOrder in
                   both chains of 2026-12-18); a branch's job and step 6 name its piece; decisions.parts keeps them.
                   Step 6 refuses a use that closes a circle. Tests without a "parts" text (v1-v5) have no PARTS step.
1.5.0  2026-12-17  (CR 160, from the 10:56 run: with only "uses" allowed but the text still offering both, C2's links
                   step ran away - 34,000-character lists cut off at the token limit, 1 run lost, 2 repaired) the
                   links text states level 1's direction for the pair ("...TAKE things from C3 and give it nothing, so
                   every link is uses"); the form caps a links answer at 6; default test stepwise_v4.
1.4.0  2026-12-17  (CR 157, from the content read of the v3 runs) the links step's form offers only the directions level 1
                   gives that chapter pair: "uses" toward a chapter on the Uses line, "provides" toward one on the
                   Provides line (1.3.0 offered both and required a link, so C2 - which provides nothing - wrote
                   "provides: nothing to C3"). Code only: the step texts are unchanged.
1.3.0  2026-12-17  (CR 156, from the second cold run, of stepwise_v2) step 6 may name only the chapters on this chapter's
                   own Uses line (1.2.0 allowed any other chapter: a C1 branch could "use" C2); a step-6 use from a
                   Shared number whose "what" equals a step-5 chapter link's is pointed at that chapter; default test
                   stepwise_v3.
1.2.0  2026-12-17  (CR 155, from the cold run of stepwise_v1) code appends the covered requirements' texts, word for word,
                   to every branch's job (1.1.0 copied them only into a branch with no check: B4 could fail); step 6
                   shows the chapter links already decided and may name another chapter ("a value that another
                   chapter provides is used from that chapter"), so w and h no longer land on a Shared number; the
                   built-in texts are stepwise_v2's; default test stepwise_v2.
1.1.0  2026-12-17  (CR 154) the step texts from the test file's "steps"; default test chapter_to_branches_low_letters_stepwise_v1;
                   the result records where the texts came from.
1.0.0  2026-12-17  new (CR 153).
"""

import re
import sys
import json
import time
import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import branch_trial as BT                               # noqa: E402
from engine import schemas                              # noqa: E402
from local_planner_client import PlannerError, _strip_fences   # noqa: E402
from tree.planner import MACHINE_KINDS                  # noqa: E402
import conductor_config as cfg                          # noqa: E402

TRIAL_VERSION = "1.6.0"
REPAIR_HEAD = "YOUR LAST ANSWER WAS REFUSED. Fix exactly these problems:"
MAX_REPAIRS = max(0, int(cfg.TREE_RETRY_CAP) - 1)
DEFAULT_REPAIRS = min(2, MAX_REPAIRS)
FIELDS = ("Uses:", "Open for the developer:", "Must still hold:", "Acceptance:")

# ====================================================================================== the step texts
T_PLAN = """YOUR JOB IN THIS STEP: name the BRANCHES of chapter {chapter}. A branch is one part of the program with one clear
job, roughly one class. A small chapter may need only one or two branches. Give each branch a short name without
spaces (for example ReportWriter) and its job in one sentence. Do not split further: no methods or smaller parts as
branches. Later steps decide which requirements each branch builds and how the branches link; here give ONLY the
names and jobs.
Ask a question only if the chapter cannot be built as it is written; then give questions and no branches."""

T_ASSIGN = """THE BRANCHES OF CHAPTER {chapter}:
{branch_list}

YOUR JOB IN THIS STEP: ONE decision. Which branch builds this requirement?
{req}
Pick the branch whose job it belongs to. Pick more than one branch only when each builds a part of it."""

T_CHECK = """THE BRANCHES OF CHAPTER {chapter} (with the requirements each builds):
{branch_list}

YOUR JOB IN THIS STEP: ONE decision. The chapter's Acceptance line holds the checks that show the chapter is done.
Which branch's test decides this check?
CHECK: {check}
Pick the branch that builds what the check looks at. Pick more than one branch only when each tests a part of it."""

T_OPEN = """THE BRANCHES OF CHAPTER {chapter} (with the requirements each builds):
{branch_list}

YOUR JOB IN THIS STEP: ONE decision. The chapter leaves one point open for the developer:
{open_point}
Which ONE branch holds this open point (the branch whose work it decides)? Do not decide the point itself."""

T_LINK = """THE BRANCHES OF CHAPTER {chapter} (with the requirements each builds):
{branch_list}

THE CHAPTER'S LINKS TO OTHER CHAPTERS (from the document):
{uses_line}

YOUR JOB IN THIS STEP: the links between chapter {chapter} and chapter {other} only. {directions}
List each link: the branch of chapter {chapter}, its "kind", and "what" (the thing itself, in the document's words).
Give at least one link and at most 6; only what the document says."""

T_BRANCH = """THE BRANCHES OF CHAPTER {chapter} (with the requirements each builds):
{branch_list}

THE LINKS TO OTHER CHAPTERS ALREADY DECIDED:
{chapter_links}

BRANCH {name}: {job}
It builds:
{reqs}{open_line}

YOUR JOB IN THIS STEP: two decisions for branch {name}.
1. "uses": what branch {name} takes from ANOTHER BRANCH of this chapter, from a Shared number (S.1, S.2 ...) or from
   a chapter named on this chapter's Uses line ({source_chapters}). Each entry has "what" (the thing itself) and "where" (ONE place). Take a thing from
   the place the document says makes it: a value that another chapter provides is used from that chapter, not from
   Shared. List a Shared number only when the branch relies on it. A link already decided above need not be
   repeated. Leave "uses" empty when the branch takes nothing.
2. "size": "leaf" if one class can be written and tested from its job and requirements as they are; "split" if it
   still holds more than one job, or an open point that needs design work (choosing a single value is not design
   work)."""


BUILT_IN = {"plan": T_PLAN, "assign": T_ASSIGN, "check": T_CHECK, "open_point": T_OPEN, "links": T_LINK,
            "branch": T_BRANCH, "repair_head": REPAIR_HEAD}


def step_text(test: Dict[str, Any], key: str) -> str:
    """The step text from the test file's "steps" (a step-by-step test), else this program's built-in text (1.0.0's,
    used for runs on a one-call test such as v4)."""
    steps = test.get("steps")
    if isinstance(steps, dict):
        if not isinstance(steps.get(key), str) or not steps[key].strip():
            raise BT.TrialError(f"The test file's 'steps' lacks the text {key!r}.")
        return steps[key]
    return BUILT_IN[key]


# ====================================================================================== level 1, read by code
def chapter_fields(test: Dict[str, Any], chapter: str) -> Dict[str, str]:
    """The chapter's closing lines (Uses/Provides, Open for the developer, Must still hold, Acceptance), as text."""
    text = BT.strip_tags(test["_sections"][chapter])
    fields: Dict[str, str] = {}
    cur = None
    for line in text.split("\n"):
        s = line.strip()
        starts = [f for f in FIELDS if s.startswith(f)]
        if starts:
            cur = starts[0]
            fields[cur] = s
            # "Open for the developer: ... Must still hold: ..." may share one line
            if cur == "Open for the developer:" and "Must still hold:" in s:
                a, b = s.split("Must still hold:", 1)
                fields[cur], fields["Must still hold:"] = a.strip(), ("Must still hold:" + b).strip()
                cur = "Must still hold:"
        elif cur and s and not BT._REQ.match(s) and not s.startswith("##"):
            fields[cur] += " " + s
        elif not s:
            cur = None
    return fields


def source_chapters(test: Dict[str, Any], chapter: str) -> List[str]:
    """The other chapters named on the chapter's Uses line, before 'Provides:' (the only chapters it may take from)."""
    line = chapter_fields(test, chapter).get("Uses:", "").split("Provides:")[0]
    ids = [c for c in test["level1"]["chapter_ids"] if c != chapter]
    return [c for c in dict.fromkeys(re.findall(r"\bC\d+\b", line)) if c in ids]


def target_chapters(test: Dict[str, Any], chapter: str) -> List[str]:
    """The other chapters named on the chapter's Provides line (the only chapters it may give to)."""
    line = chapter_fields(test, chapter).get("Uses:", "")
    line = line.split("Provides:", 1)[1] if "Provides:" in line else ""
    ids = [c for c in test["level1"]["chapter_ids"] if c != chapter]
    return [c for c in dict.fromkeys(re.findall(r"\bC\d+\b", line)) if c in ids]


def link_kinds(test: Dict[str, Any], chapter: str, other: str) -> List[str]:
    """The directions level 1 gives the link with another chapter: 'uses' if it is on the Uses line, 'provides' if on
    the Provides line (both if level 1 names it on neither, which the test's chapter_links should not allow)."""
    k = (["uses"] if other in source_chapters(test, chapter) else []) + \
        (["provides"] if other in target_chapters(test, chapter) else [])
    return k or ["uses", "provides"]


def acceptance_checks(test: Dict[str, Any], chapter: str) -> List[str]:
    """The Acceptance line split into checks at '; '; a lead-in before the first ': ' stays with every check."""
    line = chapter_fields(test, chapter).get("Acceptance:", "")
    body = line[len("Acceptance:"):].strip().rstrip(".")
    lead = ""
    if ": " in body:
        lead, body = body.split(": ", 1)
        lead = lead.strip() + ": "
    parts = [p.strip() for p in re.split(r";\s+", body) if p.strip()]
    return [lead + p for p in parts]


def open_point(test: Dict[str, Any], chapter: str) -> str:
    f = chapter_fields(test, chapter)
    o = f.get("Open for the developer:", "")
    if not o:
        return ""
    return (o + (" " + f["Must still hold:"] if f.get("Must still hold:") else "")).strip()


# ====================================================================================== the forms
def _names_form(names: List[str], one: bool = False) -> Dict[str, Any]:
    item = {"type": "string", "enum": list(names)}
    return item if one else {"type": "array", "minItems": 1, "items": item}


def form_plan() -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": ["branches", "questions"], "properties": {
        "branches": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                     "required": ["name", "job"], "properties": {"name": {"type": "string", "minLength": 1},
                                                                 "job": {"type": "string", "minLength": 1}}}},
        "questions": {"type": "array", "items": {"type": "string", "minLength": 1}}}, "title": "plan"}


def form_pick(names: List[str], one: bool = False) -> Dict[str, Any]:
    key = "branch" if one else "branches"
    return {"type": "object", "additionalProperties": False, "required": [key],
            "properties": {key: _names_form(names, one)}, "title": "pick"}


MAX_LINKS = 6


def directions_text(chapter: str, other: str, kinds: List[str]) -> str:
    if kinds == ["uses"]:
        return (f'The document has chapter {chapter} TAKE things from {other} and give it nothing, so every link is '
                f'"uses" (the branch takes the thing from {other}).')
    if kinds == ["provides"]:
        return (f'The document has chapter {chapter} GIVE things to {other} and take nothing from it, so every link is '
                f'"provides" (the branch gives the thing to {other}).')
    return (f'A link is "uses" (the branch takes the thing from {other}) or "provides" (the branch gives the thing '
            f'to {other}).')


def form_links(names: List[str], kinds: List[str] = ("uses", "provides")) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": ["links"], "title": "links", "properties": {
        "links": {"type": "array", "minItems": 1, "maxItems": MAX_LINKS, "items": {"type": "object", "additionalProperties": False,
                  "required": ["branch", "kind", "what"], "properties": {
                      "branch": _names_form(names, True), "kind": {"type": "string", "enum": list(kinds)},
                      "what": {"type": "string", "minLength": 1}}}}}}


def form_branch(siblings: List[str], shared: List[str], others: List[str] = ()) -> Dict[str, Any]:
    where = {"type": "string", "enum": list(siblings) + list(shared) + list(others)}
    return {"type": "object", "additionalProperties": False, "required": ["uses", "size"], "title": "branch",
            "properties": {"uses": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                    "required": ["what", "where"], "properties": {
                                        "what": {"type": "string", "minLength": 1}, "where": where}}},
                           "size": {"type": "string", "enum": ["leaf", "split"]}}}


MAX_PIECES = 6


def form_parts(picked: List[str]) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": ["parts"], "title": "parts", "properties": {
        "parts": {"type": "array", "minItems": len(picked), "maxItems": len(picked), "items": {
            "type": "object", "additionalProperties": False, "required": ["branch", "words"], "properties": {
                "branch": _names_form(picked, True),
                "words": {"type": "array", "maxItems": MAX_PIECES, "items": {"type": "string", "minLength": 1}}}}}}}


# ====================================================================================== who builds which words (A49)
JOINING = {"and", "or", "then", "so", "but"}
_REF = r"[SCD]\.?\d+(?:\.\d+)?"
_REF_GROUP = re.compile(r"\(\s*" + _REF + r"(?:\s*(?:,|and|-)\s*" + _REF + r")*\s*\)")


def _flat(text: str) -> str:
    return " ".join(str(text).split())


def check_parts(text: str, parts: Dict[str, List[str]]) -> Tuple[List[str], List[str]]:
    """Which branch builds which words of one requirement: (problems, the branches that build something). Every piece
    is the requirement's own words, no word has two owners, and nothing but joining words and bracketed numbers is left
    over. One builder only = it builds the whole requirement; nothing else is asked of its pieces."""
    whole = _flat(text)
    low = whole.lower()
    builders = [b for b, pieces in parts.items() if any(_flat(p).strip(" .,;:") for p in pieces)]
    if not builders:
        return ["no branch builds the requirement: every 'words' list is empty"], []
    if len(builders) == 1:
        return [], builders
    owner: List[str] = [""] * len(whole)
    problems: List[str] = []
    for b in builders:
        for raw in parts[b]:
            piece = _flat(raw).strip(" .,;:")
            if not piece:
                continue
            spots = [m.start() for m in re.finditer(r"(?<!\w)(?=" + re.escape(piece.lower()) + r"(?!\w))", low)]
            if not spots:
                problems.append(f"{b}: {piece!r} is not copied word for word from the requirement")
                continue
            free = [s for s in spots if all(o in ("", b) for o in owner[s:s + len(piece)])]
            if not free:
                other = next(o for o in owner[spots[0]:spots[0] + len(piece)] if o not in ("", b))
                problems.append(f"{other} and {b} both build the words in {piece!r}: each branch copies only the "
                                f"piece it builds itself, and leaves 'words' empty if it builds none of them or "
                                f"only the same thing as another branch")
                continue
            owner[free[0]:free[0] + len(piece)] = [b] * len(piece)
    if problems:
        return problems, builders
    rest = list(whole)
    for m in _REF_GROUP.finditer(whole):
        rest[m.start():m.end()] = " " * (m.end() - m.start())
    left = [w.group() for w in re.finditer(r"\w+", whole)
            if not any(owner[w.start():w.end()]) and "".join(rest[w.start():w.end()]).strip()
            and w.group().lower() not in JOINING]
    if left:
        return [f"these words of the requirement are in no branch's 'words': {' '.join(left)}"], builders
    return [], builders


def part_note(test: Dict[str, Any], parts: Dict[str, Dict[str, List[str]]], rid: str, name: str) -> str:
    """' [...]' after a shared requirement's text: the words this branch builds and who builds the rest."""
    if name not in parts.get(rid, {}):
        return ""
    say = lambda pieces: "; ".join(f'"{_flat(p)}"' for p in pieces)
    others = "; ".join(f"{b} builds {say(p)}" for b, p in parts[rid].items() if b != name)
    return " [" + step_text(test, "part_note").format(name=name, req=rid, own=say(parts[rid][name]), others=others) + "]"


# ====================================================================================== circles (A50)
def reaches(uses: Dict[str, List[Dict[str, str]]], start: str, goal: str) -> bool:
    """Does part 'start' need part 'goal', directly or through other parts?"""
    todo, seen = [start], set()
    while todo:
        n = todo.pop()
        if n == goal:
            return True
        if n not in seen:
            seen.add(n)
            todo += [u["where"] for u in uses.get(n) or [] if u["where"] in uses or u["where"] == goal]
    return False


def no_circle(name: str, uses: Dict[str, List[Dict[str, str]]]):
    """The check of one part's answer: a use of a part that already needs this one is refused."""
    def chk(answer) -> List[str]:
        bad = [w for w in dict.fromkeys(u["where"] for u in answer.get("uses") or [])
               if w != name and w in uses and reaches(uses, w, name)]
        return [f"{name} takes something from {w}, but {w} already needs {name} (directly or through others): two parts "
                f"may not need each other. Leave out the entry with \"where\" = {w}" for w in bad]
    return chk


def circles(parts: List[Dict[str, Any]]) -> List[str]:
    """The parts of one group that need themselves through others (empty = no circle)."""
    uses = {p["name"]: p["uses"] for p in parts}
    return [n for n in uses if any(u["where"] in uses and u["where"] != n and reaches(uses, u["where"], n)
                                   for u in uses[n])]


# ====================================================================================== one step = one decision
class StepFailed(Exception):
    pass


def ask(client, test, chapter, seed, step, text, form, extra_check, repairs, calls) -> Any:
    """One decision, with repair tries. Returns the accepted answer; raises StepFailed after the last try."""
    system = test["task"]["system"].strip()
    head = "THE DESIGN DOCUMENT (the Shared section and one chapter)\n" + BT.chapter_text(test, chapter)
    problems: List[str] = []
    seen: List[List[str]] = []
    for n in range(1, repairs + 2):
        prompt = head + "\n\n" + text
        if problems:
            prompt += "\n\n" + step_text(test, "repair_head") + "\n- " + "\n- ".join(problems)
        client.options["seed"] = seed
        call = {"step": step, "try": n, "ok": False, "problems": []}
        calls.append(call)
        try:
            out = client.generate(system, prompt, purpose=f"stepwise {chapter} seed {seed} {step} try {n}",
                                  json_mode=True, form=form)
        except PlannerError as e:
            if e.kind in MACHINE_KINDS:
                raise
            problems = [f"no usable reply ({e.kind}): {e.message}"]
        else:
            call.update(seconds=out.get("seconds"), prompt_tokens=out.get("prompt_tokens"),
                        output_tokens=out.get("output_tokens"), thinking_chars=len(out.get("thinking") or ""))
            txt = _strip_fences(out.get("text") or "")
            try:
                answer = json.loads(txt)
            except ValueError as e:
                problems = [f"the reply is not valid JSON ({e})"]
            else:
                call["reply"] = answer
                problems = schemas.validate(answer, form, "reply") or (extra_check(answer) if extra_check else [])
                if not problems:
                    call["ok"] = True
                    return answer
        call["problems"] = problems
        if problems in seen:                     # the same problems again: a further try will not help
            break
        seen.append(problems)
    raise StepFailed(f"{step}: " + "; ".join(problems))


def _branch_list(plan: List[Dict[str, Any]], covers: Optional[Dict[str, List[str]]] = None,
                 parts: Optional[Dict[str, Dict[str, List[str]]]] = None) -> str:
    out = []
    for b in plan:
        tail = ""
        if covers is not None:
            tail = " (builds " + ", ".join(("part of " if b["name"] in (parts or {}).get(r, {}) else "") + r
                                           for r in covers[b["name"]]) + ")"
        out.append(f"- {b['name']}: {b['job']}{tail}")
    return "\n".join(out)


def _check_plan(answer) -> List[str]:
    p: List[str] = []
    br, qs = answer.get("branches") or [], answer.get("questions") or []
    if bool(br) == bool(qs):
        return ["exactly one of 'branches' and 'questions' must be filled"]
    names = [b["name"] for b in br]
    for n in sorted(set(x for x in names if names.count(x) > 1)):
        p.append(f"two branches are named {n!r}")
    for n in names:
        if not BT._NAME.match(n) or BT._CHAPTER_NO.match(n):
            p.append(f"branch name {n!r} is not one word of letters and digits (and not a chapter number)")
    return p


def run_chapter(client, test: Dict[str, Any], chapter: str, seed: int, repairs: int) -> Dict[str, Any]:
    """All steps for one chapter and seed; returns the run (kind branches / questions / refused, the assembled
    reply in the frozen answer form, every call)."""
    l1 = test["level1"]
    own = list(l1["chapter_ids"][chapter])
    shared = list(l1["shared_ids"])
    texts = test["_texts"]
    calls: List[Dict[str, Any]] = []
    run: Dict[str, Any] = {"chapter": chapter, "seed": seed, "kind": "refused", "problems": [], "reply": None,
                           "calls": calls, "dropped": [], "decisions": {}}
    t0 = time.time()
    a = lambda step, text, form, chk=None: ask(client, test, chapter, seed, step, text, form, chk, repairs, calls)
    try:
        plan = a("plan", step_text(test, 'plan').format(chapter=chapter), form_plan(), _check_plan)
        if plan.get("questions"):
            run.update(kind="questions", reply={"branches": [], "questions": [
                {"requirements": own[:1], "question": q} for q in plan["questions"]]})
            return run
        plan = plan["branches"]
        names = [b["name"] for b in plan]
        run["decisions"]["plan"] = plan
        covers: Dict[str, List[str]] = {n: [] for n in names}
        parts: Dict[str, Dict[str, List[str]]] = {}
        ask_parts = isinstance(test.get("steps"), dict) and "parts" in test["steps"]
        for rid in own:
            pick = a(f"assign {rid}", step_text(test, 'assign').format(chapter=chapter, branch_list=_branch_list(plan),
                                                      req=f"{rid} {texts[rid]}"), form_pick(names))
            picked = list(dict.fromkeys(pick["branches"]))
            if ask_parts and len(picked) > 1:
                def parts_check(answer, _t=texts[rid], _p=picked) -> List[str]:
                    given = [x["branch"] for x in answer["parts"]]
                    if sorted(given) != sorted(_p):
                        return [f"give each of {', '.join(_p)} exactly one entry"]
                    return check_parts(_t, {x["branch"]: x["words"] for x in answer["parts"]})[0]
                ans = a(f"parts {rid}", step_text(test, 'parts').format(
                    chapter=chapter, branch_list=_branch_list(plan), picked=", ".join(picked), req=f"{rid} {texts[rid]}"),
                    form_parts(picked), parts_check)
                words = {x["branch"]: x["words"] for x in ans["parts"]}
                picked = [n for n in picked if n in check_parts(texts[rid], words)[1]]
                if len(picked) > 1:
                    parts[rid] = {n: words[n] for n in picked}
            for n in picked:
                covers[n].append(rid)
        run["dropped"] = [n for n in names if not covers[n]]
        plan = [b for b in plan if covers[b["name"]]]
        names = [b["name"] for b in plan]
        covers = {n: covers[n] for n in names}
        run["decisions"]["covers"] = covers
        run["decisions"]["parts"] = parts
        bl = _branch_list(plan, covers, parts)
        checks: Dict[str, List[str]] = {n: [] for n in names}
        for i, chk in enumerate(acceptance_checks(test, chapter), 1):
            pick = a(f"check {i}", step_text(test, 'check').format(chapter=chapter, branch_list=bl, check=chk), form_pick(names))
            for n in dict.fromkeys(pick["branches"]):
                checks[n].append(chk)
        run["decisions"]["checks"] = checks
        op = open_point(test, chapter)
        holder = ""
        if op:
            holder = a("open point", step_text(test, 'open_point').format(chapter=chapter, branch_list=bl, open_point=op),
                       form_pick(names, one=True))["branch"]
        run["decisions"]["open_point_holder"] = holder
        uses_line = chapter_fields(test, chapter).get("Uses:", "")
        links: Dict[str, List[Dict[str, str]]] = {n: [] for n in names}
        gives: Dict[str, List[Dict[str, str]]] = {n: [] for n in names}
        for other in (l1.get("chapter_links") or {}).get(chapter, []):
            kinds = link_kinds(test, chapter, other)
            ans = a(f"links {other}", step_text(test, 'links').format(chapter=chapter, branch_list=bl, uses_line=uses_line,
                                                    other=other, directions=directions_text(chapter, other, kinds)),
                    form_links(names, kinds))
            for l in ans["links"]:
                (links if l["kind"] == "uses" else gives)[l["branch"]].append({"what": l["what"], "where": other})
        cl_text = "\n".join([f"- {n} uses {l['what']} from {l['where']}" for n in names for l in links[n]]
                             + [f"- {n} provides {l['what']} to {l['where']}" for n in names for l in gives[n]]) or "- none"
        others = source_chapters(test, chapter)
        by_what = {l["what"].strip().lower(): l["where"] for m in names for l in links[m]}
        uses: Dict[str, List[Dict[str, str]]] = {}
        size: Dict[str, str] = {}
        for b in plan:
            n = b["name"]
            sib = [x for x in names if x != n]
            reqs = "\n".join(f"- {r} {texts[r]}{part_note(test, parts, r, n)}" for r in covers[n])
            ol = f"\nIt holds the open point: {op}" if holder == n else ""
            ans = a(f"branch {n}", step_text(test, 'branch').format(chapter=chapter, branch_list=bl, name=n, job=b["job"], reqs=reqs,
                                                   open_line=ol, chapter_links=cl_text,
                                                   source_chapters=", ".join(others) or "none for this chapter"),
                       form_branch(sib, shared, others), no_circle(n, uses))
            seen = {(l["where"], l["what"].strip().lower()) for l in links[n]}
            uses[n] = []
            for u in ans["uses"]:
                w = by_what.get(u["what"].strip().lower()) if BT._SHARED_NO.match(u["where"]) else None
                if w:                                    # the same thing as a step-5 chapter link: from that chapter
                    u = {"what": u["what"], "where": w}
                key = (u["where"], u["what"].strip().lower())
                if u["where"] != n and key not in seen:
                    seen.add(key)
                    uses[n].append({"what": u["what"], "where": u["where"]})
            size[n] = ans["size"]
    except StepFailed as e:
        run["problems"] = [f"step {e}"]
        run["seconds"] = round(time.time() - t0, 1)
        return run
    # ---------------------------------------------------------------- code assembles the answer
    branches = []
    for b in plan:
        n = b["name"]
        provides = [{"what": u["what"], "where": m} for m in names if m != n for u in uses[m] if u["where"] == n]
        acc = checks[n] or [f"requirement {r} holds exactly as written: {texts[r]}" for r in covers[n]]
        job = b["job"].strip() + " It builds, word for word: " + " ".join(
            f"{r} {texts[r]}{part_note(test, parts, r, n)}" for r in covers[n])
        branches.append({"name": n, "job": job, "covers": covers[n], "uses": links[n] + uses[n],
                         "provides": provides + gives[n], "acceptance": acc,
                         "open_point": op if holder == n else "", "size": size[n]})
    reply = {"branches": branches, "questions": []}
    run["reply"] = reply
    run["kind"], run["problems"] = BT.check_reply(reply, test, chapter)
    run["seconds"] = round(time.time() - t0, 1)
    return run


# ====================================================================================== a whole trial
def run_trial(test, profile, changes, chapters, seeds, repairs, transport=None, client=None, say=print):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    log = BT.RESULTS_DIR / f"{test['name']}_{BT._CH.file_part(profile.name)}_stepwise_{stamp}_prompts.jsonl"
    if client is None:
        client = BT._CH.make_client(profile, log, transport=transport, say=say)
    runs: List[Dict[str, Any]] = []
    stopped = ""
    for chapter in chapters:
        for seed in seeds:
            say(f"\n--- chapter {chapter}, seed {seed} (step by step)")
            try:
                run = run_chapter(client, test, chapter, seed, repairs)
            except PlannerError as e:
                stopped = f"{e.kind}: {e.message}"
                break
            runs.append(run)
            fixed = sum(1 for c in run["calls"] if c["try"] > 1)
            say(f"    {run['kind']}: {len(run['calls'])} calls ({fixed} repair tries), {run.get('seconds', 0):.0f} s"
                + (f"; dropped {', '.join(run['dropped'])}" if run["dropped"] else "")
                + (f"; {'; '.join(run['problems'])}" if run["problems"] else ""))
        if stopped:
            break
    result = {"format": BT.RESULT_FORMAT, "trial_version": f"stepwise {TRIAL_VERSION}", "test": test["name"],
              "test_sha256": test["_sha256"], "level1_sha256": test["level1"]["sha256"],
              "time": datetime.datetime.now().isoformat(timespec="seconds"), "profile": profile.name,
              "profile_base": profile.name.split("+")[0], "model": profile.model,
              "profile_settings": BT._CH._CT.recorded_settings(profile), "settings_set": changes,
              "chapters": chapters, "seeds": seeds, "repairs": repairs, "runs": runs, "stopped": stopped,
              "judged": None, "texts": test["_texts"],
              "step_texts": "test file" if isinstance(test.get("steps"), dict) else "built in"}
    result["profile_file"] = f"{BT._CH.file_part(profile.name)}_stepwise"
    return result, save(result, stamp)


def save(result: Dict[str, Any], stamp: str) -> Path:
    BT.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    base = f"{result['test']}_{result['profile_file']}_{stamp}"
    path = BT.RESULTS_DIR / f"{base}.json"
    n = 2
    while path.exists():
        path = BT.RESULTS_DIR / f"{base}_{n}.json"
        n += 1
    result["_file"] = path.name
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    path.with_suffix(".md").write_text(BT.readable(result), encoding="utf-8")
    return path


def print_scorecard(result: Dict[str, Any], say=print) -> None:
    say(f"\nSCORECARD (step by step)  {result['test']}  writer {result['profile']}")
    for run in result["runs"]:
        n = len(run["calls"])
        rep = sum(1 for c in run["calls"] if c["try"] > 1)
        nb = len((run.get("reply") or {}).get("branches") or [])
        say(f"  {run['chapter']} seed {run['seed']}: {run['kind']:<9} {nb} branches, {n} calls ({rep} repair tries), "
            f"{run.get('seconds', 0):.0f} s" + (f"  {'; '.join(run['problems'])}" if run["problems"] else ""))
    ok = sum(1 for r in result["runs"] if r["kind"] == "branches")
    say(f"  code checks: {ok} of {len(result['runs'])} run(s) passed B1-B3 (B1-B4, B7 and B8 are written by code here)")
    if result["stopped"]:
        say(f"  The trial STOPPED early: {result['stopped']}")


def show_steps(test, chapter) -> None:
    ids = test["level1"]["chapter_ids"][chapter]
    plan = [{"name": "ExampleOne", "job": "(a job from step 1)"}, {"name": "ExampleTwo", "job": "(a job)"}]
    cov = {"ExampleOne": ids[:1], "ExampleTwo": ids[1:]}
    bl, blc = _branch_list(plan), _branch_list(plan, cov)
    texts = test["_texts"]
    print(f"===== SYSTEM\n{test['task']['system'].strip()}\n\n===== EVERY CALL STARTS WITH\nTHE DESIGN DOCUMENT "
          f"(the Shared section and one chapter)\n{BT.chapter_text(test, chapter)}")
    print(f"\n===== STEP 1 PLAN\n{step_text(test, 'plan').format(chapter=chapter)}")
    print(f"\n===== STEP 2 ASSIGN (one call per requirement; the first)\n"
          f"{step_text(test, 'assign').format(chapter=chapter, branch_list=bl, req=f'{ids[0]} {texts[ids[0]]}')}")
    if isinstance(test.get("steps"), dict) and "parts" in test["steps"]:
        print("\n===== STEP 2b PARTS (only for a requirement given to two or more branches; as if the first were)\n"
              + step_text(test, 'parts').format(chapter=chapter, branch_list=bl, picked="ExampleOne, ExampleTwo",
                                                req=f"{ids[0]} {texts[ids[0]]}"))
    for i, c in enumerate(acceptance_checks(test, chapter), 1):
        print(f"\n===== STEP 3 CHECK {i}\n" + (step_text(test, 'check').format(chapter=chapter, branch_list=blc, check=c) if i == 1
                                              else f"CHECK: {c}"))
    op = open_point(test, chapter)
    print("\n===== STEP 4 OPEN POINT\n" + (step_text(test, 'open_point').format(chapter=chapter, branch_list=blc, open_point=op) if op
                                          else "(the chapter has no open point: no call)"))
    links = (test["level1"].get("chapter_links") or {}).get(chapter, [])
    o = links[0] if links else "-"
    print(f"\n===== STEP 5 LINKS (one call per chapter: {', '.join(links)}; the first)\n" + step_text(test, 'links').format(
        chapter=chapter, branch_list=blc, uses_line=chapter_fields(test, chapter).get("Uses:", ""), other=o,
        directions=directions_text(chapter, o, link_kinds(test, chapter, o)) if links else ""))
    print("\n===== STEP 6 BRANCH (one call per branch; the first)\n" + step_text(test, 'branch').format(
        chapter=chapter, branch_list=blc, name="ExampleOne", job=plan[0]["job"],
        reqs="\n".join(f"- {r} {texts[r]}" for r in cov["ExampleOne"]), open_line="",
        chapter_links="- (the links decided in step 5, one line each)",
        source_chapters=", ".join(source_chapters(test, chapter)) or "none for this chapter"))


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="The level 2 test, step by step (one decision per call).")
    ap.add_argument("--test", default="chapter_to_branches_low_letters_stepwise_v4")
    ap.add_argument("--writer", default="")
    ap.add_argument("--chapter", dest="chapters", action="append", default=[], metavar="C4")
    ap.add_argument("--setting", dest="set_values", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--repairs", type=int, default=DEFAULT_REPAIRS)
    ap.add_argument("--show-prompt", action="store_true", help="the texts of every step; sends nothing")
    args = ap.parse_args(argv[1:] if argv else None)
    print(f"stepwise_branch_trial {TRIAL_VERSION} (branch_trial {BT.TRIAL_VERSION})")
    try:
        test = BT.load_test(args.test)
        chapters = args.chapters or list(test["chapters_tested"])
        bad = [c for c in chapters if c not in test["level1"]["chapter_ids"]]
        if bad:
            print(f"[STOP] No such chapter in level 1: {', '.join(bad)}.")
            return 1
        if args.show_prompt:
            for c in chapters:
                print(f"\n##################### CHAPTER {c}")
                show_steps(test, c)
            return 0
        if not args.writer.strip():
            print("[STOP] Name the writer: --writer PROFILE (a llamacpp profile).")
            return 1
        if not 1 <= args.runs <= 10 or args.first_seed < 1 or not 0 <= args.repairs <= MAX_REPAIRS:
            print(f"[STOP] --runs must be 1-10, --first-seed at least 1, --repairs 0-{MAX_REPAIRS}.")
            return 1
        profile, changes = BT._CH.pick_profile(args.writer.strip(), args.set_values)
    except BT.TrialError as e:
        print(f"[STOP] {e}")
        return 1
    print(f"Writer: {profile.one_line()}")
    seeds = list(range(args.first_seed, args.first_seed + args.runs))
    print(f"Chapters {', '.join(chapters)}; seeds {seeds[0]} to {seeds[-1]}; up to {args.repairs} repair(s) per step")
    try:
        result, path = run_trial(test, profile, changes, chapters, seeds, args.repairs)
    except (BT.TrialError, PlannerError) as e:
        print(f"[STOP] {e}")
        return 1
    print_scorecard(result)
    print(f"\nSaved: {path}\nReadable: {path.with_suffix('.md')}")
    if result["stopped"]:
        print(f"[STOP] The trial stopped: {result['stopped']}.")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BT.TrialError as e:
        print(f"[STOP] {e}")
        sys.exit(1)

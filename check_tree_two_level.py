r"""check_tree_two_level.py - self-check of the tree storage (phase 3) and the two-level planning line (phase 4).

VERSION 1.4.0  (2026-12-05, CR 76; 1.3.0 CR 75; 1.2.3 CR 63; 1.2.2 CR 61; 1.2.1 CR 59; 1.2.0 CR 58; 1.1.0 CR 55; roadmap 39)

Runs on any computer with NO Pinky, NO Gemini and NO API key, in a temporary workspace (your real database,
projects and data\practice are NOT touched). The models are practice-mode stand-ins answering from scripts held in
this file. (1.1.0) It uses its OWN made-up model profile list (like check_model_profiles.py), so it does not depend
on the models you choose; your real list is not read.
  1. tree storage: nodes with parent pointers, the node form enforced, the registry (one owner per class,
     DUPLICATE_CLASS / NOT_OWNER), the dependency map (users_of), statuses, tries and problems
  2. the inspection by code: the 100% rule, needs nobody provides, classes owned twice, a child claiming a class
  3. THE GOLDEN PRACTICE RUN on data\DD\alphabet_adder.md: a split refused by the inspection and redone; the top
     outline approved; Specify with one inspection failure (a class it does not own) redone; Gemma fails one part,
     Qwen redoes it, Gemma passes it; the level gate closes. Checks the statuses, the tries, the registry, the
     dependency map, the events and the number of model swaps (3).
  4. the top outline rejected (R): nothing is stored; the message says how to get a new split (--continue)
  5. the same problem twice: early stop (REPEATED_PROBLEM), the level stays open; a checker PASS that disagrees
     with its own items is a counted slip (MODEL_SLIP), checked again
     (1.3.0) the COVERAGE CHECK at the level gate: in the golden run the three parts confirm every rule of the
     design document (coverage PASS); with rules no part confirmed, A = fine closes the level (logged ACCEPTED),
     R = missing keeps it open (ESCALATED, NOT_COVERED)
  6. a machine stop in the middle: nothing counted, a second run without --continue is refused, with --continue
     it finishes - and asks no new split
  7. the maker and the checker must be different models
  8. (1.1.0, CR 55) MODEL PROFILES: each station's request carries its own profile's settings (the checker's
     window, temperature and no thinking come from ITS profile); the model-switch step runs at the first call and at
     every model change (4 times in the golden run); a failed switch is a machine STOP; the parts under the top node
     get the design document; tree_plan.py chooses the maker and the checker by profile (--use / --maker / --checker)
     and refuses two profiles of the same model; --show of an unknown project creates nothing; a design document
     that is not found is a plain [STOP]

Usage (from C:\AI\Orchestrator\code):
    python check_tree_two_level.py          expect:  ALL nn CHECKS PASSED
    python check_tree_two_level.py --write-example   also writes the golden script to data\practice\
                                                     alphabet_adder_tree.json (for tree_plan.py in practice mode)

CHANGELOG
---------
1.4.0  2026-12-05  CR 76: the checker's stand-in answers use the answer form version 4: every line copies the text of
                   its numbered line (the part's own acceptance items and constraint, the rules of
                   data\DD\alphabet_adder.md as tree/rules.py cuts them). New (1 check): in the planner, a checker
                   answer with a wrong copy is a counted slip (BAD_FORM) and the part is checked again (61 checks).
1.3.0  2026-12-05  CR 75: the checker's stand-in answers use the answer form version 3, BY NUMBER: each answer holds
                   exactly the numbers of the part it checks (N1.1: A1-A5; N1.2: A1-A5 and C1, later A1-A6; N1.3: A1)
                   and the R numbers of data\DD\alphabet_adder.md cut by tree/rules.py (the golden run's three parts
                   confirm all of them between them, so its coverage check passes). On purpose changed: the slip
                   check uses a PASS that answers A1 twice (a skipped number is now refused by the narrowed form
                   itself); the maker's feedback names the failed line by number with its text ("A5 (writes the 9
                   event lines in order): ..."); the check prompt carries the design document as numbered rules.
                   New: the coverage check (A = fine closes the level, R = missing keeps it open) - 3 new checks.
1.2.3  2026-12-04  text only (CR 63, backlog A13): one check name said "the profile says the model cannot think" for
                   think null; it now says "the profile's think is null: not sent". What is checked does not change (still 57).
1.2.2  2026-12-04  CR 61: the Inspection station finds escaped quote marks in a specified child (2 new checks).
1.2.1  2026-12-04  CR 59: the verdict is taken from the checker's lines, so the slip check now uses a PASS that skips
                   the part's own acceptance lines; (review) two new checks of the verdict of the lines in the planner
                   (an overruled FAIL passes and is shown; a PASS with a line not ok fails, the maker gets the line,
                   hint NONE dropped) (55 checks).
1.2.0  2026-12-04  CR 58: the checker's answers in the golden script use the answer form version 2 (five check
                   sections); the slip check uses a PASS with an acceptance line not ok (still 53 checks).
1.1.0  2026-12-04  CR 55 (re-based on CR 53's model profiles): its own made-up profile list; the planner's clients
                   are made from profiles; part 8 (profiles, switch step, design document, tree_plan choices).
                   --write-example writes the golden script with the models of YOUR list's local_planner and checker
                   roles, so tree_plan.py in practice mode matches your list.
                   Independent review before CR 55 (53 checks, was 49): a checker PASS with an item not ok is a
                   counted MODEL_SLIP; after R the message names --continue; tree_plan --show creates nothing for an
                   unknown project; a missing design document is a plain [STOP].
1.0.0  2026-12-04  new (first draft, staged but never applied). Review before CR 55: 3 more checks (40): a need on a sibling method nobody
                   provides; a top split waiting for the user stays ESCALATED on --continue; a resume whose checker
                   made a waiting part is refused.
"""

import io
import os
import sys
import json
import shutil
import tempfile
import contextlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REAL_DATA = HERE.parent / "data"
TMP = Path(tempfile.mkdtemp(prefix="treecheck2_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)
os.environ.pop("ORCHESTRATOR_PRACTICE", None)
TEST_LIST = {                                       # (1.1.0) made-up profiles: the check never depends on your list
    "format": "orchestrator model profiles 1",
    "profiles": {
        "code-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 16384, "num_predict": 2048,
                   "think": False, "temperature": 0.1, "timeout": 120},
        "make-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 32768, "num_predict": 8192,
                   "think": True, "temperature": 0.6, "top_p": 0.95, "top_k": 20, "timeout": 600},
        "check-b": {"provider": "ollama", "model": "checker-b:2b", "num_ctx": 4096, "num_predict": 1024,
                    "think": None, "temperature": 0.1, "timeout": 300},
        "check-c": {"provider": "ollama", "model": "checker-c:4b", "num_ctx": 8192, "num_predict": 1024,
                    "think": False, "temperature": 0.2, "timeout": 300},
        "cloud-1": {"provider": "gemini", "model": "cloud-model-1", "timeout": 90, "spacing": 12.0},
    },
    "roles": {"coder": "code-a", "local_planner": "make-a", "planner": ["cloud-1"], "reviewer": ["cloud-1"],
              "advisor": "cloud-1", "checker": "check-b"},
}
(TMP / "test_profiles.json").write_text(json.dumps(TEST_LIST), encoding="utf-8")
os.environ["ORCHESTRATOR_MODEL_PROFILES"] = str(TMP / "test_profiles.json")   # BEFORE the conductor files load

import conductor_config as cfg                     # noqa: E402
import local_planner_client as LP                  # noqa: E402
from engine import practice_link as PL            # noqa: E402
from tree.storage import TreeStore, TreeError     # noqa: E402
from tree.inspection import inspect_split, inspect_specify   # noqa: E402
from tree.planner import TreePlanner               # noqa: E402
from tree import rules as RULES                    # noqa: E402
import tree_plan                                   # noqa: E402

RESULTS = []
MAKER, CHECKER = cfg.LOCAL_PLANNER_PROFILE, cfg.CHECKER_PROFILE      # make-a and check-b from the made-up list
Q, G = MAKER.model, CHECKER.model
SWITCHES = []                                      # (1.1.0) the profiles the switch step was run for, in order
SENT = []                                          # (1.1.0) (profile, request body) of every model request


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


# ------------------------------------------------------------------ the golden practice script (alphabet_adder)
LOGIC = {"name": "AlphabetLogic", "purpose": "the decisions: letters by position, number check, sum, result text",
         "provides": ["AlphabetLogic.ForwardLetter(int)", "AlphabetLogic.BackwardLetter(int)",
                      "AlphabetLogic.TryParseNumber(string)", "AlphabetLogic.Sum(int,int)",
                      "AlphabetLogic.ResultText(int,int)"],
         "needs": [], "owned_classes": ["AlphabetLogic"]}
WINDOW = {"name": "AlphabetWindow", "purpose": "the window: types the two lines, asks for two numbers, shows the result",
          "provides": ["AlphabetWindow.Show()"], "needs": LOGIC["provides"], "owned_classes": ["AlphabetWindow"]}
PROGRAM = {"name": "Program", "purpose": "the entry point: opens the window and writes nothing else",
           "provides": ["Program.Main()"], "needs": ["AlphabetWindow.Show()"], "owned_classes": ["Program"]}
COVERS = "the logic, the window and the entry point together are the whole program"


def spec(part, acceptance, owned=None, kind="leaf"):
    return {"kind": kind, "purpose": part["purpose"], "provides": part["provides"], "needs": part["needs"],
            "constraints": list(WINDOW_CON) if part is WINDOW else [],
            "acceptance": acceptance, "owned_classes": owned or part["owned_classes"]}


def lines(letter, texts, last_ok=True, note=""):
    """(1.4.0) the answer lines A1..An (or C1..Cn) with their texts copied, every one ok except perhaps the last
    (with a short note)."""
    n = len(texts)
    return [{"id": f"{letter}{i}", "text": texts[i - 1], "ok": True if i < n else last_ok,
             "note": "" if (i < n or last_ok) else (note or "not ok")} for i in range(1, n + 1)]


def verdict(ok, code="NONE", problem="", hint="", part="logic", rules=None, note="the 5 s close is missing"):
    """(1.4.0) a checker answer by number, every line's text copied, for one of the made-up parts (logic, window,
    window_fixed, program), confirming the R numbers `rules` (default: the first rule only); a FAIL marks the last
    acceptance line with `note`."""
    acc, con = PART_LINES[part]
    return {"verdict": "PASS" if ok else "FAIL", "reason_code": code,
            "acceptance": lines("A", acc, ok, note), "constraints": lines("C", con),
            "parent_rules": [{"id": r, "text": RULE_TEXT[r], "ok": True, "note": ""}
                             for r in (rules if rules is not None else ALL_R[:1])],
            "added": [], "problem": problem, "hint": hint}


_RULES = RULES.cut((REAL_DATA / "DD" / "alphabet_adder.md").read_text(encoding="utf-8"))      # (1.3.0; 1.4.0)
ALL_R = RULES.ids(_RULES)
RULE_TEXT = {r["id"]: r["text"] for r in _RULES}
_third = max(1, len(ALL_R) // 3)
R_LOGIC, R_WINDOW, R_PROGRAM = ALL_R[:_third], ALL_R[_third:2 * _third], ALL_R[2 * _third:]   # together: all of them

LOGIC_ACC = ["ForwardLetter(0) is A and ForwardLetter(25) is Z", "BackwardLetter(0) is Z and BackwardLetter(25) is A",
             "' 7 ' is valid with value 7; '0', '101', '2.5', 'abc' and '' are not", "Sum(25,30) is 55",
             "ResultText(25,30) is '25 + 30 = 55'"]
WINDOW_ACC = ["title Alphabet Adder, about 800 by 800", "letters 0.25 s apart, line 2 starts at 6.5 s",
              "asks two numbers with the exact question texts", "an invalid number shows the exact message",
              "writes the 9 event lines in order"]
WINDOW_ACC_FIXED = WINDOW_ACC + ["closes itself exactly 5 s after RESULT SHOWN"]
PROGRAM_ACC = ["Main opens AlphabetWindow and returns when it closes"]
WINDOW_CON = ["no numbers are written to the event log"]                     # the constraint spec() gives the window
PART_LINES = {"logic": (LOGIC_ACC, []), "window": (WINDOW_ACC, WINDOW_CON),          # (1.4.0) each part's own lines
              "window_fixed": (WINDOW_ACC_FIXED, WINDOW_CON), "program": (PROGRAM_ACC, [])}
WINDOW_PROBLEM = "the acceptance does not say the window closes 5 seconds after the result"

GOLDEN = [
    # split 1: Program needs a method nobody provides -> inspection refuses it (CONTRACT_MISMATCH)
    {"model": Q, "match": "split N1", "reply": {"children": [LOGIC, WINDOW, dict(PROGRAM, needs=["AlphabetWindow.Run()"])],
                                                "covers_all": COVERS}},
    {"model": Q, "match": "split N1", "reply": {"children": [LOGIC, WINDOW, PROGRAM], "covers_all": COVERS}},
    # specify N1.1: claims AlphabetWindow too -> inspection refuses it (NOT_OWNER), then the right answer
    {"model": Q, "match": "specify N1.1", "reply": spec(LOGIC, LOGIC_ACC, owned=["AlphabetLogic", "AlphabetWindow"])},
    {"model": Q, "match": "specify N1.1", "reply": spec(LOGIC, LOGIC_ACC)},
    {"model": Q, "match": "specify N1.2", "reply": spec(WINDOW, WINDOW_ACC)},
    {"model": Q, "match": "specify N1.3", "reply": spec(PROGRAM, PROGRAM_ACC)},
    # the checker: N1.2 fails
    {"model": G, "match": "check N1.1", "reply": verdict(True, rules=R_LOGIC)},
    {"model": G, "match": "check N1.2", "reply": verdict(False, "CHECK_FAILED", WINDOW_PROBLEM, "add the 5 s close",
                                                         part="window", rules=R_WINDOW)},
    {"model": G, "match": "check N1.3", "reply": verdict(True, part="program", rules=R_PROGRAM)},
    # Qwen redoes N1.2 with the problem; Gemma passes it
    {"model": Q, "match": "5 seconds", "reply": spec(WINDOW, WINDOW_ACC_FIXED)},
    {"model": G, "match": "check N1.2", "reply": verdict(True, part="window_fixed", rules=R_WINDOW)},
]


def script(name, answers):
    path = TMP / "practice" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"about": name, "answers": answers}, indent=1), encoding="utf-8")
    PL.start(path)
    return path


def client(profile, fail_switch=False):
    """(1.1.0) A client made from a profile, like tree_plan.make_clients, with a switch step that records the
    profile (or fails like a real failed switch) and a transport that records every request."""
    c = LP.LocalPlannerClient(profile=profile, say=lambda s: None)

    def step():
        if fail_switch:
            raise LP.PlannerError("MODEL_SWITCH", f"two models are loaded after loading {profile.model}")
        SWITCHES.append(profile.name)

    def transport(method, url, body, timeout):
        if url.endswith("/api/chat"):
            SENT.append((profile.name, body))
        return PL.transport(method, url, body, timeout)
    c.switch_step, c.transport = step, transport
    return c


def planner(project, approve=lambda t: True, maker=MAKER, checker=CHECKER, fail_switch=False):
    store = TreeStore(cfg.PROJECTS_DIR / project / "tree.db")
    maker = client(maker)
    checker = client(checker, fail_switch)
    design = (REAL_DATA / "DD" / "alphabet_adder.md")
    text = design.read_text(encoding="utf-8") if design.exists() else "# Alphabet Adder\n(design document not found)"
    said = []
    return TreePlanner(store, maker, checker, "alphabet_adder.md", text, approve, say=said.append), store, said


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def main() -> int:
    print(f"check_tree_two_level 1.1.0   conductor_config {cfg.CONFIG_VERSION}   maker {MAKER.name}   checker "
          f"{CHECKER.name}\nTemporary workspace: {TMP}\n")
    saved = cfg.PRACTICE_SCRIPT
    cfg.PRACTICE_SCRIPT = "check"                  # practice mode on for the whole check
    try:
        # ========================================================== 1. storage
        print("1. tree storage (tree\\storage.py)")
        st = TreeStore(TMP / "unit" / "tree.db")
        top = {"id": "N1", "parent": None, "name": "T", "level": 0, "kind": "branch", "purpose": "p",
               "contract": {"provides": [], "needs": []}, "constraints": [], "acceptance": ["a"],
               "owned_classes": [], "children": [], "work_order": None}
        st.add_node(top)
        kid = dict(top, id="N1.1", parent="N1", name="K", level=1, kind="leaf", owned_classes=["Ship"])
        st.add_node(kid)
        check("a node and its child are stored with the parent pointer",
              [c["id"] for c in st.children("N1")] == ["N1.1"] and st.root()["id"] == "N1")
        try:
            st.add_node(dict(kid, id="N9.1", parent="N9"))
            check("a node whose parent does not exist is refused", False)
        except TreeError:
            check("a node whose parent does not exist is refused", True)
        try:
            st.add_node(dict(kid, id="N1.2", level="one"))
            check("a node that does not fit the node form is refused (BAD_FORM)", False)
        except TreeError as e:
            check("a node that does not fit the node form is refused (BAD_FORM)", e.kind == "BAD_FORM")
        st.register("Ship", "N1.1")
        try:
            st.register("ship", "N1.2")
            check("a second owner for the same class is refused (DUPLICATE_CLASS)", False)
        except TreeError as e:
            check("a second owner for the same class is refused (DUPLICATE_CLASS)", e.kind == "DUPLICATE_CLASS")
        try:
            st.check_owner("N1.2", "Ship")
            check("changing a class one does not own is refused (NOT_OWNER)", False)
        except TreeError as e:
            check("changing a class one does not own is refused (NOT_OWNER)", e.kind == "NOT_OWNER")
        st.set_needs("N1.1", ["Ship.Damage"])
        st.add_node(dict(kid, id="N1.2", name="Display", owned_classes=[]))
        st.set_needs("N1.2", ["Ship.Damage", "Ship.Name"])
        check("the dependency map: who uses Ship.Damage (the ship damage example)",
              st.users_of("ship.damage") == ["N1.1", "N1.2"] and st.users_of("Ship.Name") == ["N1.2"])
        st.count_try("N1.1", "problem one")
        st.set_status("N1.1", "RESPECIFY")
        r = st.row("N1.1")
        check("status, tries and problems are kept", r["status"] == "RESPECIFY" and r["tries"] == 1
              and r["problems"] == ["problem one"])

        # ========================================================== 2. inspection
        print("2. the inspection by code (tree\\inspection.py)")
        st2 = TreeStore(TMP / "unit2" / "tree.db")
        parent = dict(top, contract={"provides": ["Program.Main()"], "needs": []})
        f = inspect_split(parent, {"children": [LOGIC, WINDOW], "covers_all": "x"}, st2)
        check("the 100% rule: a parent's provides that no child provides is found (NOT_COVERED)",
              [c for c, _ in f] == ["NOT_COVERED"], f)
        f = inspect_split(top, {"children": [LOGIC, dict(WINDOW, owned_classes=["AlphabetLogic", "AlphabetWindow"])],
                                "covers_all": "x"}, st2)
        check("a class owned by two children is found (DUPLICATE_CLASS)", "DUPLICATE_CLASS" in [c for c, _ in f], f)
        f = inspect_split(top, {"children": [LOGIC, WINDOW, PROGRAM], "covers_all": COVERS}, st2)
        check("the good split passes the inspection", f == [], f)
        f = inspect_split(top, {"children": [LOGIC]}, st2)
        check("a split without covers_all is BAD_FORM", [c for c, _ in f] == ["BAD_FORM"], f)
        node = {"id": "N1.1", "contract": {"provides": LOGIC["provides"], "needs": []}, "owned_classes": ["AlphabetLogic"]}
        sibs = [node, {"id": "N1.2", "contract": {"provides": ["AlphabetWindow.Show()"], "needs": []}}]
        f = inspect_specify(node, spec(LOGIC, LOGIC_ACC, owned=["AlphabetLogic", "AlphabetWindow"]), sibs, top, st2)
        check("a specified child claiming a class it was not given is found (NOT_OWNER)", [c for c, _ in f] == ["NOT_OWNER"]
              or "NOT_OWNER" in [c for c, _ in f], f)
        f = inspect_specify(node, dict(spec(LOGIC, LOGIC_ACC), provides=LOGIC["provides"][:-1]), sibs, top, st2)
        check("a specified child dropping one of its provides is found (CONTRACT_MISMATCH)",
              [c for c, _ in f] == ["CONTRACT_MISMATCH"], f)
        st2.register("AlphabetWindow", "N1.2")
        sibs_owned = [node, dict(sibs[1], owned_classes=["AlphabetWindow"])]
        f = inspect_specify(node, dict(spec(LOGIC, LOGIC_ACC), needs=["AlphabetWindow.Close()"]), sibs_owned, top, st2)
        check("a specified child needing a sibling method nobody provides is found (CONTRACT_MISMATCH)",
              [c for c, _ in f] == ["CONTRACT_MISMATCH"], f)
        f = inspect_specify(node, spec(LOGIC, ["x"] * (cfg.TREE_LEAF_MAX_ACCEPTANCE + 1)), sibs, top, st2)
        check("a leaf with too many acceptance items is TOO_BIG", [c for c, _ in f] == ["TOO_BIG"], f)
        f = inspect_specify(node, spec(LOGIC, ['Next() returns \\"Hello world\\"'] + LOGIC_ACC[1:]), sibs, top, st2)
        check("(CR 61) escaped quote marks in an acceptance item are found (MODEL_SLIP, names the item)",
              [c for c, _ in f] == ["MODEL_SLIP"] and "escaped quote marks" in f[0][1] and "Hello world" in f[0][1], f)
        f = inspect_specify(node, spec(LOGIC, ['Next() returns "Hello world" and it\'s plain'] + LOGIC_ACC[1:]),
                            sibs, top, st2)
        check("(CR 61) plain quote marks and an apostrophe are fine", f == [], f)

        # ========================================================== 3. the golden practice run
        print("3. the golden practice run: alphabet_adder as a two-level tree")
        script("golden", GOLDEN)
        SWITCHES.clear(), SENT.clear()
        tp, store, said = planner("aa_tree")
        res = quiet(tp.run)
        golden_switches, golden_sent = list(SWITCHES), list(SENT)
        check("result PASSED: level 1 closed", res["result"] == "PASSED", res)
        check("all 11 practice answers were used, in order", PL.current().left() == 0, PL.current().left())
        check("top node PASSED with 3 children", store.row("N1")["status"] == "PASSED"
              and [c["name"] for c in store.children("N1")] == ["AlphabetLogic", "AlphabetWindow", "Program"])
        check("every child PASSED", all(store.row(f"N1.{i}")["status"] == "PASSED" for i in (1, 2, 3)))
        check("tries: top 1 (refused split), N1.1 1 (inspection), N1.2 1 (checker), N1.3 0",
              [store.row(i)["tries"] for i in ("N1", "N1.1", "N1.2", "N1.3")] == [1, 1, 1, 0],
              [store.row(i)["tries"] for i in ("N1", "N1.1", "N1.2", "N1.3")])
        check("the checker's problem was kept with N1.2", WINDOW_PROBLEM in store.row("N1.2")["problems"][0])
        check("N1.2 now has the 5-second acceptance item", WINDOW_ACC_FIXED[-1] in store.node("N1.2")["acceptance"])
        check("registry: each class has its one owner",
              [store.owner_of(c) for c in ("AlphabetLogic", "AlphabetWindow", "Program")] == ["N1.1", "N1.2", "N1.3"])
        check("dependency map: the window and nobody else uses ResultText",
              store.users_of("AlphabetLogic.ResultText(int,int)") == ["N1.2"])
        ev = [(e["node"], e["station"], e["outcome"], e["reason_code"]) for e in store.events()]
        check("events: inspection refused the split (CONTRACT_MISMATCH) and N1.1 (NOT_OWNER); approval logged",
              ("N1", "inspection", "FAIL", "CONTRACT_MISMATCH") in ev and ("N1.1", "inspection", "FAIL", "NOT_OWNER") in ev
              and ("N1", "approval", "APPROVED", "") in ev, ev)
        check("events: N1.2 failed the check (CHECK_FAILED), then passed; the level gate passed",
              ("N1.2", "check", "FAIL", "CHECK_FAILED") in ev and ev.count(("N1.2", "check", "PASS", "")) == 1
              and ev[-1] == ("N1", "level gate", "PASS", ""), ev)
        check(f"(1.3.0) coverage: the three parts confirm all {len(ALL_R)} rules of the design document between them "
              "(coverage PASS, nothing asked)", ("N1", "coverage", "PASS", "") in ev
              and not any("COVERAGE:" in s for s in said), ev[-3:])
        check("model swaps only at batch boundaries: Qwen -> Gemma -> Qwen -> Gemma = 3", res["swaps"] == 3, res)
        check("no model signed off its own work (every PASS of a check is by the checker)",
              all(e["model"] == G for e in store.events() if e["station"] == "check"))
        check("the tree file is in the data folder's projects, not in code\\",
              (TMP / "projects" / "aa_tree" / "tree.db").exists() and not list(HERE.rglob("tree.db")))
        check("a second run without --continue is refused (resume only when you say so)",
              quiet(planner("aa_tree")[0].run)["result"] == "EXISTS")

        # ========================================================== 4. top outline rejected
        print("4. the top outline rejected")
        script("reject", GOLDEN[1:2])
        tp, store, said = planner("aa_reject", approve=lambda t: False)
        res = quiet(tp.run)
        check("R: result REJECTED, no children stored, top node still NEW",
              res["result"] == "REJECTED" and store.children("N1") == [] and store.row("N1")["status"] == "NEW", res)
        check("the outline shown for approval names the parts and the owners",
              any("AlphabetWindow" in s and "owns:" in s for s in said))
        check("(review fix) after R the message says how to get a new split: --continue", "--continue" in res["message"],
              res)

        # ========================================================== 5. the same problem twice
        print("5. the same problem twice: early stop")
        same = GOLDEN[1:2] + [GOLDEN[3], GOLDEN[4], GOLDEN[5], GOLDEN[6], GOLDEN[7], GOLDEN[8],
                               {"model": Q, "match": "5 seconds", "reply": spec(WINDOW, WINDOW_ACC)},
                               {"model": G, "match": "check N1.2", "reply": verdict(False, "CHECK_FAILED",
                                                                                    WINDOW_PROBLEM + ".", "", part="window")}]
        script("same", same)
        tp, store, said = planner("aa_same")
        res = quiet(tp.run)
        ev = [(e["node"], e["outcome"], e["reason_code"]) for e in store.events()]
        check("N1.2 ESCALATED with REPEATED_PROBLEM after 2 tries (not the cap of 5)",
              store.row("N1.2")["status"] == "ESCALATED" and store.row("N1.2")["tries"] == 2
              and ("N1.2", "ESCALATED", "REPEATED_PROBLEM") in ev, ev)
        check("the level stays open: result ESCALATED, top node not PASSED",
              res["result"] == "ESCALATED" and store.row("N1")["status"] != "PASSED", res)

        # (CR 59; 1.3.0) a checker PASS that answers one of the part's numbers twice (and so leaves one out) is a
        # counted slip, then checked again (a plain skip is refused by the narrowed form itself)
        bad_pass = {"model": G, "match": "check N1.1",
                    "reply": dict(verdict(True, rules=R_LOGIC), acceptance=lines("A", LOGIC_ACC[:4]) + lines("A", LOGIC_ACC[:1]))}
        script("slip", GOLDEN[1:2] + [GOLDEN[3], GOLDEN[4], GOLDEN[5], bad_pass,
                                      {"model": G, "match": "check N1.2", "reply": verdict(True, part="window", rules=R_WINDOW)},
                                      GOLDEN[8], GOLDEN[6]])
        tp, store, said = planner("aa_slip")
        res = quiet(tp.run)
        ev = [(e["node"], e["station"], e["outcome"], e["reason_code"]) for e in store.events()]
        check("(1.3.0) a checker PASS that answers A1 twice is a MODEL_SLIP (1 try), checked again, then PASSED",
              res["result"] == "PASSED" and store.row("N1.1")["tries"] == 1 and PL.current().left() == 0
              and ("N1.1", "check", "FAIL", "MODEL_SLIP") in ev, (res, ev))

        # (CR 59, review) the verdict of the LINES in the planner: (c) a FAIL with every line ok PASSES, noted;
        # (a) a PASS with a line not ok FAILS as CHECK_FAILED and the maker gets the failed line; (b) hint NONE dropped
        overruled = dict(verdict(False, "NONE", "the part adds the methods NextLetter and Sum", "NONE", rules=R_LOGIC),
                         acceptance=lines("A", LOGIC_ACC))
        lines_fail = dict(verdict(True, "NONE", "", "NONE", part="window", rules=R_WINDOW),
                          acceptance=lines("A", WINDOW_ACC, False, "the 9 lines are not named"))
        script("by_lines", [GOLDEN[1], GOLDEN[3], GOLDEN[4], GOLDEN[5],
                            {"model": G, "match": "check N1.1", "reply": overruled},
                            {"model": G, "match": "check N1.2", "reply": lines_fail},
                            {"model": G, "match": "check N1.3", "reply": verdict(True, part="program", rules=R_PROGRAM)},
                            {"model": Q, "match": "A5 (writes the 9 event lines in order): the 9 lines are not named",
                             "reply": spec(WINDOW, WINDOW_ACC_FIXED)},
                            {"model": G, "match": "check N1.2", "reply": verdict(True, part="window_fixed", rules=R_WINDOW)}])
        tp, store, said = planner("aa_by_lines")
        res = quiet(tp.run)
        evs = store.events()
        n11 = [e for e in evs if e["node"] == "N1.1" and e["station"] == "check"]
        n12 = [e for e in evs if e["node"] == "N1.2" and e["station"] == "check"]
        check("(CR 59) a FAIL whose lines are all ok PASSES by the lines; the event notes the mismatch; the screen "
              "shows it in one plain line",
              store.row("N1.1")["status"] == "PASSED" and n11 and n11[0]["outcome"] == "PASS"
              and "the checker said FAIL, its lines say PASS" in n11[0]["detail"]
              and any("the checker wrote FAIL" in s and "passes by the lines" in s for s in said), (n11, said[-12:]))
        check("(CR 59) a PASS with a line not ok FAILS as CHECK_FAILED; the maker got the failed line (the script's "
              "re-specify answer matched it); no '(hint: NONE)'",
              res["result"] == "PASSED" and n12 and n12[0]["outcome"] == "FAIL" and n12[0]["reason_code"] == "CHECK_FAILED"
              and "A5 (writes the 9 event lines in order): the 9 lines are not named" in n12[0]["detail"]
              and "hint: NONE" not in n12[0]["detail"]
              and PL.current().left() == 0, (res, n12))

        bad_split = dict(GOLDEN[0], match="split N1")
        script("same_split", [bad_split, bad_split])
        res = quiet(planner("aa_same_split")[0].run)
        script("same_split2", [])
        tp, store, said = planner("aa_same_split")
        res2 = quiet(tp.run, go_on=True)
        check("a top split that waits for you stays ESCALATED on --continue (an empty level never passes)",
              res["result"] == "ESCALATED" and res2["result"] == "ESCALATED" and store.row("N1")["status"] == "ESCALATED",
              (res, res2))

        # (1.4.0) a wrong copy in a checker answer: a counted slip (BAD_FORM), the part is checked again
        wrong_copy = {"model": G, "match": "check N1.1",
                      "reply": dict(verdict(True, rules=R_LOGIC),
                                    parent_rules=[{"id": R_LOGIC[0], "text": RULE_TEXT[R_LOGIC[0]][:10], "ok": True,
                                                   "note": ""}])}
        script("copy", GOLDEN[1:2] + [GOLDEN[3], GOLDEN[4], GOLDEN[5], wrong_copy,
                                      {"model": G, "match": "check N1.2", "reply": verdict(True, part="window",
                                                                                           rules=R_WINDOW)},
                                      GOLDEN[8], GOLDEN[6]])
        tp, store, said = planner("aa_copy")
        res = quiet(tp.run)
        evc = [e for e in store.events() if e["node"] == "N1.1" and e["station"] == "check"]
        check("(1.4.0) a checker answer with a cut copy of a rule is a counted slip (BAD_FORM, the copy named), "
              "checked again, then PASSED", res["result"] == "PASSED" and store.row("N1.1")["tries"] == 1
              and evc and evc[0]["reason_code"] == "BAD_FORM" and "copied text is not the line's text" in evc[0]["detail"]
              and PL.current().left() == 0, (res, [(e["outcome"], e["reason_code"]) for e in evc]))

        # (1.3.0) the coverage check: the parts confirm only part of the rules
        thin = [dict(a, reply=dict(a["reply"], parent_rules=[{"id": ALL_R[0], "text": RULE_TEXT[ALL_R[0]], "ok": True,
                                                                        "note": ""}]))
                if a.get("model") == G and a["reply"]["verdict"] == "PASS" else a for a in GOLDEN]
        script("thin_ok", thin)
        tp, store, said = planner("aa_thin_ok", approve=lambda t: True)
        res = quiet(tp.run)
        ev = [(e["node"], e["station"], e["outcome"], e["reason_code"]) for e in store.events()]
        check("(1.3.0) rules no part confirmed are listed for the user; A = fine: the level closes, logged ACCEPTED",
              res["result"] == "PASSED" and ("N1", "coverage", "ACCEPTED", "") in ev
              and any("COVERAGE:" in s and f"{ALL_R[-1]}  " in s for s in said), (res, ev[-3:]))
        script("thin_missing", thin)
        tp, store, said = planner("aa_thin_missing", approve=lambda t: t != "coverage")
        res = quiet(tp.run)
        ev = [(e["node"], e["station"], e["outcome"], e["reason_code"]) for e in store.events()]
        check("(1.3.0) R = missing: the level stays open (ESCALATED, NOT_COVERED), the parts stay PASSED",
              res["result"] == "ESCALATED" and ("N1", "coverage", "ESCALATED", "NOT_COVERED") in ev
              and store.row("N1")["status"] != "PASSED" and "--continue" in res["message"]
              and all(store.row(f"N1.{i}")["status"] == "PASSED" for i in (1, 2, 3)), (res, ev[-3:]))

        # ========================================================== 6. machine stop and --continue
        print("6. a machine stop in the middle, then --continue")
        script("stop", GOLDEN[1:2] + [GOLDEN[3], {"model": Q, "fail": "NETWORK"}])
        tp, store, said = planner("aa_stop")
        res = quiet(tp.run)
        check("STOPPED on the network failure; N1.1 done, N1.2 untouched and nothing counted",
              res["result"] == "STOPPED" and store.row("N1.1")["status"] == "SPECIFIED"
              and store.row("N1.2")["status"] == "NEW" and store.row("N1.2")["tries"] == 0, res)
        check("without --continue the next run is refused", quiet(planner("aa_stop")[0].run)["result"] == "EXISTS")
        script("stop2", [GOLDEN[4], GOLDEN[5], GOLDEN[6],
                         {"model": G, "match": "check N1.2", "reply": verdict(True, part="window", rules=R_WINDOW)},
                         GOLDEN[8]])
        res = quiet(planner("aa_stop")[0].run, go_on=True)
        check("with --continue it finishes without a new split (5 answers used, result PASSED)",
              res["result"] == "PASSED" and PL.current().left() == 0, res)

        script("swap", GOLDEN[1:2] + [GOLDEN[3], {"model": Q, "fail": "NETWORK"}])
        quiet(planner("aa_swap")[0].run)
        res = quiet(planner("aa_swap", maker=CHECKER, checker=MAKER)[0].run, go_on=True)
        check("--continue with the maker as the new checker is refused (N1.1 was made by it)",
              res["result"] == "STOPPED" and "N1.1" in res["message"], res)

        # ========================================================== 7. maker and checker differ
        print("7. no model checks its own work")
        try:
            planner("aa_same_model", checker=MAKER)
            check("a planner with the same model as maker and checker is refused", False)
        except ValueError:
            check("a planner with the same model as maker and checker is refused", True)

        # ========================================================== 8. model profiles (CR 55, after CR 53)
        print("8. model profiles, the switch step and the design document (CR 55)")
        check("the switch step ran before the first call and at each of the 3 swaps: maker, checker, maker, checker",
              golden_switches == [MAKER.name, CHECKER.name, MAKER.name, CHECKER.name], golden_switches)
        mk = [b for n, b in golden_sent if n == MAKER.name]
        ck = [b for n, b in golden_sent if n == CHECKER.name]
        check("every maker request carries the maker profile's model, window, thinking and temperature",
              len(mk) == 7 and all(b["model"] == Q and b["options"]["num_ctx"] == MAKER.num_ctx and b.get("think") is True
                                   and b["options"]["temperature"] == MAKER.temperature for b in mk), mk[:1])
        check("every checker request carries the checker profile's settings: its model, window 4096, temperature "
              "0.1 and no 'think' (the profile's think is null: not sent)",
              len(ck) == 4 and all(b["model"] == G and b["options"]["num_ctx"] == 4096 and "think" not in b
                                   and b["options"]["temperature"] == 0.1 for b in ck), ck[:1])
        text = lambda b: " ".join(str(m.get("content") or "") for m in b.get("messages") or [])
        spec_q = [b for b in mk if "specify N1." in text(b)]
        check("Specify of the parts under the top node gets the design document; (1.3.0) Check gets it as numbered "
              "rules (R<chapter>.<n>) and the part's lines numbered A1..",
              spec_q and ck and all("THE DESIGN DOCUMENT" in text(b) for b in spec_q)
              and all("THE PARENT'S RULES (the design document, cut into one numbered rule per sentence" in text(b)
                      and f"{ALL_R[-1]}  " in text(b) and "A1  " in text(b) for b in ck))
        script("switch_fail", GOLDEN[1:2] + GOLDEN[3:6])
        tp, store, said = planner("aa_switch_fail", fail_switch=True)
        res = quiet(tp.run)
        check("a failed model switch before the check batch STOPS the run; nothing counted, the parts stay SPECIFIED",
              res["result"] == "STOPPED" and "MODEL_SWITCH" in res["message"]
              and all(store.row(f"N1.{i}")["status"] == "SPECIFIED" and store.row(f"N1.{i}")["tries"] == 0
                      for i in (2, 3)), res)
        cp = tree_plan.choose_profiles
        check("tree_plan: by default the maker is the local_planner role's profile, the checker the checker role's",
              [p.name for p in cp()] == ["make-a", "check-b"])
        check("tree_plan: --use checker=PROFILE and --maker PROFILE choose other profiles for one run",
              [p.name for p in cp(["checker=check-c"])] == ["make-a", "check-c"]
              and [p.name for p in cp(None, maker="code-a")] == ["code-a", "check-b"])
        refused = []
        for args in ((["coder=code-a"], "", ""), (["checker=nope"], "", ""), (["checker=check-c"], "", "check-b"),
                     (None, "", "cloud-1")):
            try:
                cp(*args)
                refused.append(False)
            except tree_plan._MP.ProfileError:
                refused.append(True)
        check("tree_plan refuses: a role it does not use, an unknown profile, the checker chosen twice, a cloud "
              "profile as checker", refused == [True] * 4, refused)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = tree_plan.main(["tree_plan", str(REAL_DATA / "DD" / "alphabet_adder.md"), "--project", "aa_same_profiles",
                                 "--checker", "code-a"])
        check("tree_plan refuses two profiles of the same model (make-a and code-a are both maker-a:7b)",
              rc == 1 and "No model checks its own work" in out.getvalue(), out.getvalue()[-300:])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = tree_plan.main(["tree_plan", "--project", "aa_never_made", "--show"])
        check("(review fix) tree_plan --show of a project without a tree says so and creates nothing",
              rc == 0 and "no tree yet" in out.getvalue() and not (cfg.PROJECTS_DIR / "aa_never_made").exists(),
              out.getvalue()[-300:])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = tree_plan.main(["tree_plan", "DD\\no_such_design.md", "--project", "aa_no_design"])
        check("(review fix) a design document that is not found: a plain [STOP], nothing made",
              rc == 1 and "[STOP] design document not found" in out.getvalue()
              and not (cfg.PROJECTS_DIR / "aa_no_design").exists(), out.getvalue()[-300:])
    except Exception as e:                                   # a crash is a FAIL, not a traceback
        import traceback
        check("the check ran to the end", False, f"{type(e).__name__}: {e}\n{traceback.format_exc()}")
    finally:
        cfg.PRACTICE_SCRIPT = saved

    if "--write-example" in sys.argv:
        out = REAL_DATA / "practice" / "alphabet_adder_tree.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        real = tree_plan._MP.load(REAL_DATA / "model_profiles.json")           # (1.1.0) YOUR list's models
        names = {Q: real.one("local_planner").model, G: real.one("checker").model}
        answers = [dict(a, model=names[a["model"]]) if a.get("model") in names else a for a in GOLDEN]
        out.write_text(json.dumps({"about": "The golden practice run of check_tree_two_level.py: alphabet_adder as a "
                                            "two-level tree (one refused split, one inspection failure, one checker "
                                            "failure, all passed in the end). The models are those of the "
                                            "local_planner and checker roles in data\\model_profiles.json.",
                                   "answers": answers}, indent=1),
                       encoding="utf-8")
        print(f"\nWrote {out}")

    failed = [r for r in RESULTS if not r[1]]
    print()
    if failed:
        print(f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
    else:
        print(f"ALL {len(RESULTS)} CHECKS PASSED")
    try:
        shutil.rmtree(TMP)
    except Exception:
        print(f"(could not remove the temporary folder {TMP}; it is safe to delete)")
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_tree_two_level", main))

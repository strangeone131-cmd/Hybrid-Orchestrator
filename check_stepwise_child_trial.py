r"""check_stepwise_child_trial.py - self-check of stepwise_child_trial.py (level 3 step by step, CR 158).

VERSION 1.4.0  (2026-12-19, CR 174)

Runs with NO Pinky and writes NOTHING: a stand-in client answers each step; the draft test file
branch_to_children_low_letters_v1 is only read; run_branch is called directly.
  1. the test loads (its level 1 checked; the branch, the steps); THE BRANCH block shows the job, checks, uses,
     provides and open point; the outside places are the branch's own non-Shared sources
  2. a whole run: every call starts with the same design-document block AND branch block (up to its open-point line,
     which shows the rules once they are decided); the design rules become
     D1, D2 ... and are assigned like requirements; the children pass the code checks; code writes the giver's
     provides for a sibling use; the branch's provides land on the chosen child; every job carries its requirements
     and rules word for word; a child with nothing is dropped
  3. the code checks refuse: a child named like the branch or a level 2 sibling; a branch provide no child gives; a
     sibling use without its provide; more than 8 design rules (form); questions end the run; a machine problem is
     raised; a branch without an open point makes no design call
  4. the cold-run fixes (1.1.0): after the design step every call's branch block shows D1, D2 with their texts and
     the open point as decided; step P names the taken names and a taken name is refused AT step P and repaired;
     step I gives each thing the branch takes from outside to a child (and a missing one is refused); step B offers
     only the Shared numbers the branch relies on
  5. (1.2.0) a number the model put before a rule is taken off ("R1 Order: x", "1. x", "D3: x"), a rule that starts
     with a value is kept ("10 ticks ..."); a child that gives to no one gets step U and the picked child uses what
     it makes; such a child is refused by the code checks on v2 and not on v1 (no step U there); v1 still loads
  6. (1.3.0) given rules: no design call; they become D1, D2 word for word and are assigned; every call reads them
     as given, not to be changed; a bad given_rules list is refused at load; the test v3 loads with 8 given rules
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_stepwise_child_trial.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.4.0  2026-12-19  (CR 174) part 7: circles (step B, step U, the code checks).
1.3.0  2026-12-18  (CR 168) part 6 (given rules).
1.2.0  2026-12-17  (CR 161) part 5; draft v2 is the default test.
1.1.0  2026-12-17  (CR 159) part 4; the stand-in answers step I.
1.0.0  2026-12-17  new (CR 158).
"""

import sys
import copy
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import stepwise_child_trial as CT                       # noqa: E402
from check_stepwise_branch_trial import StandIn, check, RESULTS   # noqa: E402
from local_planner_client import PlannerError           # noqa: E402


def script(test):
    b = test["branch"]
    s = {
        "design": {"rules": ["A letter whose next step breaks S.8 or S.9 tries the other diagonal or straight step that "
                             "still brings it closer.", "If none, it waits one tick."]},
        "plan": {"branches": [{"name": "StepChooser", "job": "chooses each letter's step"},
                              {"name": "TickRunner", "job": "runs one tick in the order A, B, C, D"},
                              {"name": "Unused", "job": "nothing"}], "questions": []},
        "assign": {"branches": ["StepChooser"]},
        "check": {"branches": ["TickRunner"]},
        "out": {"branches": ["TickRunner"]},
        "in": {"branches": ["StepChooser", "TickRunner"]},
        "child StepChooser": {"uses": [{"what": "no touching", "where": "S.8"}], "size": "leaf"},
        "child TickRunner": {"uses": [{"what": "the chosen step", "where": "StepChooser"}], "size": "leaf"},
    }
    s["assign C4.6"] = {"branches": ["TickRunner"]}
    s["assign C4.7"] = {"branches": ["TickRunner"]}
    return s


def main() -> int:
    print(f"check_stepwise_child_trial 1.4.0 - stepwise_child_trial {CT.TRIAL_VERSION}")
    test = CT.load(CT.DEFAULT_TEST)
    b = test["branch"]
    texts = test["_texts"]
    # ------------------------------------------------------------ 1. the test
    bb = CT.branch_block(test)
    check("the draft level 3 test loads (level 1 checked)", test["name"] == CT.DEFAULT_TEST)
    check("THE BRANCH block shows job, checks, uses, provides and open point",
          b["job"] in bb and all(a in bb for a in b["acceptance"]) and "(from C1)" in bb and "(to C2)" in bb
          and "how a letter avoids" in bb)
    check("the outside places are the branch's own non-Shared sources", CT.outside_sources(test) ==
          [w for w in dict.fromkeys(u["where"] for u in b["uses"]) if not w.startswith("S.")])
    # ------------------------------------------------------------ 2. a whole run
    cl = StandIn(script(test))
    run = CT.run_branch(cl, test, 5, repairs=0)
    check("the run passes the level 3 code checks", run["kind"] == "branches", str(run["problems"]))
    first = cl.calls[0]["prompt"]
    prefix = first[:first.index("Its open point: ")]
    check("every call starts with the same design-document and branch block (up to its open-point line)",
          prefix.startswith("THE DESIGN DOCUMENT") and bb.split("Its open point: ")[0] in prefix
          and all(c["prompt"].startswith(prefix) for c in cl.calls))
    steps = [c["step"] for c in cl.calls]
    n_req = len(b["covers"]) + 2
    check("the calls: design, plan, one assign per requirement and rule, one per check, one per provide, one per child",
          steps[0] == "design" and steps[1] == "plan" and sum(s.startswith("assign") for s in steps) == n_req
          and sum(s.startswith("check") for s in steps) == len(b["acceptance"])
          and sum(s.startswith("out") for s in steps) == len(b["provides"])
          and sum(s.startswith("child") for s in steps) == 2, str(steps))
    check("the design rules become D1 and D2 and are assigned", "assign D1" in steps and "assign D2" in steps
          and run["requirements"]["D2"] == "If none, it waits one tick.")
    kids = {k["name"]: k for k in run["reply"]["branches"]}
    check("the child with nothing is dropped", run["dropped"] == ["Unused"] and "Unused" not in kids)
    check("code wrote StepChooser provides 'the chosen step' to TickRunner",
          {"what": "the chosen step", "where": "TickRunner"} in kids["StepChooser"]["provides"])
    check("the branch's provides land on the chosen child", all(p in kids["TickRunner"]["provides"]
                                                               for p in b["provides"]))
    check("every job carries its requirements and rules word for word", all(
        f"{r} {run['requirements'][r]}" in k["job"] for k in kids.values() for r in k["covers"])
          and f"C4.6 {texts['C4.6']}" in kids["TickRunner"]["job"])
    tgt = [u for u in b["uses"] if u["where"] == "CentreTargets"][0]
    check("step I gave the branch's outside things to the chosen children", tgt in kids["TickRunner"]["uses"]
          and tgt in kids["StepChooser"]["uses"])
    # ------------------------------------------------------------ 3. refusals
    reply = copy.deepcopy(run["reply"])
    reply["branches"][0]["name"] = b["name"]
    check("a child named like the branch is refused", any("branch's own" in p for p in
                                                          CT.check_children(reply, test, list(run["requirements"]))))
    reply = copy.deepcopy(run["reply"])
    reply["branches"][0]["name"] = test["level2_siblings"][0]
    check("a child named like a level 2 sibling is refused", any("level 2 sibling" in p for p in
                                                                 CT.check_children(reply, test, list(run["requirements"]))))
    reply = copy.deepcopy(run["reply"])
    for k in reply["branches"]:
        k["provides"] = [p for p in k["provides"] if p["where"] != "C2"]
    check("a branch provide that no child gives is refused", any("no child does" in p for p in
                                                                 CT.check_children(reply, test, list(run["requirements"]))))
    reply = copy.deepcopy(run["reply"])
    for k in reply["branches"]:
        k["provides"] = [p for p in k["provides"] if p["where"] != "TickRunner"]
    check("a sibling use without its provide is refused", any("provides nothing to it" in p for p in
                                                              CT.check_children(reply, test, list(run["requirements"]))))
    sc = script(test)
    sc["design"] = {"rules": [f"rule {i}" for i in range(9)]}
    run = CT.run_branch(StandIn(sc), test, 1, repairs=0)
    check("more than 8 design rules are refused", run["kind"] == "refused" and run["problems"][0].startswith("step design"))
    sc = script(test)
    sc["plan"] = {"branches": [], "questions": ["which method?"]}
    run = CT.run_branch(StandIn(sc), test, 1, repairs=0)
    check("questions end the run as 'questions'", run["kind"] == "questions")
    sc = script(test)
    sc["out"] = PlannerError("NO_PINKY", "away")
    try:
        CT.run_branch(StandIn(sc), test, 1, repairs=0)
        check("a machine problem is raised", False)
    except PlannerError as e:
        check("a machine problem is raised", e.kind == "NO_PINKY")
    t2 = dict(test)
    t2["branch"] = dict(b, open_point="")
    cl = StandIn(script(test))
    run = CT.run_branch(cl, t2, 1, repairs=0)
    check("a branch without an open point: no design call, the run passes",
          run["kind"] == "branches" and not any(c["step"] == "design" for c in cl.calls), str(run["problems"]))
    # ------------------------------------------------------------ 4. the cold-run fixes (1.1.0)
    sc = script(test)
    sc["plan"] = [{"branches": [{"name": "CentreTargets", "job": "x"}, {"name": "TickRunner", "job": "y"}],
                   "questions": []}, script(test)["plan"]]
    cl = StandIn(sc)
    run = CT.run_branch(cl, test, 1, repairs=1)
    plans = [c for c in cl.calls if c["step"] == "plan"]
    check("a taken name is refused at step P and repaired there", run["kind"] == "branches" and len(plans) == 2
          and "the name 'CentreTargets' is taken" in plans[1]["prompt"], str(run["problems"]))
    check("step P names the taken names", "which are taken: Phase2Mover, CentreTargets" in plans[0]["prompt"])
    after = [c["prompt"] for c in cl.calls if c["step"] != "design"]
    check("after D every call shows the rules with their texts and the open point as decided",
          all("Its open point: DECIDED" in x and "- D2 If none, it waits one tick." in x for x in after)
          and "Its open point: Open for the developer" in cl.calls[0]["prompt"])
    reply = copy.deepcopy(run["reply"])
    for k in reply["branches"]:
        k["uses"] = [u for u in k["uses"] if u["where"] != "C3"]
    check("a thing the branch takes that no child takes is refused", any(
        "but no child does" in p and "from C3" in p for p in CT.check_children(reply, test, list(run["requirements"]))))
    sc = script(test)
    sc["child StepChooser"] = {"uses": [{"what": "the program kind", "where": "S.1"}], "size": "leaf"}
    run = CT.run_branch(StandIn(sc), test, 1, repairs=0)
    check("step B refuses a Shared number the branch does not rely on (S.1)", run["kind"] == "refused"
          and run["problems"][0].startswith("step child StepChooser"), str(run["problems"]))
    check("the Shared numbers offered are the branch's own", CT.shared_used(test) ==
          [u["where"] for u in b["uses"] if u["where"].startswith("S.")])
    # ------------------------------------------------------------ 5. rule numbers and step U (1.2.0)
    check("a number before a rule is taken off", [CT.clean_rule(x) for x in
          ("R1 Order: in turn", "1. One tick", "D3: x y", "Rule 4) z")] == ["Order: in turn", "One tick", "x y", "z"])
    check("a rule that starts with a value is kept", CT.clean_rule("10 ticks is the most") == "10 ticks is the most")
    sc = script(test)
    sc["design"] = {"rules": ["R1 First: a letter tries its own step.", "2. If none, it waits one tick."]}
    sc["child TickRunner"] = {"uses": [], "size": "leaf"}
    sc["used StepChooser"] = {"branches": ["TickRunner"]}
    cl = StandIn(sc)
    run = CT.run_branch(cl, test, 1, repairs=0)
    check("the design rules are stored without the model's numbers", run["requirements"]["D1"] ==
          "First: a letter tries its own step." and run["requirements"]["D2"] == "If none, it waits one tick.")
    kids = {k["name"]: k for k in run["reply"]["branches"]} if run["kind"] == "branches" else {}
    check("a child that gives to no one gets step U; the picked child uses what it makes",
          run["kind"] == "branches" and [c["step"] for c in cl.calls].count("used StepChooser") == 1
          and any(u["where"] == "StepChooser" and u["what"].startswith("what StepChooser makes:")
                  for u in kids["TickRunner"]["uses"]) and kids["StepChooser"]["provides"], str(run["problems"]))
    reply = copy.deepcopy(run["reply"])
    for k in reply["branches"]:
        k["provides"] = [x for x in k["provides"] if x["where"] != "TickRunner"]
    check("a child that gives to no one is refused on v2", any("StepChooser gives to no one" in p for p in
                                                             CT.check_children(reply, test, list(run["requirements"]))))
    v1 = CT.load("branch_to_children_low_letters_v1")
    check("v1 still loads and has no step U; there it is not refused", "used" not in v1["steps"] and not any(
        "gives to no one" in p for p in CT.check_children(reply, v1, list(run["requirements"]))))
    # ------------------------------------------------------------ 6. given rules (1.3.0, CR 168)
    tg = copy.deepcopy(test)
    tg["branch"]["given_rules"] = ["1. Letters decide in the order A, B, C, D.", "If no step is safe, it waits."]
    sc = script(test)
    sc["design"] = {"rules": ["SHOULD NOT BE ASKED"]}
    cl = StandIn(sc)
    run = CT.run_branch(cl, tg, 1, repairs=0)
    check("given rules: no design call, the run passes", run["kind"] == "branches"
          and not any(c["step"] == "design" for c in cl.calls), str(run["problems"]))
    check("given rules become D1, D2 word for word (a leading number taken off) and are assigned",
          run["requirements"].get("D1") == "Letters decide in the order A, B, C, D."
          and run["requirements"].get("D2") == "If no step is safe, it waits."
          and "assign D1" in [c["step"] for c in cl.calls] and run["decisions"].get("design_given") is True)
    check("every call shows the given rules as given, not to be changed", all(
        "Its open point: DECIDED already: a known method" in c["prompt"] and "given, not to be changed" in c["prompt"]
        and "- D2 If no step is safe, it waits." in c["prompt"] for c in cl.calls))
    for bad in ([], "a rule", ["x"] * 9, ["ok", "  "]):
        tb = copy.deepcopy(test)
        tb["branch"]["given_rules"] = bad
        CT.BT.load_test, keep = (lambda name, _t=tb: copy.deepcopy(_t)), CT.BT.load_test
        try:
            CT.load("any")
            check(f"bad given_rules {bad!r:.20} are refused at load", False)
        except CT.BT.TrialError as e:
            check(f"bad given_rules {bad!r:.20} are refused at load", "given_rules" in str(e))
        finally:
            CT.BT.load_test = keep
    v3 = CT.load("branch_to_children_low_letters_v3")
    check("v3 loads with Claude's 8 given rules (run 3 of 2026-12-18)", len(CT.given_rules(v3)) == 8)
    # ------------------------------------------------------------ 7. circles (1.4.0, CR 174)
    sc = script(test)
    sc["child StepChooser"] = {"uses": [{"what": "the tick", "where": "TickRunner"}], "size": "leaf"}
    cl = StandIn(dict(sc))
    run = CT.run_branch(cl, test, 1, repairs=2)
    check("step B: a use that closes a circle is sent back; the same answer again fails the node", run["kind"] == "refused"
          and "StepChooser already needs TickRunner" in run["problems"][0]
          and sum(c["step"] == "child TickRunner" for c in cl.calls) == 2, str(run["problems"]))
    sc["child TickRunner"] = [{"uses": [{"what": "the chosen step", "where": "StepChooser"}], "size": "leaf"},
                              {"uses": [], "size": "leaf"}]
    sc["out"] = {"branches": ["StepChooser", "TickRunner"]}       # so that StepChooser is not built for no one
    run = CT.run_branch(StandIn(sc), test, 1, repairs=2)
    check("step B: left out on the repair try, the node passes", run["kind"] == "branches", str(run["problems"]))
    sc = script(test)
    sc["plan"] = {"branches": [{"name": "Picker", "job": "picks"}, {"name": "Waiter", "job": "waits"},
                               {"name": "TickRunner", "job": "runs"}], "questions": []}
    sc["assign"] = {"branches": ["Picker"]}
    sc["assign C4.5"] = {"branches": ["Waiter"]}
    sc["in"] = {"branches": ["TickRunner"]}
    sc["child Picker"] = {"uses": [], "size": "leaf"}
    sc["child Waiter"] = {"uses": [{"what": "the safe step", "where": "Picker"}], "size": "leaf"}
    sc["child TickRunner"] = {"uses": [], "size": "leaf"}
    sc["used Waiter"] = [{"branches": ["Picker"]}, {"branches": ["TickRunner"]}]
    cl = StandIn(sc)
    run = CT.run_branch(cl, test, 1, repairs=1)
    kids = {k["name"]: k for k in (run.get("reply") or {}).get("branches") or []}
    check("step U does not offer a child the unused child needs itself (the circle of 2026-12-18 21:04)",
          run["kind"] == "branches" and sum(c["step"] == "used Waiter" for c in cl.calls) == 2
          and any(u["where"] == "Waiter" for u in kids["TickRunner"]["uses"]) and not kids["Picker"]["uses"],
          str(run["problems"]))
    reply = copy.deepcopy(run["reply"])
    by = {k["name"]: k for k in reply["branches"]}
    by["Picker"]["uses"].append({"what": "x", "where": "Waiter"})
    by["Waiter"]["provides"].append({"what": "x", "where": "Picker"})
    check("the code checks refuse a circle", any(p.startswith("a circle: ") for p in
                                                 CT.check_children(reply, test, list(run["requirements"]))))
    ok = all(RESULTS)
    print(f"\n{'ALL' if ok else 'NOT ALL'} {len(RESULTS)} CHECKS {'PASSED' if ok else 'PASSED - see FAIL above'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

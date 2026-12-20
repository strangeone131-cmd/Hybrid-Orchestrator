r"""check_stepwise_branch_trial.py - self-check of stepwise_branch_trial.py (the level 2 test step by step, CR 153).

VERSION 1.6.0  (2026-12-19, CR 174)

Runs with NO Pinky and writes NOTHING: a stand-in client answers each step; the real test and level 1 document are
only read; run_chapter is called directly (no result files).
  1. level 1 read by code: the Acceptance line split into checks (C1 3, C2 1, C3 4, C4 4, a lead-in kept with each);
     the open point with its Must still hold (C1, C4) and none for C2, C3
  2. a whole C4 run: every call starts with the same system text and design-document block (prompt cache); the
     assembled answer passes branch_trial's own code checks; a sibling use makes code write the giver's provides
     (B3); requirement texts, checks and the open point are copied word for word; a branch with no requirement is
     dropped; repeated picks and a branch using itself are cleaned
  3. repairs: a refused reply goes back with its problems and passes on the next try; the same problems twice stop
     the step and the run fails at that step; questions in the plan end the run as 'questions'; a machine problem
     is raised; a chapter with no open point makes no open-point call
  5. the cold-run fixes (1.2.0): every job carries its covered requirements word for word; step 6 shows the decided
     chapter links and may name another chapter; a use already linked in step 5 is kept once
  6. the second cold-run fixes (1.3.0): step 6 allows only the chapters on the chapter's Uses line (C1 none, C2 C1 C3
     C4, C3 C1, C4 C1 C3), says so, and a C1 branch naming C2 is refused; a Shared use equal to a chapter link's
     "what" is pointed at that chapter; v3 holds the built-in texts
  7. link directions (1.4.0): the links form offers only level 1's directions for each chapter pair (C1 provides
     only; C2 uses only; C3 uses C1, provides C2 C4; C4 uses C1 C3, provides C2); a C2 "provides" link is refused
  8. (1.5.0) the links text states the direction (C2-C3: "TAKE ... so every link is uses"; C1-C2: "GIVE ...
     provides"); a links answer of 7 is refused (cap 6); v4 holds the built-in texts, v3 differs only in step 5
  4. the step texts: the draft test files stepwise_v1 and _v2 load (their level 1 checked); v2 holds the built-in
     texts word for word, v1 differs only in step 6; a run on a test with "steps" sends the file's texts; a missing text stops
  9. (1.6.0) PARTS on v6: who builds which words, decided by code on the real requirements (C1.2, C2.2, C2.3, C3.4);
     two owners, foreign words and words left over are refused; the same thing twice ends with one builder; a piece
     reaches step 6 and the job; v1-v5 make no PARTS call; v6 differs from v5 only by the two new texts
 10. (1.6.0) circles: a step 6 use of a branch that already needs this one is refused, named and repaired
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_stepwise_branch_trial.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.6.0  2026-12-19  (CR 174) parts 9 and 10.
1.5.0  2026-12-17  (CR 160) part 8; parts 6-7 read v4 (the built-in texts).
1.4.0  2026-12-17  (CR 157) part 7.
1.3.0  2026-12-17  (CR 156) part 6.
1.2.0  2026-12-17  (CR 155) part 5; part 4 checks v2.
1.1.0  2026-12-17  (CR 154) part 4: the step texts from the test file.
1.0.0  2026-12-17  new (CR 153).
"""

import sys
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import stepwise_branch_trial as SW                      # noqa: E402
import branch_trial as BT                               # noqa: E402
from local_planner_client import PlannerError           # noqa: E402

RESULTS = []


def check(name, ok, info=""):
    RESULTS.append(bool(ok))
    print(f"  {'ok  ' if ok else 'FAIL'} {len(RESULTS):2}. {name}" + (f"  ({info})" if info and not ok else ""))


class StandIn:
    """Answers by the step named in 'purpose'; a list of answers per step is used in turn."""
    def __init__(self, script):
        self.script = {k: (v if isinstance(v, list) else [v]) for k, v in script.items()}
        self.options = {}
        self.calls = []

    def generate(self, system, prompt, purpose="", json_mode=True, form=None, **kw):
        step = purpose.split(" seed ")[1].split(" ", 1)[1].rsplit(" try ", 1)[0]
        self.calls.append({"step": step, "system": system, "prompt": prompt, "seed": self.options.get("seed")})
        key = step if step in self.script else step.split(" ")[0]
        answers = self.script[key]
        a = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(a, PlannerError):
            raise a
        return {"text": json.dumps(a), "thinking": "", "seconds": 1.0, "prompt_tokens": 10, "output_tokens": 5}


def c4_script():
    return {
        "plan": {"branches": [{"name": "TargetMaker", "job": "works out the four targets"},
                              {"name": "Mover", "job": "moves the letters step by step"},
                              {"name": "Spare", "job": "nothing"}], "questions": []},
        "assign C4.1": {"branches": ["Mover"]}, "assign C4.2": {"branches": ["TargetMaker"]},
        "assign C4.3": {"branches": ["TargetMaker", "TargetMaker"]},
        "assign": {"branches": ["Mover"]},
        "check": {"branches": ["Mover"]},
        "open": {"branch": "Mover"},
        "links C1": {"links": [{"branch": "TargetMaker", "kind": "uses", "what": "w and h"}]},
        "links C3": {"links": [{"branch": "Mover", "kind": "uses", "what": "the positions after phase 1"}]},
        "links C2": {"links": [{"branch": "Mover", "kind": "provides", "what": "the phase 2 step"}]},
        "branch TargetMaker": {"uses": [{"what": "S.3 coordinates", "where": "S.3"}], "size": "leaf"},
        "branch Mover": {"uses": [{"what": "the targets", "where": "TargetMaker"},
                                  {"what": "The targets", "where": "TargetMaker"},
                                  {"what": "w and h", "where": "C1"}], "size": "split"},
    }


def main() -> int:
    print(f"check_stepwise_branch_trial 1.6.0 - stepwise_branch_trial {SW.TRIAL_VERSION}")
    test = BT.load_test("chapter_to_branches_low_letters_v4")
    texts = test["_texts"]
    # ------------------------------------------------------------ 1. level 1 read by code
    n = {c: len(SW.acceptance_checks(test, c)) for c in ("C1", "C2", "C3", "C4")}
    check("acceptance split: C1 3, C2 1, C3 4, C4 4", n == {"C1": 3, "C2": 1, "C3": 4, "C4": 4}, str(n))
    c4 = SW.acceptance_checks(test, "C4")
    check("C4's lead-in stays with every check", all(c.startswith("the logic, run without the window, with the "
                                                                  "real box size") for c in c4))
    check("C4's last check word for word", c4[-1].endswith("the same box size gives the same run twice"), c4[-1])
    check("C2's single check keeps its lead-in", SW.acceptance_checks(test, "C2")[0].startswith(
        "a run of the movement logic without the window gives, in order: phase 1 in 60 ticks"))
    op4 = SW.open_point(test, "C4")
    check("C4's open point with Must still hold", op4.startswith("Open for the developer: how a letter avoids")
          and "no endless waiting" in op4, op4)
    check("C1's open point with Must still hold", "at most 200 x 200" in SW.open_point(test, "C1"))
    check("C2 and C3 have no open point", SW.open_point(test, "C2") == "" == SW.open_point(test, "C3"))
    # ------------------------------------------------------------ 2. a whole C4 run
    sc = c4_script()
    sc["assign C4.5"] = [{"branches": ["Nobody"]}, {"branches": ["Mover"]}]      # one repair try
    cl = StandIn(sc)
    run = SW.run_chapter(cl, test, "C4", 7, repairs=2)
    check("the C4 run passes branch_trial's code checks", run["kind"] == "branches", str(run["problems"]))
    heads = {c["prompt"].split("\n\n\n")[0][:2000] for c in cl.calls}
    first = cl.calls[0]["prompt"]
    block = first[:first.index("YOUR JOB IN THIS STEP")]
    check("every call starts with the same design-document block",
          all(c["prompt"].startswith(block) for c in cl.calls) and block.startswith("THE DESIGN DOCUMENT"))
    check("every call has the same system text and the seed", all(c["system"] == cl.calls[0]["system"]
                                                                  and c["seed"] == 7 for c in cl.calls))
    steps = [c["step"] for c in cl.calls]
    check("the calls: plan, 8 assign (+1 repair), 4 check, open point, 3 links, 2 branch",
          steps.count("plan") == 1 and sum(s.startswith("assign") for s in steps) == 9
          and sum(s.startswith("check") for s in steps) == 4 and steps.count("open point") == 1
          and sum(s.startswith("links") for s in steps) == 3 and sum(s.startswith("branch") for s in steps) == 2,
          str(steps))
    rep = [c for c in cl.calls if c["step"] == "assign C4.5"]
    check("the repair try names the problem after the repair head",
          len(rep) == 2 and SW.REPAIR_HEAD in rep[1]["prompt"] and "Nobody" in rep[1]["prompt"].split(SW.REPAIR_HEAD)[1]
          and SW.REPAIR_HEAD not in rep[0]["prompt"])
    br = {b["name"]: b for b in run["reply"]["branches"]}
    check("the unassigned branch is dropped", run["dropped"] == ["Spare"] and "Spare" not in br)
    check("code wrote TargetMaker provides 'the targets' to Mover (B3)",
          {"what": "the targets", "where": "Mover"} in br["TargetMaker"]["provides"])
    check("a repeated use is kept once", sum(1 for u in br["Mover"]["uses"] if u["where"] == "TargetMaker") == 1)
    check("a repeated pick is kept once", br["TargetMaker"]["covers"] == ["C4.2", "C4.3"], br["TargetMaker"]["covers"])
    check("the four checks are copied word for word to Mover", br["Mover"]["acceptance"] == c4)
    check("a branch with no check gets its requirements, word for word",
          br["TargetMaker"]["acceptance"] == [f"requirement {r} holds exactly as written: {texts[r]}"
                                              for r in ("C4.2", "C4.3")])
    check("the open point is copied to its holder only", br["Mover"]["open_point"] == op4
          and br["TargetMaker"]["open_point"] == "")
    check("links to other chapters land as uses / provides",
          {"what": "w and h", "where": "C1"} in br["TargetMaker"]["uses"]
          and {"what": "the phase 2 step", "where": "C2"} in br["Mover"]["provides"])
    check("the readable .md text builds", "### Mover (split)" in BT.readable({
        "test": "t", "profile": "p", "time": "x", "model": "m", "profile_settings": {}, "texts": texts,
        "runs": [run]}))
    # ------------------------------------------------------------ 3. failures
    sc = c4_script()
    sc["assign C4.5"] = {"branches": ["Nobody"]}                                   # same problem every time
    cl = StandIn(sc)
    run = SW.run_chapter(cl, test, "C4", 1, repairs=4)
    check("the same problems twice: early stop, the run fails at that step",
          run["kind"] == "refused" and run["problems"][0].startswith("step assign C4.5")
          and sum(1 for c in cl.calls if c["step"] == "assign C4.5") == 2, str(run["problems"]))
    sc = c4_script()
    sc["plan"] = {"branches": [{"name": "C4", "job": "x"}], "questions": []}
    run = SW.run_chapter(StandIn(sc), test, "C4", 1, repairs=0)
    check("a branch named like a chapter is refused in the plan", run["kind"] == "refused"
          and "not one word" in run["problems"][0])
    sc = c4_script()
    sc["plan"] = {"branches": [], "questions": ["what font?"]}
    run = SW.run_chapter(StandIn(sc), test, "C4", 1, repairs=2)
    check("questions in the plan end the run as 'questions'", run["kind"] == "questions"
          and run["reply"]["questions"][0]["question"] == "what font?")
    sc = c4_script()
    sc["check"] = PlannerError("MODEL_SWITCH", "card not read")
    try:
        SW.run_chapter(StandIn(sc), test, "C4", 1, repairs=2)
        check("a machine problem is raised", False)
    except PlannerError as e:
        check("a machine problem is raised", e.kind == "MODEL_SWITCH")
    sc = {"plan": {"branches": [{"name": "Walker", "job": "phase 1 steps"}], "questions": []},
          "assign": {"branches": ["Walker"]}, "check": {"branches": ["Walker"]},
          "links": {"links": [{"branch": "Walker", "kind": "uses", "what": "w and h"}]},
          "branch Walker": {"uses": [{"what": "itself", "where": "S.6"}], "size": "leaf"}}
    sc["links C2"] = {"links": [{"branch": "Walker", "kind": "provides", "what": "the phase 1 step"}]}
    sc["links C4"] = {"links": [{"branch": "Walker", "kind": "provides", "what": "the letters at their new corners"}]}
    cl = StandIn(sc)
    run = SW.run_chapter(cl, test, "C3", 1, repairs=2)
    check("C3 (no open point): no open-point call, the run passes", run["kind"] == "branches"
          and not any(c["step"] == "open point" for c in cl.calls), str(run["problems"]))
    # ------------------------------------------------------------ 4. the step texts from the test file
    sw1 = BT.load_test("chapter_to_branches_low_letters_stepwise_v1")
    sw = BT.load_test("chapter_to_branches_low_letters_stepwise_v2")
    check("the step-by-step test files v1 and v2 load (level 1 checked)",
          sw["name"] == "chapter_to_branches_low_letters_stepwise_v2" and sw1["name"].endswith("_v1"))
    sw3_old = BT.load_test("chapter_to_branches_low_letters_stepwise_v3")
    sw3 = BT.load_test("chapter_to_branches_low_letters_stepwise_v4")
    check("v3 differs from v1 and v2 only in step 6",
          all([k for k in sw3_old["steps"] if sw3_old["steps"][k] != x["steps"][k]] == ["branch"] for x in (sw1, sw)))
    t2 = dict(sw)
    t2["steps"] = dict(sw["steps"], plan=sw["steps"]["plan"] + "\nMARKER FROM THE FILE")
    cl = StandIn(c4_script())
    SW.run_chapter(cl, t2, "C4", 1, repairs=0)
    check("a run on a test with steps sends the file's text", "MARKER FROM THE FILE" in cl.calls[0]["prompt"])
    t3 = dict(sw)
    t3["steps"] = {k: v for k, v in sw["steps"].items() if k != "links"}
    try:
        SW.step_text(t3, "links")
        check("a missing step text stops the run", False)
    except BT.TrialError:
        check("a missing step text stops the run", True)
    check("a one-call test (v4) uses the built-in texts", SW.step_text(test, "plan") == SW.T_PLAN)
    # ------------------------------------------------------------ 5. the cold-run fixes (1.2.0)
    sc = c4_script()
    sc["branch TargetMaker"] = {"uses": [{"what": "W and h", "where": "C1"}], "size": "leaf"}
    cl = StandIn(sc)
    run = SW.run_chapter(cl, sw, "C4", 2, repairs=0)
    br = {b["name"]: b for b in run["reply"]["branches"]}
    check("the cold-run run passes the code checks", run["kind"] == "branches", str(run["problems"]))
    check("every job carries its covered requirements word for word", all(
        f"{r} {texts[r]}" in b["job"] for b in br.values() for r in b["covers"]))
    check("TargetMaker's job carries C4.2's 'AB above DC' and the C4.3 formulas",
          "AB above DC" in br["TargetMaker"]["job"] and "395 - w/2" in br["TargetMaker"]["job"])
    p6 = [c["prompt"] for c in cl.calls if c["step"] == "branch Mover"][0]
    check("step 6 shows the decided chapter links", "- TargetMaker uses w and h from C1" in p6
          and "- Mover provides the phase 2 step to C2" in p6)
    check("step 6 may name another chapter", {"what": "w and h", "where": "C1"} in br["Mover"]["uses"])
    check("a use already linked in step 5 is kept once",
          sum(1 for u in br["TargetMaker"]["uses"] if u["where"] == "C1") == 1, str(br["TargetMaker"]["uses"]))
    # ------------------------------------------------------------ 6. the second cold-run fixes (1.3.0)
    src = {c: SW.source_chapters(sw3, c) for c in ("C1", "C2", "C3", "C4")}
    check("source chapters from the Uses lines: C1 none, C2 C1 C3 C4, C3 C1, C4 C1 C3",
          src == {"C1": [], "C2": ["C1", "C3", "C4"], "C3": ["C1"], "C4": ["C1", "C3"]}, str(src))
    c1 = {"plan": {"branches": [{"name": "Window", "job": "the window"}], "questions": []},
          "assign": {"branches": ["Window"]}, "check": {"branches": ["Window"]}, "open": {"branch": "Window"},
          "links": {"links": [{"branch": "Window", "kind": "provides", "what": "w and h"}]},
          "branch Window": {"uses": [{"what": "the current positions", "where": "C2"}], "size": "leaf"}}
    cl = StandIn(c1)
    run = SW.run_chapter(cl, sw3, "C1", 1, repairs=0)
    p6 = [c["prompt"] for c in cl.calls if c["step"] == "branch Window"][0]
    check("C1's step 6 says 'none for this chapter'", "Uses line (none for this chapter)" in p6)
    check("a C1 branch naming C2 as a source is refused", run["kind"] == "refused" and "branch Window" in
          run["problems"][0], str(run["problems"]))
    sc = c4_script()
    sc["branch Mover"] = {"uses": [{"what": "w and h", "where": "S.4"}], "size": "split"}
    cl = StandIn(sc)
    run = SW.run_chapter(cl, sw3, "C4", 1, repairs=0)
    br = {b["name"]: b for b in run["reply"]["branches"]}
    check("a Shared use equal to a chapter link's 'what' is pointed at that chapter",
          {"what": "w and h", "where": "C1"} in br["Mover"]["uses"] and not any(
              u["where"] == "S.4" for u in br["Mover"]["uses"]), str(br["Mover"]["uses"]))
    p6 = [c["prompt"] for c in cl.calls if c["step"] == "branch Mover"][0]
    check("C4's step 6 names its source chapters", "Uses line (C1, C3)" in p6)
    # ------------------------------------------------------------ 7. link directions (1.4.0)
    kinds = {c: {o: SW.link_kinds(sw3, c, o) for o in sw3["level1"]["chapter_links"][c]} for c in ("C1", "C2", "C3", "C4")}
    check("link directions follow level 1's Uses / Provides lines", kinds == {
        "C1": {"C2": ["provides"], "C3": ["provides"], "C4": ["provides"]},
        "C2": {"C1": ["uses"], "C3": ["uses"], "C4": ["uses"]},
        "C3": {"C1": ["uses"], "C2": ["provides"], "C4": ["provides"]},
        "C4": {"C1": ["uses"], "C3": ["uses"], "C2": ["provides"]}}, str(kinds))
    c2 = {"plan": {"branches": [{"name": "RunOrder", "job": "the run"}], "questions": []},
          "assign": {"branches": ["RunOrder"]}, "check": {"branches": ["RunOrder"]},
          "links": {"links": [{"branch": "RunOrder", "kind": "uses", "what": "the step"}]},
          "links C3": {"links": [{"branch": "RunOrder", "kind": "provides", "what": "nothing to C3"}]},
          "branch RunOrder": {"uses": [], "size": "leaf"}}
    run = SW.run_chapter(StandIn(c2), sw3, "C2", 1, repairs=0)
    check("a C2 'provides' link is refused by the form", run["kind"] == "refused" and "links C3" in run["problems"][0],
          str(run["problems"]))
    c2["links C3"] = {"links": [{"branch": "RunOrder", "kind": "uses", "what": "the phase 1 step"}]}
    run = SW.run_chapter(StandIn(c2), sw3, "C2", 1, repairs=0)
    check("C2 with 'uses' links only passes", run["kind"] == "branches", str(run["problems"]))
    # ------------------------------------------------------------ 8. the links direction text and cap (1.5.0)
    check("v4 holds the built-in texts; v3 differs from it only in step 5", sw3["steps"] == SW.BUILT_IN and
          [k for k in sw3["steps"] if sw3["steps"][k] != sw3_old["steps"][k]] == ["links"])
    cl = StandIn(dict(c2, **{"links C3": {"links": [{"branch": "RunOrder", "kind": "uses", "what": "the phase 1 step"}]}}))
    SW.run_chapter(cl, sw3, "C2", 1, repairs=0)
    p5 = [c["prompt"] for c in cl.calls if c["step"] == "links C3"][0]
    check("C2-C3 links text: TAKE ... so every link is uses", 'chapter C2 TAKE things from C3 and give it nothing, so '
          'every link is "uses"' in p5)
    check("C1-C2 direction text: GIVE ... provides", 'chapter C1 GIVE things to C2 and take nothing from it, so every '
          'link is "provides"' in SW.directions_text("C1", "C2", ["provides"]))
    c2b = dict(c2, **{"links C3": {"links": [{"branch": "RunOrder", "kind": "uses", "what": f"thing {i}"}
                                             for i in range(7)]}})
    run = SW.run_chapter(StandIn(c2b), sw3, "C2", 1, repairs=0)
    check("a links answer of 7 is refused (cap 6)", run["kind"] == "refused" and "links C3" in run["problems"][0],
          str(run["problems"]))
    # ------------------------------------------------------------ 9. who builds which words (1.6.0)
    v5 = BT.load_test("chapter_to_branches_low_letters_stepwise_v5")
    v6 = BT.load_test("chapter_to_branches_low_letters_stepwise_v6")
    check("v6 = v5's step texts plus 'parts' and 'part_note'; the rest of the test the same",
          {k: v for k, v in v6["steps"].items() if k not in ("parts", "part_note")} == v5["steps"]
          and {"parts", "part_note"} <= set(v6["steps"])
          and all(v6[k] == v5[k] for k in ("level1", "task", "answer_form", "criteria", "chapters_tested")))
    cp = SW.check_parts
    good = {"C1.2": {"Form": ["The background is black"], "Drawer": ["the letters A, B, C and D are white"]},
            "C2.2": {"Clock": ["One tick every 0.1 seconds"],
                     "Order": ["every moving letter makes its step (S.6, S.7)", "the window redraws (C1.3)."]},
            "C2.3": {"Clock": ["nothing moves for 5 seconds"],
                     "Order": ["When all four letters have finished phase 1", "then phase 2 (C4) starts"]},
            "C3.4": {"Stepper": ["S.8 and S.9 hold at every step: the paths of C3.1 and C3.2 keep them"],
                     "Guard": ["the logic checks them after every step"]}}
    for rid, parts in good.items():
        check(f"a real split of {rid} passes", cp(texts[rid], parts) == ([], list(parts)), str(cp(texts[rid], parts)))
    twice = cp(texts["C2.2"], {"Clock": ["One tick every 0.1 seconds"], "Order": [texts["C2.2"]]})[0]
    check("the same words twice are refused, both branches named", len(twice) == 1
          and "Clock and Order both build" in twice[0], str(twice))
    check("overlapping pieces are refused too", "both build" in str(cp(texts["C2.2"], {
        "Clock": ["One tick every 0.1 seconds: every moving letter"], "Order": ["every moving letter makes its step"]})))
    check("words that are not the requirement's are refused", "not copied word for word" in str(cp(texts["C2.2"], {
        "Clock": ["a tick each 0.1 seconds"], "Order": ["the window redraws"]})))
    check("a piece of a word does not count", "not copied word for word" in str(cp(texts["C2.2"], {
        "Clock": ["One tick every 0.1 sec"], "Order": ["the window redraws"]})))
    left = cp(texts["C2.2"], {"Clock": ["One tick every 0.1 seconds"], "Order": ["every moving letter makes its step"]})[0]
    check("words in no branch are refused and named", len(left) == 1 and left[0].endswith("the window redraws"), str(left))
    check("one builder only: it builds the whole requirement; nobody: refused",
          cp(texts["C2.2"], {"Clock": [], "Order": ["all"]}) == ([], ["Order"])
          and "no branch builds" in cp(texts["C2.2"], {"Clock": [], "Order": [" . "]})[0][0])

    def c2s(parts22):
        return {"plan": {"branches": [{"name": "RunClock", "job": "the ticks"}, {"name": "RunOrder", "job": "the order"}],
                         "questions": []},
                "assign": {"branches": ["RunOrder"]}, "assign C2.2": {"branches": ["RunClock", "RunOrder"]},
                "assign C2.3": {"branches": ["RunClock", "RunOrder"]},
                "parts C2.2": parts22,
                "parts C2.3": {"parts": [{"branch": "RunClock", "words": []},
                                         {"branch": "RunOrder", "words": [texts["C2.3"]]}]},
                "check": {"branches": ["RunOrder"]},
                "links": {"links": [{"branch": "RunOrder", "kind": "uses", "what": "the step"}]},
                "branch RunClock": {"uses": [], "size": "leaf"},
                "branch RunOrder": {"uses": [{"what": "the tick", "where": "RunClock"}], "size": "leaf"}}

    def ans(d):
        return {"parts": [{"branch": b, "words": w} for b, w in d.items()]}
    ok22 = ans({"RunClock": ["One tick every 0.1 seconds"],
                "RunOrder": ["every moving letter makes its step", "the window redraws"]})
    both = ans({"RunClock": [texts["C2.2"]], "RunOrder": [texts["C2.2"]]})
    cl = StandIn(c2s([both, ok22]))
    run = SW.run_chapter(cl, v6, "C2", 1, repairs=2)
    pr = [c["prompt"] for c in cl.calls if c["step"] == "parts C2.2"]
    check("a double build is sent back with the reason and repaired", run["kind"] == "branches" and len(pr) == 2
          and "both build the words" in pr[1] and "both build the words" not in pr[0], str(run["problems"]))
    cov = run["decisions"]["covers"]
    check("C2.3, the same thing twice, ends with one builder; C2.2 stays split",
          cov == {"RunClock": ["C2.2"], "RunOrder": ["C2.1", "C2.2", "C2.3", "C2.4"]}
          and list(run["decisions"]["parts"]) == ["C2.2"], str(cov))
    br = {b["name"]: b for b in run["reply"]["branches"]}
    p6 = [c["prompt"] for c in cl.calls if c["step"] == "branch RunClock"][0]
    note = 'RunClock builds only these words of C2.2: "One tick every 0.1 seconds". The rest is not its work: RunOrder builds'
    check("the job and step 6 name the branch's piece, after the whole text", note in p6 and note in br["RunClock"]["job"]
          and f"C2.2 {texts['C2.2']}" in br["RunClock"]["job"] and "[" not in br["RunOrder"]["job"].split("C2.3 ")[1])
    check("the later steps list it as 'part of C2.2'", "- RunClock: the ticks (builds part of C2.2)" in p6)
    cl = StandIn(c2s(both))
    run = SW.run_chapter(cl, v6, "C2", 1, repairs=2)
    check("a double build that is not repaired fails the chapter at that step", run["kind"] == "refused"
          and run["problems"][0].startswith("step parts C2.2"), str(run["problems"]))
    cl = StandIn(c2s({"parts": [ok22["parts"][0], ok22["parts"][0]]}))
    run = SW.run_chapter(cl, v6, "C2", 1, repairs=0)
    check("a branch without its entry is refused", "exactly one entry" in str(run["problems"]), str(run["problems"]))
    cl = StandIn(c2s(ok22))
    run = SW.run_chapter(cl, v5, "C2", 1, repairs=0)
    check("v5 makes no PARTS call and runs as before", run["kind"] == "branches" and not any(
        c["step"].startswith("parts") for c in cl.calls) and cov != run["decisions"]["covers"])
    # ------------------------------------------------------------ 10. circles (1.6.0)
    sc = c2s(ok22)
    sc["branch RunClock"] = {"uses": [{"what": "the order", "where": "RunOrder"}], "size": "leaf"}
    sc["branch RunOrder"] = [{"uses": [{"what": "the tick", "where": "RunClock"}], "size": "leaf"},
                             {"uses": [], "size": "leaf"}]
    cl = StandIn(sc)
    run = SW.run_chapter(cl, v6, "C2", 1, repairs=1)
    pr = [c["prompt"] for c in cl.calls if c["step"] == "branch RunOrder"]
    check("a use that closes a circle is sent back and repaired", run["kind"] == "branches" and len(pr) == 2
          and "RunClock already needs RunOrder" in pr[1] and SW.circles(run["reply"]["branches"]) == [],
          str(run["problems"]))
    u = {"A": [{"what": "x", "where": "B"}], "B": [{"what": "x", "where": "C"}], "C": [{"what": "x", "where": "S.3"}]}
    check("a circle through a third part is found", SW.reaches(u, "A", "C") and not SW.reaches(u, "C", "A")
          and SW.no_circle("C", u)({"uses": [{"what": "x", "where": "A"}]})
          and not SW.no_circle("C", u)({"uses": [{"what": "x", "where": "S.3"}]}))
    ok = all(RESULTS)
    print(f"\n{'ALL' if ok else 'NOT ALL'} {len(RESULTS)} CHECKS {'PASSED' if ok else 'PASSED - see FAIL above'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

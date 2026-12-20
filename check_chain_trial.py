r"""check_chain_trial.py - self-check of chain_trial.py (one clean chain run, CR 170).

VERSION 1.1.0  (2026-12-19, CR 174)

Runs with NO Pinky. Writes only into a temporary folder (deleted at the end). Stand-ins replace level 2's
run_chapter, level 3's run_branch, the design client and (except in part 1) the referee; the REAL code builds and
loads every level 3+ test (stepwise_child_trial.load), so the generated tests are checked by the real loader.
  1. the real pieces: the frozen level 2 test and level 3 template load; the stored C4 method loads with 8 rules
     and its code fingerprint; the REAL referee passes the stored code (8,281 box sizes, about 10 s)
  2. escalation: 5 failed design tries -> ESCALATED, the stored rules become the mover's given rules (the generated
     test carries them, step D is skipped), the guard referee ran; a branch without the method's requirements has
     no referee; a pass on try 2 -> qwen's rules are used and only 2 tries are made
  3. the tree: level 2 leaves stay leaves; a split child goes round again with its design rules as given rules
     (renumbered, the map kept); every node is in chain.json; pins, escalation.json, chain.md, tests\, nodes\ written
  4. stops and problems: level 2 refused -> stopped, no level 3; a stored method failing the referee -> stopped;
     a machine problem -> stopped; a refused level 3 node, a split into one child and too deep -> listed, the
     other nodes go on, NOT CLEAN; a partial chain (one chapter) is never clean; an unfrozen test is refused
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_chain_trial.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.1.0  2026-12-19  (CR 174) part 5: the one result NOT CLEAN / REVIEW / CLEAN, on copies of the two chains of 2026-12-18.
1.0.0  2026-12-18  new (CR 170).
"""

import sys
import json
import shutil
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import chain_trial as CH                                # noqa: E402
import stepwise_child_trial as CT                       # noqa: E402
from check_stepwise_branch_trial import check, RESULTS  # noqa: E402
from local_planner_client import PlannerError           # noqa: E402

REAL_RUN_CHAPTER = CH.SW.run_chapter
REAL_RUN_BRANCH = CH.CT.run_branch


class Quiet:
    def __init__(self):
        self.lines = []

    def __call__(self, text=""):
        self.lines.append(str(text))


class DesignClient:
    """Answers every design try with rules + code; the stand-in referee judges the code text."""
    def __init__(self, codes):
        self.codes, self.options, self.calls = list(codes), {}, []

    def generate(self, system, prompt, purpose="", json_mode=True, form=None, **kw):
        self.calls.append(prompt)
        code = self.codes.pop(0) if len(self.codes) > 1 else self.codes[0]
        return {"text": json.dumps({"rules": ["R1 qwen rule one", "qwen rule two"], "code": code}), "output_tokens": 9}


class Referee:
    JOB = "THE JOB{hint}"
    FORM = {"type": "object"}

    def __init__(self, stored_ok=True):
        self.stored_ok, self.seen = stored_ok, []

    def referee(self, code):
        self.seen.append(code)
        if code == "GOOD":
            return {"ok": True, "summary": "8281 of 8281 box sizes pass"}
        if code.startswith("def step_all") or code == "STORED":
            return {"ok": self.stored_ok, "summary": "stored", "note": "" if self.stored_ok else "stored fails"}
        return {"ok": False, "note": "0 of 8281 box sizes pass"}


def method():
    return {"rules": ["Stored rule one.", "Stored rule two."], "code": "STORED", "_path": Path("stored.json"),
            "_sha256": "x", "applies_to": {"chapter": "C4", "covers_all": ["C4.4", "C4.5", "C4.6"]}}


def l2_branch(name, covers, size, open_point=""):
    return {"name": name, "job": f"{name} job", "covers": covers, "uses": [], "provides": [],
            "acceptance": [f"{name} check"], "open_point": open_point, "size": size}


def fake_chapter(kind="branches", raise_machine=False):
    def run_chapter(client, test, chapter, seed, repairs):
        if raise_machine:
            raise PlannerError("NO_PINKY", "away")
        op = "Open for the developer: how a letter avoids the others."
        br = [l2_branch("CentreTargets", ["C4.2", "C4.3"], "leaf"),
              l2_branch("Phase2Mover", ["C4.1", "C4.4", "C4.5", "C4.6", "C4.7", "C4.8"], "split", op)]
        return {"chapter": chapter, "seed": seed, "kind": kind, "problems": [] if kind == "branches" else ["x"],
                "reply": {"branches": br, "questions": []}, "calls": [1, 2], "seconds": 1}
    return run_chapter


def fake_branch(mode="normal"):
    seen = []

    def run_branch(client, test, seed, repairs):
        b = test["branch"]
        seen.append(test)
        texts = test["_texts"]
        req = {r: texts[r] for r in b["covers"]}
        for i, g in enumerate(b.get("given_rules") or [], 1):
            req[f"D{i}"] = g
        run = {"kind": "branches", "branch": b["name"], "problems": [], "calls": [1], "seconds": 1, "requirements": req}
        if mode == "refuse" and b["name"] == "Phase2Mover":
            return dict(run, kind="refused", problems=["a child gives to no one"], reply=None)
        if mode == "one" and b["name"] == "Phase2Mover":
            kids = [{"name": "Only", "covers": list(req), "uses": [], "provides": [], "acceptance": [], "size": "leaf",
                     "job": "j", "open_point": ""}]
        elif mode == "deep":
            n = len(seen)
            kids = [{"name": f"Deep{n}", "covers": list(req), "uses": [], "provides": [], "acceptance": ["a"],
                     "size": "split", "job": "j", "open_point": ""},
                    {"name": f"Leaf{n}", "covers": [], "uses": [], "provides": [], "acceptance": [], "size": "leaf",
                     "job": "j", "open_point": ""}]
        elif b["name"] == "Phase2Mover":
            ids = list(req)
            kids = [{"name": "Stepper", "covers": [i for i in ids if i.startswith("C")] + ["D1"], "uses": [],
                     "provides": [], "acceptance": ["a"], "size": "split", "job": "steps", "open_point": ""},
                    {"name": "Order", "covers": [i for i in ids if i.startswith("D") and i != "D1"], "uses": [],
                     "provides": [], "acceptance": ["b"], "size": "leaf", "job": "order", "open_point": ""}]
        else:
            ids = list(req)
            kids = [{"name": f"{b['name']}A", "covers": ids[:1], "uses": [], "provides": [], "acceptance": ["a"],
                     "size": "leaf", "job": "j", "open_point": ""},
                    {"name": f"{b['name']}B", "covers": ids[1:], "uses": [], "provides": [], "acceptance": ["b"],
                     "size": "leaf", "job": "j", "open_point": ""}]
        run["reply"] = {"branches": kids, "questions": []}
        return run
    return run_branch, seen


def chain(tmp, chapter_mode="branches", branch_mode="normal", codes=("BAD",), stored_ok=True, machine=False,
          methods="stored"):
    CH.SW.run_chapter = fake_chapter(chapter_mode, machine)
    rb, seen = fake_branch(branch_mode)
    CH.CT.run_branch = rb
    dc, ref = DesignClient(codes), Referee(stored_ok)
    stored = dict(method(), _path=tmp / "stored.json")
    stored["_path"].write_text(json.dumps({"rules": stored["rules"]}), encoding="utf-8")
    try:
        res, out = CH.run_chain("standin", ["C4"], say=Quiet(), out_root=tmp, level_client=object(),
                                design_client=dc, referee=ref, methods=[stored] if methods == "stored" else methods)
    finally:
        CH.SW.run_chapter, CH.CT.run_branch = REAL_RUN_CHAPTER, REAL_RUN_BRANCH
    return res, out, seen, dc, ref


def node(res, name):
    return next(n for n in res["nodes"] if n["id"] == name)


def main() -> int:
    print(f"check_chain_trial 1.1.0 - chain_trial {CH.CHAIN_VERSION}")
    tmp = Path(tempfile.mkdtemp(prefix="check_chain_"))
    try:
        # ------------------------------------------------------------ 1. the real pieces
        l2 = CH.BT.load_test(CH.L2_TEST)
        check("the level 2 test loads and is FROZEN", str(l2["frozen"]).startswith("FROZEN"))
        tpl = json.loads(CH.BT._CH.find_file(CH.L3_TEMPLATE, CH.BT.TESTS_DIR, "test").read_text(encoding="utf-8"))
        check("the level 3 template is FROZEN and pins the same level 1 document",
              str(tpl["frozen"]).startswith("FROZEN") and tpl["level1"]["sha256"] == l2["level1"]["sha256"])
        ms = CH.load_methods(CH.BT._CH.data_path(CH.METHODS_DIR))
        m = ms[0] if ms else {}
        copy = CH.BT._CH.data_path("data\\level_tests\\results\\2026-12-18_claude_c4_solves\\c4_claude_solve_run3"
                                   "\\try01_step_all.py")
        check("the stored C4 method loads: 8 rules, its code equals the kept copy of run 3",
              len(ms) == 1 and len(m["rules"]) == 8 and m["code"] == copy.read_text(encoding="utf-8")
              and m["code_sha256"] == CH.sha(copy))
        real = CH.load_referee(CH.BT._CH.data_path(CH.REFEREE_FILE))
        r = real.referee(m["code"])
        check("the REAL referee passes the stored code (8,281 box sizes)", r.get("ok") is True, str(r)[:200])
        # ------------------------------------------------------------ 2. escalation
        res, out, seen, dc, ref = chain(tmp, codes=["BAD"])
        mover = node(res, "Phase2Mover")
        esc = json.loads((out / "escalation.json").read_text(encoding="utf-8"))
        check("5 failed design tries -> ESCALATED, the stored rules are the mover's given rules",
              len(dc.calls) == 5 and esc[0]["outcome"].startswith("ESCALATED")
              and mover["given_rules"] == method()["rules"] and mover["given_by"] == "stored method (escalated)")
        check("the guard: the referee ran on the stored code once more", ref.seen.count("STORED") == 1
              and esc[0]["guard"]["ok"] is True)
        t_mover = next(t for t in seen if t["branch"]["name"] == "Phase2Mover")
        check("the generated mover test carries the given rules and is loaded by the real level 3 loader",
              CT.given_rules(t_mover) == method()["rules"] and t_mover["name"] == "node_C4_Phase2Mover"
              and (out / "tests" / "node_C4_Phase2Mover.json").is_file())
        check("later design tries see the earlier failures", "EARLIER ATTEMPTS" in dc.calls[1]
              and "EARLIER ATTEMPTS" not in dc.calls[0])
        b = l2_branch("X", ["C4.4", "C4.5"], "split", "open")
        check("a branch without all of the method's requirements has no referee",
              CH.method_for([method()], "C4", b) is None
              and CH.method_for([method()], "C4", dict(b, covers=["C4.4", "C4.5", "C4.6"])) is not None
              and CH.method_for([method()], "C4", dict(b, covers=["C4.4", "C4.5", "C4.6"], open_point="")) is None)
        res2, out2, seen2, dc2, ref2 = chain(tmp, codes=["BAD", "GOOD"])
        m2 = node(res2, "Phase2Mover")
        check("a pass on try 2 -> qwen's rules are used (numbers taken off), only 2 tries",
              len(dc2.calls) == 2 and m2["given_rules"] == ["qwen rule one", "qwen rule two"]
              and m2["given_by"] == "qwen (referee passed)" and "STORED" not in ref2.seen)
        # ------------------------------------------------------------ 3. the tree
        check("a level 2 leaf stays a leaf (no level 3 run for it)", node(res, "CentreTargets")["status"] == "leaf"
              and not any(t["branch"]["name"] == "CentreTargets" for t in seen))
        st = node(res, "Stepper")
        t_step = next(t for t in seen if t["branch"]["name"] == "Stepper")
        check("a split child goes round again; its design rule travels as a given rule, renumbered, map kept",
              st["status"] == "split" and CT.given_rules(t_step) == ["Stored rule one."]
              and st["rule_map"] == {"D1": "D1"} and "D1" not in t_step["branch"]["covers"]
              and st["level"] == 3 and node(res, "StepperA")["level"] == 4)
        check("the taken names of a level 4 node include its level 3 siblings and the level 2 branches",
              set(["Order", "CentreTargets", "Phase2Mover"]) <= set(t_step["level2_siblings"]))
        check("chain.json holds every node; the leaves are counted",
              {n["id"] for n in res["nodes"]} == {"C4", "CentreTargets", "Phase2Mover", "Stepper", "Order",
                                                  "StepperA", "StepperB"} and res["leaves"] == 4)
        check("pins, escalation, level 2, chain.md, tests\\ and nodes\\ are written",
              all((out / f).exists() for f in ("pins.json", "escalation.json", "level2.json", "chain.md",
                                                 "chain.json", "tests", "nodes")))
        check("a one-chapter chain is PARTIAL and never clean", res["pins"]["partial"] is True and res["clean"] is False
              and not res["problems"] and not res["stopped"])
        # ------------------------------------------------------------ 4. stops and problems
        res3, *_ = chain(tmp, chapter_mode="refused")
        check("level 2 refused -> stopped, no level 3", res3["stopped"].startswith("level 2 chapter C4")
              and len(res3["nodes"]) == 1)
        res4, *_ = chain(tmp, stored_ok=False)
        check("a stored method failing the referee -> stopped", "FAILED the referee" in res4["stopped"])
        res5, *_ = chain(tmp, machine=True)
        check("a machine problem -> stopped", res5["stopped"].startswith("machine problem: NO_PINKY"))
        res6, *_ = chain(tmp, branch_mode="refuse")
        check("a refused level 3 node is listed and marked", node(res6, "Phase2Mover")["status"] == "refused"
              and any("Phase2Mover" in p for p in res6["problems"]) and not res6["clean"])
        res7, *_ = chain(tmp, branch_mode="one")
        check("a split into one child is listed", node(res7, "Phase2Mover")["status"] == "split into one child")
        res8, *_ = chain(tmp, branch_mode="deep")
        check(f"still split below level {CH.MAX_LEVEL} is listed as too deep",
              any(n["status"] == "too deep" for n in res8["nodes"]) and any("still split" in p for p in res8["problems"])
              and max(n["level"] for n in res8["nodes"]) == CH.MAX_LEVEL)
        # ------------------------------------------------------------ 5. the one result (1.1.0)
        check("a partial, a stopped and a refused chain are NOT CLEAN, with the reason", all(
            r["verdict"] == "NOT CLEAN" and not r["clean"] and any(x in w for w in r["why"])
            for r, x in ((res, "partial"), (res3, "the run stopped"), (res6, "problem: "), (res6, "no children"))))
        CC, real_dir = CH.CC, CH.BT.RESULTS_DIR
        base, second = tmp / "base", tmp / "second"
        shutil.copytree(real_dir / "chain_2026-12-18_195542", base)
        shutil.copytree(real_dir / "chain_2026-12-18_210420", second)
        w, why, R = CC.verdict(second)
        check("the 21:04 chain (called CLEAN then) is NOT CLEAN: its circles", w == "NOT CLEAN"
              and all("ircle" in x or "CIRCLE" in x for x in why) and len(why) == 2, str(why))
        w, why, R = CC.verdict(base)
        check("the 19:55 chain is REVIEW: 0 FAIL, 9 notes not judged", w == "REVIEW" and len(why) == 9
              and not R.out["FAIL"], f"{w} {why}")
        CC.write_judgements(base, R.out["NOTE"])
        jp = base / CC.JUDGEMENTS
        form = json.loads(jp.read_text(encoding="utf-8"))
        check("the judging form has one empty entry per note and changes nothing", len(form["notes"]) == 9
              and CC.verdict(base)[0] == "REVIEW")

        def judge(**last):
            for e in form["notes"]:
                e.update(decision="accepted", reason="a real split", by="check")
            form["notes"][-1].update(last)
            jp.write_text(json.dumps(form), encoding="utf-8")
            return CC.verdict(base)
        check("every note accepted -> CLEAN", judge()[0] == "CLEAN")
        check("an entry without a reason, or without a name, is not judged -> REVIEW",
              judge(reason=" ")[0] == "REVIEW" and judge(by="")[0] == "REVIEW")
        w, why, _ = judge(decision="defect", reason="built twice")
        check("a note judged a defect -> NOT CLEAN", w == "NOT CLEAN" and "judged a defect by check" in why[0], str(why))
        CC.write_judgements(base, ["x"])
        check("a filled-in form is never overwritten", len(json.loads(jp.read_text(encoding="utf-8"))["notes"]) == 9)
        runs = json.loads((base / "level2.json").read_text(encoding="utf-8"))
        c2 = next(r for r in runs if r["chapter"] == "C2")
        c2["decisions"]["parts"] = {"C2.2": {"RunClock": ["One tick every 0.1 seconds"], "RunOrder": [
            "every moving letter makes its step", "the window redraws"]}}
        (base / "level2.json").write_text(json.dumps(runs), encoding="utf-8")
        R = CC.check(base)
        check("a split proven by its pieces is a PASS, not a note", len(R.out["NOTE"]) == 8 and not R.out["FAIL"]
              and any("C2.2 is split over RunClock, RunOrder" in x for x in R.out["PASS"]))
        c2["decisions"]["parts"]["C2.2"]["RunOrder"] = ["One tick every 0.1 seconds"]
        (base / "level2.json").write_text(json.dumps(runs), encoding="utf-8")
        check("pieces that no longer hold are a FAIL", any("BROKEN" in x for x in CC.check(base).out["FAIL"]))
        keep = CH.L2_TEST
        CH.L2_TEST = "chapter_to_branches_low_letters_stepwise_v3"
        try:
            chain(tmp)
            check("an unfrozen level 2 test is refused", False)
        except CH.BT.TrialError as e:
            check("an unfrozen level 2 test is refused", "not frozen" in str(e))
        finally:
            CH.L2_TEST = keep
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = all(RESULTS)
    print(f"\n{'ALL' if ok else 'NOT ALL'} {len(RESULTS)} CHECKS {'PASSED' if ok else 'PASSED - see FAIL above'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

r"""check_branch_trial.py - self-check of branch_trial.py (the level 2 test: one chapter -> branches, CR 138).

VERSION 1.1.0  (2026-12-12, CR 140)

Runs on any computer with NO Pinky and NO llama.cpp server, in a temporary workspace (your real data folder is NOT
touched; the real level 1 document and the real test are only READ and copied into the temporary workspace). Pinky is
a STAND-IN held in this file (as in check_chapter_trial.py), with its OWN made-up model list.
  1. the frozen test: the real test (chapter_to_branches_low_letters_v2) loads with level 1 v3 (Shared S.1-S.9,
     C1-C4); a changed level 1 document, other requirement numbers, a missing part, another format, a missing
     closing text and an unknown chapter are refused with a plain message
  2. the texts sent: the system text; the task first, then Shared and ONE chapter, then the closing line filled with
     the chapter and its first and last requirement; every source tag removed; the header lines and the other
     chapters never sent; the reference branches never sent; the form's enums hold the chapter's own numbers
  3. the code checks of a reply: good branches pass; questions are kept as questions; both or neither list filled,
     another chapter's number, two branches with one name, a name with a space or like a chapter, a 'where' that
     points nowhere, a provides to a Shared number, a branch pointing at itself are refused; B1 (a requirement in
     no branch), B2 (a linked chapter that no branch names) and B3 (a sibling that provides nothing back) fail
  4. a whole trial through the stand-in: two chapters x two seeds, the seeds and the form sent, the model loaded once;
     a cut-off reply is a failed run and the trial goes on; a machine problem STOPS it; the result and the readable
     .md (the requirements' TEXT copied by code) saved; --list, --show-prompt, an unknown chapter, no --writer, a
     writer that is not a llama.cpp profile
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_branch_trial.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.1.0  2026-12-12  (CR 140) test v2 and level 1 v3; the open point in the replies and the .md.
1.0.0  2026-12-12  new (CR 138).
"""

import io
import os
import sys
import json
import shutil
import hashlib
import tempfile
import contextlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REAL_TEST = HERE.parent / "data" / "level_tests" / "chapter_to_branches_low_letters_v2.json"
REAL_L1 = HERE.parent / "data" / "level1" / "low_letters_L1_v3.md"
TMP = Path(tempfile.mkdtemp(prefix="checkbranches_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)
os.environ.pop("ORCHESTRATOR_PRACTICE", None)
(TMP / "private_settings.json").write_text(json.dumps({"pinky_hosts": ["pinky-test"]}), encoding="utf-8")
os.environ["ORCHESTRATOR_PRIVATE_SETTINGS"] = str(TMP / "private_settings.json")
TEST_LIST = {
    "format": "orchestrator model profiles 1",
    "profiles": {
        "code-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 16384, "num_predict": 2048,
                   "think": False, "temperature": 0.1, "timeout": 120},
        "check-b": {"provider": "ollama", "model": "checker-b:2b", "num_ctx": 4096, "num_predict": 1024,
                    "think": False, "temperature": 0.1, "timeout": 300},
        "cloud-1": {"provider": "gemini", "model": "cloud-model-1", "timeout": 90, "spacing": 12.0},
        "writer-x": {"provider": "llamacpp", "model": "model-w", "num_predict": 4096, "think": False,
                     "temperature": 1.0, "timeout": 600},
    },
    "models": {"model-w": {"label": "Writer W", "gguf": "/mnt/data/llama_models/w.gguf", "num_ctx": 16384}},
    "roles": {"coder": "code-a", "local_planner": "code-a", "planner": ["cloud-1"], "reviewer": ["cloud-1"],
              "advisor": "cloud-1", "checker": "check-b"},
}
(TMP / "test_profiles.json").write_text(json.dumps(TEST_LIST), encoding="utf-8")
os.environ["ORCHESTRATOR_MODEL_PROFILES"] = str(TMP / "test_profiles.json")
os.environ["ORCHESTRATOR_PINKY_FLAG"] = str(TMP / "PINKY_WORKER_ERROR.txt")

import conductor_config as cfg                     # noqa: E402
import model_profiles as MP                        # noqa: E402
import local_planner_client as LP                  # noqa: E402
import llamacpp_client as LC                       # noqa: E402
import branch_trial as BT                          # noqa: E402

RESULTS = []
PROFILES = cfg.MODEL_PROFILES
MP.write_llama_presets(PROFILES)
LC.POLL_SECONDS = 0.0
NAME = "chapter_to_branches_low_letters_v2"


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = fn(*a, **k)
    return rc, out.getvalue()


def refused(fn, *words):
    try:
        fn()
    except (BT.TrialError, LP.PlannerError) as e:
        text = str(e)
        return all(w in text for w in words), text
    return False, "nothing was refused"


def put_real(change=None, l1_text=None):
    """The real test and level 1 document into the temporary workspace (optionally changed)."""
    (TMP / "level1").mkdir(exist_ok=True)
    (TMP / "level_tests").mkdir(exist_ok=True)
    text = REAL_L1.read_text(encoding="utf-8") if l1_text is None else l1_text
    (TMP / "level1" / REAL_L1.name).write_text(text, encoding="utf-8", newline="\n")
    test = json.loads(REAL_TEST.read_text(encoding="utf-8"))
    if change:
        change(test)
    (TMP / "level_tests" / REAL_TEST.name).write_text(json.dumps(test), encoding="utf-8")
    return test


def C4_GOOD():
    return {"questions": [], "branches": [
        {"name": "TargetMaker", "job": "the four targets from w and h", "covers": ["C4.2", "C4.3"],
         "uses": [{"what": "w and h", "where": "C1"}, {"what": "the box rule", "where": "S.4"}],
         "provides": [{"what": "the targets", "where": "PhaseTwoMover"}], "acceptance": ["A at (395 - w/2, 395 - h/2)"],
         "open_point": "", "size": "leaf"},
        {"name": "StepPlanner", "job": "the next step", "covers": ["C4.1", "C4.4"],
         "uses": [{"what": "the corners after phase 1", "where": "C3"}],
         "provides": [{"what": "the next step", "where": "PhaseTwoMover"}], "acceptance": ["diagonal first"],
         "open_point": "", "size": "leaf"},
        {"name": "Avoider", "job": "keeps S.8 and S.9 (method open)", "covers": ["C4.5", "C4.6"],
         "uses": [{"what": "no touching", "where": "S.8"}],
         "provides": [{"what": "an allowed step", "where": "PhaseTwoMover"}], "acceptance": ["never touching"],
         "open_point": "OPEN-AVOIDANCE: the method; must still hold S.6-S.9", "size": "split"},
        {"name": "PhaseTwoMover", "job": "moves all four each tick", "covers": ["C4.7", "C4.8"],
         "uses": [{"what": "the targets", "where": "TargetMaker"}, {"what": "the next step", "where": "StepPlanner"},
                  {"what": "an allowed step", "where": "Avoider"}],
         "provides": [{"what": "phase 2 finished", "where": "C2"}], "acceptance": ["all on target"], "open_point": "", "size": "leaf"}]}


def C1_GOOD():
    return {"questions": [], "branches": [
        {"name": "MainWindow", "job": "the window", "covers": ["C1.1", "C1.2", "C1.6"], "uses": [],
         "provides": [{"what": "the window", "where": "C2"}], "acceptance": ["800 x 800"], "open_point": "", "size": "leaf"},
        {"name": "LetterBox", "job": "measures the box", "covers": ["C1.5"], "uses": [],
         "provides": [{"what": "w and h", "where": "C3"}, {"what": "w and h", "where": "C4"}],
         "acceptance": ["even"], "open_point": "", "size": "leaf"},
        {"name": "LetterPainter", "job": "draws the letters", "covers": ["C1.3", "C1.4"], "uses": [],
         "provides": [{"what": "a redraw", "where": "C2"}], "acceptance": ["no trail"], "open_point": "", "size": "leaf"}]}


ASK = {"questions": [{"requirements": ["C4.6"], "question": "Who goes first?"}], "branches": []}


# ====================================================================================== the stand-in Pinky
class FakePinky:
    def __init__(self, replies=()):
        self.status = {"model-w": "unloaded"}
        self.replies = list(replies)
        self.chats = []
        self.server_down = False
        self.loads = 0

    def __call__(self, method, url, body, timeout):
        rest = url.split("//", 1)[1]
        hostport, _, path = rest.partition("/")
        port = int(hostport.rsplit(":", 1)[1])
        path = "/" + path
        if port == 11434:
            err = LP.PlannerError("NETWORK", "No answer (stand-in: Connection refused)")
            err.refused = True
            raise err
        if port == 5000:
            if path == "/card":
                used = LC.DESKTOP_MIB + sum(9000 for st in self.status.values() if st == "loaded")
                return {"presets_sha256": hashlib.sha256(MP.presets_path(PROFILES).read_bytes()).hexdigest(),
                        "service_sha256": "5e" * 32, "worker_file_version": "R1.4.0", "used_mib": used,
                        "total_mib": 12288}
            return {"busy": False}
        if self.server_down:
            raise LP.PlannerError("NETWORK", "No answer (stand-in llama.cpp server is away)")
        if path == "/models":
            for p, st in list(self.status.items()):
                if st == "loading":
                    self.status[p] = "loaded"
            return {"data": [{"id": p, "status": {"value": st}} for p, st in self.status.items()]}
        if path == "/models/unload":
            self.status[body["model"]] = "unloaded"
            return {"success": True}
        if path == "/models/load":
            self.loads += 1
            self.status[body["model"]] = "loading"
            return {"success": True}
        if path == "/v1/chat/completions":
            self.chats.append(body)
            r = self.replies.pop(0) if self.replies else {"reply": C4_GOOD()}
            if r.get("down"):
                self.server_down = True
                raise LP.PlannerError("NETWORK", "No answer (stand-in went away)")
            text = json.dumps(r["reply"]) if "reply" in r else r.get("text", "")
            return {"choices": [{"message": {"content": text, "reasoning_content": r.get("thinking", "")},
                                 "finish_reason": r.get("finish", "stop")}],
                    "usage": {"prompt_tokens": 600, "completion_tokens": 200}, "timings": {"predicted_per_second": 40}}
        raise LP.PlannerError("BAD_REQUEST", f"stand-in: no such path {path}")


def use(fake):
    LC.TRANSPORT = fake
    return fake


# ====================================================================================== 1. the frozen test
def section_1():
    print("1. the frozen test")
    put_real()
    t = BT.load_test(NAME)
    l1 = t["level1"]
    check("the real test loads with level 1 v2: Shared S.1-S.9, chapters C1-C4 (22 requirements)",
          l1["shared_ids"][0] == "S.1" and l1["shared_ids"][-1] == "S.9"
          and sum(len(v) for v in l1["chapter_ids"].values()) == 22 and t["chapters_tested"] == ["C1", "C2", "C3", "C4"])
    check("the requirement texts are read whole, without source tags (C4.3 with its formula)",
          t["_texts"]["C4.3"].endswith("D (395 - w/2, 405 + h/2).") and "[" not in t["_texts"]["C4.3"])
    put_real(l1_text=REAL_L1.read_text(encoding="utf-8").replace("10 pixels", "12 pixels", 1))
    ok, text = refused(lambda: BT.load_test(NAME), "is NOT the one this test was frozen with")
    check("a CHANGED level 1 document is refused (a change = a new test version)", ok, text)
    put_real(change=lambda d: d["level1"]["chapter_ids"]["C4"].append("C4.9"))
    ok, text = refused(lambda: BT.load_test(NAME), "chapter C4 holds other numbers")
    check("other requirement numbers than the frozen ones are refused", ok, text)
    put_real(change=lambda d: d.pop("reference_branches"))
    ok, text = refused(lambda: BT.load_test(NAME), "lacks: reference_branches")
    check("a test without a part (reference_branches) is refused", ok, text)
    put_real(change=lambda d: d.update(format=2))
    ok, text = refused(lambda: BT.load_test(NAME), "has format 2")
    check("a test of another format is refused", ok, text)
    put_real(change=lambda d: d["task"].pop("closing"))
    ok, text = refused(lambda: BT.load_test(NAME), "closing")
    check("a test without the closing text is refused", ok, text)
    put_real(change=lambda d: d.update(chapters_tested=["C1", "C9"]))
    ok, text = refused(lambda: BT.load_test(NAME), "C9")
    check("a test that names a chapter level 1 does not have is refused", ok, text)
    put_real()


# ====================================================================================== 2. the texts sent
def section_2():
    print("2. the texts sent")
    t = BT.load_test(NAME)
    system, prompt = BT.build_prompt(t, "C4")
    check("the system text is the test's", system == t["task"]["system"].strip())
    check("the task first, then Shared and ONE chapter (C4), then the closing line",
          prompt.startswith(t["task"]["task"].strip()[:60]) and prompt.index("## S Shared") < prompt.index("## C4")
          < prompt.index("Now split chapter C4"))
    check("the closing line names the chapter and its first and last requirement",
          prompt.rstrip().endswith("every requirement C4.1 to C4.8 is covered by at least one branch, and every chapter "
                                   "named on the Uses and Provides lines appears in at least one branch's uses or provides."))
    check("every source tag is removed; the formulas' brackets stay",
          "[R" not in prompt and "[Q" not in prompt and "[P]" not in prompt and "A (395 - w/2, 395 - h/2)" in prompt)
    check("the header lines and the other chapters are NOT sent",
          "Source tags" not in prompt and "Version 2" not in prompt and "## C1" not in prompt and "## C3" not in prompt)
    check("the reference branches are NEVER sent", "PhaseTwoMover" not in prompt and "TargetMaker" not in prompt)
    form = BT.answer_form(t, "C4")
    cov = form["properties"]["branches"]["items"]["properties"]["covers"]["items"]["enum"]
    qreq = form["properties"]["questions"]["items"]["properties"]["requirements"]["items"]["enum"]
    check("the form's enums hold the chapter's own numbers (C4.1 ... C4.8); the test file is not changed",
          cov == [f"C4.{i}" for i in range(1, 9)] and qreq == cov
          and "REF" in json.dumps(t["answer_form"]))


# ====================================================================================== 3. the code checks
def section_3():
    print("3. the code checks of a reply")
    t = BT.load_test(NAME)
    kind, probs = BT.check_reply(C4_GOOD(), t, "C4")
    check("good branches for C4 pass (links to C1, C3, C2; siblings provide what they give)",
          kind == "branches" and probs == [], probs)
    kind, probs = BT.check_reply(C1_GOOD(), t, "C1")
    check("good branches for C1 pass", kind == "branches" and probs == [], probs)
    kind, probs = BT.check_reply(ASK, t, "C4")
    check("questions are kept as questions (Claude judges them; no question round)", kind == "questions" and probs == [])

    def edit(fn):
        r = C4_GOOD()
        fn(r)
        return r
    cases = [
        ("both lists filled", edit(lambda r: r.update(questions=ASK["questions"])), "both"),
        ("both lists empty", {"questions": [], "branches": []}, "both"),
        ("a requirement of another chapter", edit(lambda r: r["branches"][0]["covers"].append("C3.1")), "C3.1"),
        ("two branches with one name", edit(lambda r: r["branches"][1].update(name="TargetMaker")),
         "two branches are named"),
        ("a name with a space", edit(lambda r: r["branches"][2].update(name="The Avoider")), "not one word"),
        ("a name like a chapter", edit(lambda r: r["branches"][2].update(name="C2")), "looks like a chapter"),
        ("a 'where' that points nowhere", edit(lambda r: r["branches"][0]["uses"].append(
            {"what": "x", "where": "Nobody"})), "'Nobody' is not"),
        ("a provides to a Shared number", edit(lambda r: r["branches"][0]["provides"].append(
            {"what": "x", "where": "S.6"})), "'S.6' is not a branch of this chapter or another chapter"),
        ("a branch that points at itself", edit(lambda r: r["branches"][0]["uses"].append(
            {"what": "x", "where": "TargetMaker"})), "points at itself"),
        ("B1: a requirement in no branch", edit(lambda r: r["branches"][3].update(covers=["C4.7"])),
         "B1: requirements in no branch: C4.8"),
        ("B2: a linked chapter that no branch names", edit(lambda r: r["branches"][3].update(provides=[])),
         "B2: chapters level 1 links to that no branch names: C2"),
        ("B3: a sibling that provides nothing back", edit(lambda r: r["branches"][1].update(provides=[])),
         "B3: PhaseTwoMover uses 'the next step' from StepPlanner"),
        ("a field outside the form", edit(lambda r: r.update(notes="x")), "'notes' is not in the form"),
        ("a size that is not leaf or split", edit(lambda r: r["branches"][0].update(size="big")), "is not one of"),
        ("a branch without the open_point field", edit(lambda r: r["branches"][0].pop("open_point")), "'open_point' is missing"),
    ]
    for label, reply, word in cases:
        kind, probs = BT.check_reply(reply, t, "C4")
        check(f"refused (a failed run): {label}", kind == "refused" and any(word in p for p in probs), probs)


# ====================================================================================== 4. a whole trial
def section_4():
    print("4. a whole trial through the stand-in")
    t = BT.load_test(NAME)
    fake = use(FakePinky(replies=[{"reply": C4_GOOD()}, {"reply": ASK}, {"reply": C1_GOOD()},
                                  {"text": "{\"branches\"", "finish": "length"}]))
    profile, changes = BT._CH.pick_profile("writer-x", ["temperature=0.1"])
    (res, path), out = quiet(BT.run_trial, t, profile, changes, ["C4", "C1"], [1, 2])
    kinds = [(r["chapter"], r["seed"], r["kind"]) for r in res["runs"]]
    check("C4 and C1 x seeds 1 and 2: branches, questions, branches, a failed run (cut off)",
          kinds == [("C4", 1, "branches"), ("C4", 2, "questions"), ("C1", 1, "branches"), ("C1", 2, "refused")], kinds)
    check("the cut-off reply is marked cut off and the trial went on",
          res["runs"][3]["cut_off"] and "TRUNCATED" in res["runs"][3]["error"] and not res["stopped"])
    check("each call sends its seed (1, 2, 1, 2) and its chapter's form; the model is loaded ONCE",
          [c.get("seed") for c in fake.chats] == [1, 2, 1, 2] and fake.loads == 1
          and all(c["response_format"]["type"] == "json_schema" for c in fake.chats)
          and "C1.6" in json.dumps(fake.chats[2]["response_format"]) and "C4.8" not in json.dumps(
              fake.chats[2]["response_format"]))
    check("each prompt holds its own chapter only",
          "## C4" in fake.chats[0]["messages"][1]["content"] and "## C1" in fake.chats[2]["messages"][1]["content"]
          and "## C4" not in fake.chats[2]["messages"][1]["content"])
    saved = json.loads(path.read_text(encoding="utf-8"))
    check("the result is saved with the test's and level 1's SHA-256, the profile and the setting",
          saved["test_sha256"] == t["_sha256"] and saved["level1_sha256"] == t["level1"]["sha256"]
          and saved["settings_set"] == {"temperature": 0.1})
    md = path.with_suffix(".md").read_text(encoding="utf-8")
    check("the readable .md: each branch with its requirements' TEXT copied by code, uses, provides, acceptance",
          "### TargetMaker (leaf)" in md and "Open point: OPEN-AVOIDANCE" in md and "- C4.3  The targets (centres), with a gap of exactly 10 pixels" in md
          and "Uses: w and h (C1); the box rule (S.4)" in md and "Q1 (C4.6): Who goes first?" in md)
    _, out = quiet(BT.print_scorecard, res)
    check("the scorecard counts the runs and says B4-B9 are judged by Claude",
          "2 of 4 run(s) passed B1-B3; 1 asked questions; 1 failed" in out and "judged by Claude" in out, out[-500:])
    fake2 = use(FakePinky(replies=[{"reply": C4_GOOD()}, {"down": True}]))
    (res2, _), _ = quiet(BT.run_trial, t, profile, changes, ["C4", "C1"], [1])
    check("a machine problem (the server went away) STOPS the trial; the runs before it are kept",
          res2["stopped"].startswith("NETWORK") and len(res2["runs"]) == 1 and len(fake2.chats) == 2)
    fake3 = use(FakePinky(replies=[{"reply": C4_GOOD()}]))
    rc, out = quiet(BT._main, ["x", "--writer", "writer-x", "--chapter", "C4", "--runs", "1", "--first-seed", "4"])
    check("from the command line: --chapter C4 --runs 1 --first-seed 4 = one call, seed 4, saved, exit 0",
          rc == 0 and [c["seed"] for c in fake3.chats] == [4] and "Saved:" in out, out[-400:])
    rc, out = quiet(BT._main, ["x", "--writer", "writer-x", "--chapter", "C3", "--show-prompt"])
    check("--show-prompt shows the system text, the prompt and the form and sends nothing",
          rc == 0 and "===== CHAPTER C3" in out and "Now split chapter C3" in out and "ANSWER FORM" in out
          and len(fake3.chats) == 1, out[-300:])
    rc, out = quiet(BT._main, ["x", "--list"])
    check("--list shows the chapters and sends nothing", rc == 0 and "C2: C2.1, C2.2, C2.3, C2.4" in out
          and len(fake3.chats) == 1, out[-300:])
    rc, out = quiet(BT._main, ["x", "--writer", "writer-x", "--chapter", "C7"])
    check("an unknown chapter: a plain STOP", rc == 1 and "No such chapter in level 1: C7" in out, out[-200:])
    rc, out = quiet(BT._main, ["x"])
    check("no --writer: a plain STOP", rc == 1 and "Name the writer" in out, out[-200:])
    ok, text = refused(lambda: BT._CH.make_client(PROFILES.profile("code-a"), TMP / "x.jsonl"), "llamacpp profile")
    check("a writer that is not a llama.cpp profile is refused", ok, text)


def main():
    print(f"check_branch_trial 1.1.0 (branch_trial {BT.TRIAL_VERSION}); temporary workspace {TMP}")
    if not (REAL_TEST.is_file() and REAL_L1.is_file()):
        print(f"[STOP] This check needs the real test and level 1 document beside the code folder:\n  {REAL_TEST}\n"
              f"  {REAL_L1}")
        return 1
    try:
        section_1()
        section_2()
        section_3()
        section_4()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{'ALL ' + str(len(RESULTS)) + ' CHECKS PASSED' if not failed else str(len(failed)) + ' OF ' + str(len(RESULTS)) + ' CHECKS FAILED'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())

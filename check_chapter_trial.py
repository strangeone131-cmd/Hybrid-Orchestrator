r"""check_chapter_trial.py - self-check of chapter_trial.py (the level test design document -> chapters, CR 126).

VERSION 1.0.0  (2026-12-12, CR 126)

Runs on any computer with NO Pinky and NO llama.cpp server, in a temporary workspace (your real data folder is NOT
touched; the real frozen test is only READ, if it is there). Pinky is a STAND-IN held in this file (llama.cpp's router,
Ollama's /api/ps, the worker's /health and /card), as in check_llamacpp.py. It uses its OWN made-up model list and its
OWN small made-up test (a 6-rule design document), so it does not depend on your data.
  1. the frozen test: a good test loads (the design document's SHA-256 and the rule numbers checked); a changed
     design document, other rule numbers, a missing part or a wrong format are refused with a plain message; the
     real data\level_tests\dd_to_chapters_low_letters_v1.json loads (if it is there)
  2. the texts sent: round 1 = the role text as the system message, then the task, the numbered rules; round 2 adds
     the round-2 text after the task and the answers under the document; the reference chapters and the answer key
     are never sent
  3. the code checks of a reply: good chapters and good questions pass; both lists filled, both empty, an unknown
     rule number, a rule left out, an empty chapter, a question that names no rule, a field outside the form, a
     missing purpose are refused with the reason
  4. a whole round through the stand-in: the switch once, the seed of each run in its request, the answer form sent
     as a JSON form, the setting changed by --setting sent; chapters / questions / a failed run kept apart; a cut-off
     reply is a failed run and the round goes on; a machine problem STOPS the round; the result and the readable .md
     saved (the rules' TEXT copied by code under each chapter)
  5. the question round: --continue with an answers file sends only the runs that asked, with their answers, same
     seeds and settings, the others carried over; an answers file for another result, with a missing answer, an
     empty answer or another question is refused; questions after the last allowed round are a failed run; a
     changed test file between rounds is refused; a non-llamacpp writer is refused
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_chapter_trial.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.0.0  2026-12-12  new (CR 126).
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
REAL_TEST = HERE.parent / "data" / "level_tests" / "dd_to_chapters_low_letters_v1.json"
REAL_DD = HERE.parent / "data" / "DD" / "low_letters.md"
TMP = Path(tempfile.mkdtemp(prefix="checkchapters_"))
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
import chapter_trial as CH                         # noqa: E402

RESULTS = []
PROFILES = cfg.MODEL_PROFILES
MP.write_llama_presets(PROFILES)
LC.POLL_SECONDS = 0.0                              # the stand-in answers at once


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
    except (CH.TrialError, LP.PlannerError) as e:
        text = str(e)
        return all(w in text for w in words), text
    return False, "nothing was refused"


# ====================================================================================== the made-up test
DD_TEXT = ("## 1. Window\nOpen a window of 400x400.\nThe background is black.\n\n"
           "## 2. Dot\nA white dot starts at 10x10.\nIt moves 5 pixels every 0.1 seconds.\n\n"
           "## 3. End\nWhen the dot reaches 390x390 the program waits 2 seconds.\nThen it closes.\n")
IDS = ["R1.1", "R1.2", "R2.1", "R2.2", "R3.1", "R3.2"]


def make_test(name="mini_v1", dd_text=DD_TEXT, ids=None, **change):
    (TMP / "DD").mkdir(exist_ok=True)
    (TMP / "level_tests").mkdir(exist_ok=True)
    (TMP / "DD" / "mini.md").write_text(dd_text, encoding="utf-8", newline="\n")
    sha = hashlib.sha256((TMP / "DD" / "mini.md").read_bytes()).hexdigest()
    rid = list(ids or IDS)
    form = {"type": "object", "additionalProperties": False, "required": ["questions", "chapters"], "properties": {
        "questions": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                 "required": ["rules", "question"], "properties": {
                "rules": {"type": "array", "minItems": 1, "items": {"type": "string", "enum": rid}},
                "question": {"type": "string", "minLength": 1}}}},
        "chapters": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                "required": ["title", "purpose", "rules"], "properties": {
                "title": {"type": "string", "minLength": 1}, "purpose": {"type": "string", "minLength": 1},
                "rules": {"type": "array", "minItems": 1, "items": {"type": "string", "enum": rid}}}}}}}
    test = {"format": 1, "name": name, "level": "design document -> chapters",
            "design_document": {"file": "data\\DD\\mini.md", "sha256": sha, "rule_ids": rid},
            "task": {"system": "SYSTEM-TEXT writer role.", "task": "TASK-TEXT group the rules.",
                     "round2_addition": "ROUND2-TEXT use the answers."},
            "answer_form": form, "answer_form_rule": "exactly one of 'questions' and 'chapters' is filled",
            "reference_chapters": [{"title": "SECRET-REFERENCE", "purpose": "x", "rules": rid}],
            "answer_key": [{"id": "K1", "answer": "SECRET-KEY"}],
            "criteria": {"question_rounds_max": 2}}
    test.update(change)
    (TMP / "level_tests" / f"{name}.json").write_text(json.dumps(test), encoding="utf-8")
    return test


GOOD = {"questions": [], "chapters": [
    {"title": "Window", "purpose": "Opens the window.", "rules": ["R1.1", "R1.2"]},
    {"title": "Dot", "purpose": "Moves the dot.", "rules": ["R2.1", "R2.2", "R3.1"]},
    {"title": "End", "purpose": "Waits and closes.", "rules": ["R3.1", "R3.2"]}]}
ASK = {"questions": [{"rules": ["R2.2"], "question": "Which direction does the dot move?"}], "chapters": []}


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
            r = self.replies.pop(0) if self.replies else {"reply": GOOD}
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
    make_test()
    t = CH.load_test("mini_v1")
    check("a good test loads: its 6 rule numbers, the SHA-256 of the test file", t["_ids"] == IDS
          and len(t["_sha256"]) == 64 and t["_rounds_max"] == 2)
    make_test()
    (TMP / "DD" / "mini.md").write_text(DD_TEXT.replace("400x400", "500x500"), encoding="utf-8", newline="\n")
    ok, text = refused(lambda: CH.load_test("mini_v1"), "is NOT the one this test was frozen with", "new test version")
    check("a CHANGED design document is refused (a change = a new test version)", ok, text)
    make_test(ids=IDS[:-1])
    ok, text = refused(lambda: CH.load_test("mini_v1"), "other rule numbers than the frozen ones")
    check("a test whose frozen rule numbers differ from the cut is refused", ok, text)
    t2 = make_test()
    t2.pop("answer_key")
    (TMP / "level_tests" / "mini_v1.json").write_text(json.dumps(t2), encoding="utf-8")
    ok, text = refused(lambda: CH.load_test("mini_v1"), "lacks: answer_key")
    check("a test without a part (answer_key) is refused", ok, text)
    make_test(format=2)
    ok, text = refused(lambda: CH.load_test("mini_v1"), "has format 2")
    check("a test of another format is refused", ok, text)
    make_test(task={"system": "s", "task": "t"})
    ok, text = refused(lambda: CH.load_test("mini_v1"), "round2_addition")
    check("a test without the round-2 text is refused", ok, text)
    ok, text = refused(lambda: CH.load_test("no_such_test"), "No test file no_such_test")
    check("a test that does not exist is refused", ok, text)
    if REAL_TEST.is_file() and REAL_DD.is_file():
        shutil.copy(REAL_TEST, TMP / "level_tests" / REAL_TEST.name)
        shutil.copy(REAL_DD, TMP / "DD" / REAL_DD.name)
        try:
            real = CH.load_test(REAL_TEST.stem)
            check("the REAL frozen test (dd_to_chapters_low_letters_v1) loads: 37 rules R1.1 ... R8.3",
                  len(real["_ids"]) == 37 and real["_ids"][0] == "R1.1" and real["_ids"][-1] == "R8.3")
        except CH.TrialError as e:
            check("the REAL frozen test (dd_to_chapters_low_letters_v1) loads", False, str(e))
    else:
        print("  (the real test or design document is not beside the code folder: that check is skipped)")
    make_test()


# ====================================================================================== 2. the texts sent
def section_2():
    print("2. the texts sent")
    t = CH.load_test("mini_v1")
    system, prompt = CH.build_prompt(t)
    check("round 1: the role text is the system message", system == "SYSTEM-TEXT writer role.")
    check("round 1: the task first, then the numbered rules (every rule with its number and its text)",
          prompt.startswith("TASK-TEXT group the rules.") and "THE DESIGN DOCUMENT (numbered rules)" in prompt
          and "R2.2  It moves 5 pixels every 0.1 seconds." in prompt and prompt.index("TASK-TEXT") <
          prompt.index("R1.1"))
    check("round 1: no round-2 text and no answers", "ROUND2-TEXT" not in prompt and "Answers" not in prompt)
    check("the reference chapters and the answer key are NEVER sent",
          "SECRET-REFERENCE" not in prompt + system and "SECRET-KEY" not in prompt + system)
    _, p2 = CH.build_prompt(t, "Q1 (R2.2): Which way?\nA1: Down and right.")
    check("round 2: the round-2 text after the task, the answers under the document",
          p2.index("TASK-TEXT") < p2.index("ROUND2-TEXT") < p2.index("R1.1") < p2.index("Answers\nQ1 (R2.2): Which way?")
          and p2.rstrip().endswith("A1: Down and right."))


# ====================================================================================== 3. the code checks
def section_3():
    print("3. the code checks of a reply")
    t = CH.load_test("mini_v1")
    kind, probs = CH.check_reply(GOOD, t)
    check("good chapters (every rule placed, one rule in two chapters) pass", kind == "chapters" and probs == [], probs)
    kind, probs = CH.check_reply(ASK, t)
    check("good questions pass (the run waits for answers)", kind == "questions" and probs == [], probs)
    cases = [
        ("both lists filled", {"questions": ASK["questions"], "chapters": GOOD["chapters"]}, "both"),
        ("both lists empty", {"questions": [], "chapters": []}, "both"),
        ("an unknown rule number", {"questions": [], "chapters": GOOD["chapters"][:2] + [
            {"title": "End", "purpose": "x", "rules": ["R3.1", "R3.2", "R9.9"]}]}, "R9.9"),
        ("a rule left out", {"questions": [], "chapters": GOOD["chapters"][:2] + [
            {"title": "End", "purpose": "x", "rules": ["R3.1"]}]}, "rules in no chapter: R3.2"),
        ("an empty chapter", {"questions": [], "chapters": GOOD["chapters"] + [
            {"title": "Spare", "purpose": "x", "rules": []}]}, "fewer than 1"),
        ("a question that names no rule", {"questions": [{"rules": [], "question": "Why?"}], "chapters": []},
         "fewer than 1"),
        ("a field outside the form", {"questions": [], "chapters": GOOD["chapters"], "notes": "x"},
         "'notes' is not in the form"),
        ("a chapter without a purpose", {"questions": [], "chapters": [
            {"title": "All", "rules": IDS}]}, "'purpose' is missing"),
        ("not an object", ["chapters"], "must be object"),
    ]
    for label, reply, word in cases:
        kind, probs = CH.check_reply(reply, t)
        check(f"refused (a failed run): {label}", kind == "refused" and any(word in p for p in probs), probs)


# ====================================================================================== 4. a whole round
def section_4():
    print("4. a whole round through the stand-in")
    t = CH.load_test("mini_v1")
    bad = {"questions": [], "chapters": [{"title": "Most", "purpose": "x", "rules": IDS[:-1]}]}
    fake = use(FakePinky(replies=[{"reply": GOOD}, {"reply": ASK}, {"reply": bad}, {"text": "{\"questions\"",
                                                                                     "finish": "length"}]))
    profile, changes = CH.pick_profile("writer-x", ["temperature=0.1"])
    (res, path), out = quiet(CH.run_trial, t, profile, changes, [(1, ""), (2, ""), (3, ""), (4, "")], 1)
    kinds = [r["kind"] for r in res["runs"]]
    check("four runs: chapters, questions, a failed run (rule left out), a failed run (cut off)",
          kinds == ["chapters", "questions", "refused", "refused"], kinds)
    check("the cut-off reply is marked cut off and the round went on", res["runs"][3]["cut_off"]
          and "TRUNCATED" in res["runs"][3]["error"] and not res["stopped"])
    check("each run sends its own seed (1, 2, 3, 4)", [c.get("seed") for c in fake.chats] == [1, 2, 3, 4],
          [c.get("seed") for c in fake.chats])
    check("the answer form is sent as a JSON form, thinking off as effort none, the --setting temperature 0.1",
          all(c["response_format"]["type"] == "json_schema" and c["reasoning_effort"] == "none"
              and c["temperature"] == 0.1 for c in fake.chats))
    check("the model is loaded ONCE for the four runs (the switch before the first call only)",
          fake.status["model-w"] == "loaded" and fake.loads == 1 and len(fake.chats) == 4, fake.loads)
    check("the result is saved as JSON with the test's and the document's SHA-256, the profile and the settings",
          path.is_file() and json.loads(path.read_text(encoding="utf-8"))["test_sha256"] == t["_sha256"]
          and res["settings_set"] == {"temperature": 0.1} and res["profile"].startswith("writer-x+temperature=0.1"))
    md = path.with_suffix(".md").read_text(encoding="utf-8")
    check("the readable .md has every chapter with its rules' TEXT copied by code, and the questions",
          "### Dot" in md and "- R2.2  It moves 5 pixels every 0.1 seconds." in md
          and "Q1 (R2.2): Which direction does the dot move?" in md and "rules in no chapter: R3.2" in md)
    _, out = quiet(CH.print_scorecard, res)
    check("the scorecard counts the runs and says C3-C5 are judged by Claude",
          "1 of 4 run(s) gave chapters" in out and "2 failed" in out and "1 wait for answers (seeds 2)" in out
          and "judged by Claude" in out, out[-600:])
    fake2 = use(FakePinky(replies=[{"reply": GOOD}, {"down": True}]))
    (res2, _), out2 = quiet(CH.run_trial, t, profile, changes, [(1, ""), (2, ""), (3, "")], 1)
    check("a machine problem (the server went away) STOPS the round; the runs before it are kept",
          res2["stopped"].startswith("NETWORK") and len(res2["runs"]) == 1 and len(fake2.chats) == 2)
    fake3 = use(FakePinky(replies=[{"reply": GOOD}, {"reply": GOOD}]))
    rc, out = quiet(CH._main, ["x", "--test", "mini_v1", "--writer", "writer-x", "--runs", "2", "--first-seed", "4"])
    check("from the command line: --writer, --runs 2, --first-seed 4 = seeds 4 and 5, saved, exit 0",
          rc == 0 and [c["seed"] for c in fake3.chats] == [4, 5] and "Saved:" in out, out[-400:])
    rc, out = quiet(CH._main, ["x", "--test", "mini_v1", "--writer", "writer-x", "--show-prompt"])
    check("--show-prompt shows the system text, the prompt and the form and sends nothing",
          rc == 0 and "SYSTEM-TEXT" in out and "R2.2  It moves" in out and "ANSWER FORM" in out
          and len(fake3.chats) == 2, out[-300:])
    rc, out = quiet(CH._main, ["x", "--test", "mini_v1", "--list"])
    check("--list shows the test and its rules and sends nothing", rc == 0 and "R3.2  Then it closes." in out
          and len(fake3.chats) == 2, out[-300:])
    rc, out = quiet(CH._main, ["x", "--test", "mini_v1"])
    check("no --writer: a plain STOP", rc == 1 and "Name the writer" in out, out[-200:])
    ok, text = refused(lambda: CH.make_client(PROFILES.profile("code-a"), TMP / "x.jsonl"), "llamacpp profile")
    check("a writer that is not a llama.cpp profile is refused", ok, text)
    return path


# ====================================================================================== 5. the question round
def answers_file(result_name, runs, name="ans.json"):
    (TMP / "level_tests" / "answers").mkdir(parents=True, exist_ok=True)
    data = {"format": CH.ANSWERS_FORMAT, "result": result_name, "runs": runs}
    (TMP / "level_tests" / "answers" / name).write_text(json.dumps(data), encoding="utf-8")
    return name


def section_5(path1):
    print("5. the question round (--continue)")
    first = json.loads(path1.read_text(encoding="utf-8"))
    q = first["runs"][1]["reply"]["questions"][0]["question"]
    good = answers_file(path1.name, {"2": [{"question": q, "answer": "Down and right.", "key": "K1"}]})
    fake = use(FakePinky(replies=[{"reply": GOOD}]))
    rc, out = quiet(CH.main, ["x", "--continue", path1.name, "--answers", good])
    newest = sorted((TMP / "level_tests" / "results").glob("*_round2_*.json"))
    res = json.loads(newest[-1].read_text(encoding="utf-8")) if newest else {}
    check("round 2 runs ONLY the run that asked (seed 2), with the same seed and the same --setting",
          rc == 0 and len(fake.chats) == 1 and fake.chats[0]["seed"] == 2 and fake.chats[0]["temperature"] == 0.1,
          out[-500:])
    prompt = fake.chats[0]["messages"][1]["content"] if fake.chats else ""
    check("round 2's prompt has the round-2 text and the answer under the document",
          "ROUND2-TEXT" in prompt and "Q1 (R2.2): Which direction does the dot move?\nA1: Down and right." in prompt)
    check("the runs that did not ask (seeds 1, 3, 4) are carried over, round 2 records where it came from",
          sorted(r["seed"] for r in res.get("carried", [])) == [1, 3, 4] and res.get("continued_from") == path1.name
          and res.get("round") == 2 and res["runs"][0]["kind"] == "chapters")
    wrong = answers_file("other_result.json", {"2": [{"question": q, "answer": "x"}]}, "w1.json")
    rc, out = quiet(CH._main, ["x", "--continue", path1.name, "--answers", wrong])
    check("an answers file for another result is refused", rc == 1 and "answers 'other_result.json'" in out, out[-300:])
    none = answers_file(path1.name, {"2": []}, "w2.json")
    rc, out = quiet(CH._main, ["x", "--continue", path1.name, "--answers", none])
    check("an answers file that misses an answer is refused", rc == 1 and "must answer all 1 question" in out, out[-300:])
    empty = answers_file(path1.name, {"2": [{"question": q, "answer": " "}]}, "w3.json")
    rc, out = quiet(CH._main, ["x", "--continue", path1.name, "--answers", empty])
    check("an empty answer is refused", rc == 1 and "answer 1 is empty" in out, out[-300:])
    other = answers_file(path1.name, {"2": [{"question": "Something else?", "answer": "x"}]}, "w4.json")
    rc, out = quiet(CH._main, ["x", "--continue", path1.name, "--answers", other])
    check("an answer to another question than the one asked is refused", rc == 1 and "another question" in out,
          out[-300:])
    rc, out = quiet(CH._main, ["x", "--continue", path1.name])
    check("--continue without --answers is refused", rc == 1 and "needs --answers" in out, out[-300:])
    t = CH.load_test("mini_v1")
    use(FakePinky(replies=[{"reply": ASK}]))
    profile, changes = CH.pick_profile("writer-x", [])
    (res3, _), _ = quiet(CH.run_trial, t, profile, changes, [(5, "Q1: x\nA1: y")], 3)
    check("questions after the last allowed question round (round 3 of max 2) are a failed run",
          res3["runs"][0]["kind"] == "refused" and "at most 2 question rounds" in res3["runs"][0]["problems"][0])
    make_test(level="changed")                    # the same document, a changed test file
    use(FakePinky(replies=[{"reply": GOOD}]))
    rc, out = quiet(CH._main, ["x", "--continue", path1.name, "--answers", good])
    check("a test file changed between the rounds is refused", rc == 1 and "changed since" in out, out[-300:])


def main():
    path1 = None
    for fn in (section_1, section_2, section_3):
        fn()
    path1 = section_4()
    section_5(path1)
    failed = [r for r in RESULTS if not r[1]]
    print()
    if failed:
        print(f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
        return 1
    print(f"ALL {len(RESULTS)} CHECKS PASSED")
    return 0


if __name__ == "__main__":
    try:
        code = main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(code)

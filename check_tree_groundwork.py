r"""check_tree_groundwork.py - self-check of the tree redesign's groundwork (CR 55; roadmap.md section 39, phase 2).

VERSION 1.1.1  (2026-12-05, CR 76; 1.1.0 CR 75; 1.0.3 CR 58; 1.0.2, CR 55 after CR 53)

Checks, on any computer, with NO Pinky, NO Gemini and NO API key:
  1. the JSON answer forms (engine\schemas): they load, good answers pass, broken answers are caught;
     (1.1.0) the check form narrowed to one part's numbers (check_form)
  2. the failure reason codes (engine\reason_codes.py): every code has a route; the checker's codes are known;
     the early stop on a repeated problem
  3. the prompt-size alarm (engine\prompt_size.py): OK / WARN / STOP at the right sizes
  4. practice mode (engine\practice_link.py) through the REAL local planner door: stored answers come back in
     order, a form is sent as structured output, planned failures arrive with the right kind, a script out of
     step is caught
  5. practice mode through engine\pinky_link.py: no Pinky is asked; the worker answers come from the script
  6. if you have made data\practice\example.json: it is a valid practice script; (1.0.2) every script in
     data\practice\ names only the models of your list's local_planner and checker roles (else practice mode would
     stop "out of step" at the first call)
It works in a temporary workspace; your real database and projects are NOT touched. The practice scripts it uses
are written into that temporary folder and removed at the end.

Usage (from C:\AI\Orchestrator\code):
    python check_tree_groundwork.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.1.1  2026-12-05  CR 76: its stored check answers use the answer form version 4 (each line with its copied "text");
                   1 new check: a line without its text is outside the form (40 checks).
1.1.0  2026-12-05  CR 75: its stored check answer uses the answer form version 3 (by number: A1, C1, R3.4); 3 new
                   checks of schemas.check_form (exactly the part's A and C numbers, only known R numbers, an empty
                   section stays empty) (39 checks).
1.0.3  2026-12-04  CR 58: its stored check answer uses the checker's answer form version 2 (five check sections). Nothing
                   else changed (36 checks).
1.0.2  2026-12-04  independent review before CR 55 (36 checks): the planner door shows the prompt alarm only for the
                   tree's calls (with a form) and always logs it; your practice scripts must name your list's maker
                   and checker models (the staged scripts still named Gemma's old tag and would have stopped).
1.0.1  2026-12-04  CR 55 (re-based on CR 53's model profiles): the checker's client is made from the checker role's
                   profile (its model and settings come from data\model_profiles.json).
1.0.0  2026-12-04  new (first draft, staged but never applied).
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
REAL_PRACTICE_DIR = (HERE.parent / "data" / "practice")          # the user's own scripts (only read, step 6)

TMP = Path(tempfile.mkdtemp(prefix="treecheck_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)                      # before conductor_config is imported
os.environ.pop("ORCHESTRATOR_PRACTICE", None)                     # the check switches practice mode itself

import conductor_config as cfg                     # noqa: E402
import local_planner_client as LP                  # noqa: E402
from engine import schemas, reason_codes as RC, prompt_size as PS, practice_link as PL, pinky_link  # noqa: E402

RESULTS = []
QWEN = cfg.LOCAL_PLANNER_MODEL
GEMMA = cfg.CHECKER_MODEL


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


GOOD_SPLIT = {"children": [
    {"name": "AlphabetLogic", "purpose": "letters, timing and the sum", "provides": ["AlphabetLogic.Next(char)"],
     "needs": [], "owned_classes": ["AlphabetLogic"]},
    {"name": "AlphabetWindow", "purpose": "the window and the typing", "provides": ["AlphabetWindow"],
     "needs": ["AlphabetLogic.Next(char)"], "owned_classes": ["AlphabetWindow"]}],
    "covers_all": "the logic and the window together are the whole program"}
GOOD_CHECK = {"verdict": "FAIL", "reason_code": "CONTRACT_MISMATCH",
              "acceptance": [{"id": "A1", "text": "the window calls Next with a char", "ok": True, "note": ""}],
              "constraints": [],
              "parent_rules": [{"id": "R3.4", "text": "Line 2, backward: Z appears at 6.5 s.", "ok": False,
                                "note": "Next takes a string, not a char"}], "added": [],
              "problem": "Next takes a string, the parent's contract says char (R3.4)", "hint": "use char"}


def write_script(name, answers, about="check"):
    path = TMP / "practice" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"about": about, "answers": answers}, indent=2), encoding="utf-8")
    return path


def main() -> int:
    print(f"check_tree_groundwork 1.0.1   conductor_config {cfg.CONFIG_VERSION}   local_planner_client "
          f"{LP.CLIENT_VERSION}\nTemporary workspace: {TMP}\n")

    # ============================================================== 1. answer forms
    print("1. the JSON answer forms (engine\\schemas)")
    forms = {}
    try:
        forms = {n: schemas.load(n) for n in schemas.FORM_NAMES}
        check("all 4 forms load", len(forms) == 4)
    except Exception as e:
        check("all 4 forms load", False, f"{type(e).__name__}: {e}")
        return 1
    check("a good split answer fits", schemas.validate(GOOD_SPLIT, forms["split_answer"]) == [])
    bad = json.loads(json.dumps(GOOD_SPLIT))
    del bad["covers_all"]
    bad["children"][0]["colour"] = "red"
    bad["children"][1]["purpose"] = ""
    p = schemas.validate(bad, forms["split_answer"])
    check("a broken split answer: missing field, extra field and empty text all named", len(p) == 3
          and any("covers_all" in x for x in p) and any("colour" in x for x in p)
          and any("children[1].purpose" in x for x in p), p)
    check("a good check answer fits", schemas.validate(GOOD_CHECK, forms["check_answer"]) == [])
    p = schemas.validate(dict(GOOD_CHECK, verdict="MAYBE"), forms["check_answer"])
    check("a check answer with verdict MAYBE is refused", len(p) == 1 and "MAYBE" in p[0], p)
    narrow = schemas.check_form(["A1", "A2"], [], ["R3.4", "R4.2"])                         # (1.1.0)
    good2 = dict(GOOD_CHECK, acceptance=[{"id": "A1", "text": "x", "ok": True, "note": ""},
                                         {"id": "A2", "text": "y", "ok": True, "note": ""}])
    check("(1.1.0) the check form narrowed to a part: exactly its A numbers fit", schemas.validate(good2, narrow) == [])
    p = schemas.validate(GOOD_CHECK, narrow)
    check("(1.1.0) the narrowed form refuses a missing A number", any("acceptance" in x for x in p), p)
    p = schemas.validate(dict(good2, parent_rules=[{"id": "R9.9", "text": "z", "ok": True, "note": ""}],
                              constraints=[{"id": "C1", "text": "w", "ok": True, "note": ""}]), narrow)
    check("(1.1.0) the narrowed form refuses an unknown R number and a C line when the part has no constraints",
          any("R9.9" in x for x in p) and any("constraints" in x for x in p), p)
    p = schemas.validate(dict(GOOD_CHECK, acceptance=[{"id": "A1", "ok": True, "note": ""}]), forms["check_answer"])
    check("(1.1.1) a check line without its copied text is outside the form", any("'text' is missing" in x for x in p), p)
    node = {"id": "N1", "parent": None, "name": "AlphabetAdder", "level": 0, "kind": "branch", "purpose": "the program",
            "contract": {"provides": ["a running program"], "needs": []}, "constraints": [],
            "acceptance": ["the window opens"], "owned_classes": [], "children": ["N1.1", "N1.2"], "work_order": None}
    check("a top node fits the node form (parent and work order may be empty)",
          schemas.validate(node, forms["node"]) == [])
    check("a node with level 'one' is refused", schemas.validate(dict(node, level="one"), forms["node"]) != [])
    sent = schemas.for_ollama(forms["specify_answer"])
    check("the form sent to Ollama has no title or description",
          "title" not in sent and "description" not in sent and sent.get("type") == "object")
    try:
        schemas.load("nonsense")
        check("an unknown form name is refused", False)
    except ValueError:
        check("an unknown form name is refused", True)

    # ============================================================== 2. reason codes
    print("2. the failure reason codes (engine\\reason_codes.py)")
    check("every code has a known route", all(r in RC.ROUTES for r, _ in RC.REASONS.values()))
    enum = set(forms["check_answer"]["properties"]["reason_code"]["enum"]) - {"NONE"}
    check("the check form's reason codes are exactly the checker's codes", enum == set(RC.CHECKER_CODES),
          sorted(enum ^ set(RC.CHECKER_CODES)))
    check("routes: TOO_BIG -> RESPLIT, CONTRACT_MISMATCH -> PARENT, MODEL_SLIP -> RETRY, SPEC_UNCLEAR -> ASK_USER",
          RC.route_for("TOO_BIG") == "RESPLIT" and RC.route_for("contract_mismatch") == "PARENT"
          and RC.route_for("MODEL_SLIP") == "RETRY" and RC.route_for("SPEC_UNCLEAR") == "ASK_USER")
    check("an unknown code asks the user", RC.route_for("WHATEVER") == "ASK_USER")
    check("the same problem again is seen (case, spaces and full stop ignored)",
          RC.is_repeated(["Next takes a string."], "next  takes a STRING")
          and not RC.is_repeated(["Next takes a string"], "Next is missing") and not RC.is_repeated([], ""))

    # ============================================================== 3. prompt-size alarm
    print("3. the prompt-size alarm (engine\\prompt_size.py)")
    per = cfg.PROMPT_ALARM_CHARS_PER_TOKEN
    small = PS.check_prompt("system", "a short prompt")
    warn = PS.check_prompt("", "x" * int(cfg.PROMPT_ALARM_WARN_TOKENS * per), "split N1")
    stop = PS.check_prompt("", "x" * int(cfg.PROMPT_ALARM_STOP_TOKENS * per), "split N1")
    check("a short prompt is OK with no message", small.level == "OK" and small.message == "")
    check("at the warning size: WARN, naming the purpose", warn.level == "WARN" and "split N1" in warn.message,
          warn)
    check("at the stop size: STOP", stop.level == "STOP" and "Nothing may be sent" in stop.message, stop)
    check("the stop size is far below Qwen's 32K window", cfg.PROMPT_ALARM_STOP_TOKENS <= 32768 // 2)

    # ============================================================== 4. practice mode: the planner door
    print("4. practice mode through the local planner door")
    saved_script = cfg.PRACTICE_SCRIPT
    try:
        path = write_script("door", [
            {"model": QWEN, "match": "split", "reply": GOOD_SPLIT},
            {"model": GEMMA, "reply": GOOD_CHECK},
            {"model": QWEN, "fail": "TRUNCATED"},
            {"model": QWEN, "reply_text": "this is not json"},
            {"model": QWEN, "fail": "NETWORK"},
            {"model": QWEN, "match": "window", "reply": {}},
        ])
        cfg.PRACTICE_SCRIPT = "door"
        check("practice mode is on when the setting names a script", PL.is_on() and PL.script_path() == path)
        PL.start(path)
        said = []
        qwen = LP.LocalPlannerClient(log_path=TMP / "practice_log.jsonl", say=said.append)
        check("the door uses the practice stand-in and says so", qwen.transport is PL.transport and qwen.practice)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            got = qwen.generate_json("You split one branch.", "Please split N1 into its children.", purpose="split N1",
                                     form=forms["split_answer"])
        check("answer 1: the stored split comes back and fits its form",
              got == GOOD_SPLIT and schemas.validate(got, forms["split_answer"]) == [])
        check("the screen says [PRACTICE]", "[PRACTICE]" in out.getvalue() and any("[PRACTICE]" in s for s in said),
              out.getvalue())
        rec = json.loads((TMP / "practice_log.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        check("the log records practice, the form's name and the alarm level",
              rec.get("practice") is True and rec.get("form") == "split_answer" and rec.get("prompt_alarm") == "OK", rec)
        gemma = LP.LocalPlannerClient(profile=cfg.CHECKER_PROFILE, say=lambda s: None)
        with contextlib.redirect_stdout(io.StringIO()):
            verdict = gemma.generate_json("You check one piece.", "Check N1.1.", form=forms["check_answer"])
        check("answer 2: Gemma's stored check comes back; its reason code routes to the parent",
              verdict == GOOD_CHECK and RC.route_for(verdict["reason_code"]) == "PARENT")
        kinds = []
        for _ in range(3):
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    qwen.generate_json("s", "p")
                kinds.append("no error")
            except LP.PlannerError as e:
                kinds.append(e.kind)
        check("answers 3-5: planned failures arrive as TRUNCATED, BAD_JSON, NETWORK",
              kinds == ["TRUNCATED", "BAD_JSON", "NETWORK"], kinds)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                qwen.generate_json("s", "a prompt about something else")
            check("answer 6: a prompt without the expected word is caught (script out of step)", False)
        except LP.PlannerError as e:
            check("answer 6: a prompt without the expected word is caught (script out of step)",
                  e.kind == "PRACTICE" and "window" in e.message, e)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                qwen.generate_json("s", "window")
            check("a script that has run out is caught", False)
        except LP.PlannerError as e:
            check("a script that has run out is caught", e.kind == "PRACTICE" and "run out" in e.message, e)
        PL.start(write_script("wrong_model", [{"model": GEMMA, "reply": {}}]))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                qwen.generate_json("s", "p")
            check("an answer for the wrong model is caught", False)
        except LP.PlannerError as e:
            check("an answer for the wrong model is caught", e.kind == "PRACTICE" and GEMMA in e.message, e)
        # (1.0.2) an over-size prompt WITHOUT a form (ingest's planner) shows no alarm line, WITH a form it does;
        # the level is logged either way
        big = "x" * int(cfg.PROMPT_ALARM_WARN_TOKENS * cfg.PROMPT_ALARM_CHARS_PER_TOKEN)
        PL.start(write_script("alarm", [{"model": QWEN, "reply": {}}, {"model": QWEN, "reply": GOOD_SPLIT}]))
        shown = []
        door = LP.LocalPlannerClient(log_path=TMP / "alarm_log.jsonl", say=shown.append)
        with contextlib.redirect_stdout(io.StringIO()):
            door.generate_json("s", big, purpose="work order X")
            plain = [t for t in shown if "PROMPT ALARM" in t]
            door.generate_json("s", big, purpose="split N1", form=forms["split_answer"])
        tree = [t for t in shown if "PROMPT ALARM" in t]
        levels = [json.loads(x).get("prompt_alarm") for x in
                  (TMP / "alarm_log.jsonl").read_text(encoding="utf-8").splitlines()]
        check("the door's alarm line: not shown for ingest's prompts (no form), shown for the tree's; logged for both",
              plain == [] and len(tree) == 1 and levels == ["WARN", "WARN"], (plain, tree, levels))

        # ========================================================== 5. practice mode: pinky_link
        print("5. practice mode through engine\\pinky_link.py")
        PL.start(write_script("worker", [
            {"worker": True, "answer": {"status": "SUCCESS", "code": "public class A {}"}},
            {"worker": True, "answer": {"status": "FAILED", "error_kind": "BUILD_FAILED", "message": "CS1002"}},
            {"model": QWEN, "reply": {}},
        ]))
        with contextlib.redirect_stdout(io.StringIO()):
            host, why = pinky_link.find_pinky(tuple(cfg.PINKY_HOSTS), cfg.PINKY_PORT, 0.1)
            ok, line = pinky_link.check_coder_model(tuple(cfg.PINKY_HOSTS), cfg.OLLAMA_PORT, cfg.CODER_MODEL,
                                                    cfg.CODER_NUM_CTX, 0.1, 0.1, say=lambda s: None)
            a1 = pinky_link.post_attempt(host, cfg.PINKY_PORT, {"step": 1}, 0.1)
            a2 = pinky_link.post_attempt(host, cfg.PINKY_PORT, {"step": 1}, 0.1)
            a3 = pinky_link.post_attempt(host, cfg.PINKY_PORT, {"step": 1}, 0.1)
        check("find_pinky answers 'practice' without asking any address (the real addresses are not contacted)", host == "practice" and why == "")
        check("the model check passes and says PRACTICE MODE", ok and "PRACTICE MODE" in line, line)
        check("worker answers 1 and 2 come from the script (SUCCESS, FAILED)",
              a1.get("status") == "SUCCESS" and a2.get("status") == "FAILED" and a1.get("practice") is True)
        check("a model answer where a worker answer is due: INFRA_ERROR (nothing counted), not a crash",
              a3.get("status") == "INFRA_ERROR" and a3.get("error_kind") == "PRACTICE", a3)
    except Exception as e:                                          # a crash is a FAIL, not a traceback
        check("sections 4-5 ran to the end", False, f"{type(e).__name__}: {e}")
    finally:
        cfg.PRACTICE_SCRIPT = saved_script
    check("practice mode is off again afterwards", not PL.is_on())

    # ============================================================== 6. the user's own example script (optional)
    example = REAL_PRACTICE_DIR / "example.json"
    print(f"6. your example practice script ({example})")
    if example.exists():
        try:
            s = PL.PracticeScript(example)
            check("data\\practice\\example.json is a valid practice script", len(s.answers) > 0)
        except Exception as e:
            check("data\\practice\\example.json is a valid practice script", False, str(e))
    else:
        print("  (not there - nothing to check)")
    tree_models = {QWEN, GEMMA}                     # (1.0.2) your list's maker and checker models
    odd = []
    for f in sorted(REAL_PRACTICE_DIR.glob("*.json")) if REAL_PRACTICE_DIR.is_dir() else []:
        try:
            named = {str(a.get("model")) for a in PL.PracticeScript(f).answers if a.get("model")}
        except Exception as e:
            odd.append(f"{f.name}: {e}")
            continue
        odd += [f"{f.name} names {m}" for m in sorted(named - tree_models)]
    check(f"your practice scripts name only your list's maker and checker models ({', '.join(sorted(tree_models))}); "
          "if not: python check_tree_two_level.py --write-example, and edit your own scripts", odd == [], "; ".join(odd))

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
    sys.exit(run_log.run("check_tree_groundwork", main))

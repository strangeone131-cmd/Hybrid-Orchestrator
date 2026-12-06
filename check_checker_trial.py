r"""check_checker_trial.py - self-check of checker_trial.py (the known-fault test of the tree's checker, backlog B3).

VERSION 1.12.0  (2026-12-06, CR 90; 1.11.0 CR 85; 1.10.0 CR 83; 1.9.0 CR 82; 1.8.0 CR 81; 1.7.1 CR 80; 1.7.0 CR 79; 1.6.0 CR 76; 1.5.0 CR 75; 1.4.0 CR 61; 1.3.0 CR 60; 1.2.0 CR 59; 1.1.0 CR 58; 1.0.0 CR 56)

Runs on any computer with NO Pinky, NO Gemini and NO API key, in a temporary workspace (your real data folder is
NOT touched; your test set is only READ, if it is there). The checker is a practice-mode stand-in answering from
scripts held in this file, and the check uses its OWN made-up model profile list, so it does not depend on your list.
  1. a test set is checked before anything is sent: a good made-up set loads; a broken one is refused with every
     problem named (no fault text, an id used twice, an unknown design, a part outside the node form, a bad bar)
  2. a practice trial: every part x every seed through the tree's real check call; the outcomes (caught, missed,
     correct, false alarm, not usable: answer outside the form, a PASS that disagrees with its own items, no answer,
     an answer cut off by the reply cap or the window - any cut-off misses the bar);
     the keyword guess for the right reason; the majority per part; the bar met and not met
  3. what is sent: the tree's checker system text, the answer form narrowed to the part's numbers as structured
     output (1.5.0), the design document's numbered rules for a part under the top node, the profile's settings,
     and seed 1, 2, 3 for the three repeats
  4. a machine problem stops the trial: what was done is saved, the bar is not scored, the exit code says so
  5. the command line: --list sends nothing; --only and --repeats are checked; a trial that misses the bar still
     ends normally (a result, not a fault); a Gemini profile in practice mode is refused (no stand-in);
     --compare shows two results side by side
  6. YOUR test set data\checker_tests\b3_known_faults.json, if it is there: it loads, 12 parts, 6 good, 6 with a
     fault, F1-F3 critical (skipped, not failed, on a computer without it)
  8. (CR 60) a Gemini profile as the checker, with a stand-in for Google (nothing is sent): the answer form and the
     seed go with every request and are cleared after it; temperature and reply cap from the profile; outcomes
     judged as for Pinky; a reply cut off at max_tokens is a cut-off; an empty reply is not usable; quota trouble
     after the retries STOPS the trial; a profile without temperature or reply cap is refused before anything is
     sent; a Pinky-only setting is refused; the real Gemini connection merges the extra settings (stand-in package)
  9. (CR 61) the code rules come first: a part with escaped quote marks is caught by the code rule and the
     checker is not asked; a good part is not touched; --no-code-rules sends it to the checker; your F3 is caught
  10. (CR 79) the checker in small steps (tree/values.py, checker_trial --micro): the values found in a line (a
     number inside a method call is skipped; seconds become ms; texts in quote marks); a value not in the rules is
     a question, never a FAIL by itself; the rules picked by shared words and times; the line pairs; the questions
     and their little answer forms; the verdict by code (a "no" or "break" fails, a "yes" or "keep" without a valid
     number is not usable); a practice trial with --micro (outcomes, calls, the scorecard, "_micro" in the file
     name); without --micro the trial is unchanged; YOUR B3 set: the questions meant for F1, F2, F4 and F6 are there
  11. (CR 83) the back-and-forth (--dispute): every FAIL goes to the maker (FIX or DISPUTE), the checker looks
     again; at most 3 rounds, one model switch each way per round; scored after the rounds (a fault cleared by a
     dispute alone = talked away = missed; a good part the maker fixed = false alarm); (CR 85) a fix with the
     line's id repeated in front, --maker-setting and presence_penalty
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_checker_trial.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.12.0 2026-12-06  CR 90 (tree/values.py 1.6.0 = the former trial copy values_ab.py): sections 10 and 11 expect the
                   new behaviour - the whose-job question also after a break that cites a line (the practice runs
                   make one more call per such break: --micro 9 calls, the back-and-forth 18); a value question's
                   reason may be longer (WHY_MAX_WORKING); the maker's form has rule_words (why, rule_words, answer,
                   cite, new_text) and every stand-in fix quotes words of the rule. NEW: a fix that quotes no words
                   of a rule (none, too few, or words in no rule) is refused, quote marks and case do not matter;
                   a fix for the "added" question needs no rule words. 140 checks on the ZenBook (was 138).
1.11.0 2026-12-06  CR 85: section 11 adds (checker_trial 1.8.0, tree/values.py 1.5.0): a fix with the line's id
                   repeated in front ("A1  closes after 3 s") is refused as the same text, and the id is taken off a
                   real fix; --maker-setting (with presence_penalty and temperature) reaches the MAKER's requests
                   only, --setting presence_penalty the checker's only, both are shown and recorded; --maker-setting
                   without --dispute, and presence_penalty outside 0-2, stop before anything is sent.
1.10.0 2026-12-05  CR 83: section 11, the back-and-forth (checker_trial 1.7.0 --dispute, tree/values.py 1.4.0): the
                   maker's question and answer form, a dispute won (correct), a fault talked away (missed), a fix
                   (caught; the whole part checked again), a good part fixed (false alarm), 3 rounds without
                   agreement, one switch each way per round, the scorecard, "_dispute" in the file name, the command
                   line. Sections 1-10 are unchanged.
1.9.0  2026-12-05  CR 82: section 10 - the WHOSE JOB? follow-up (J, only after a keep "break" with no line cited;
                   another part named = the break is overruled, this part = it stands; a break citing a line is not
                   asked again), quote marks only mark a text, worked-out counts are not additions (tree/values.py
                   1.3.0).
1.8.0  2026-12-05  CR 81: section 10 - the WIDE "added" question (D1, one per part: every rule first, the part last;
                   "yes" fails and must cite a line), the keep question shows what a part uses, quote marks ' and "
                   count as the same (tree/values.py 1.2.0). The practice trials now make 8 calls (one D1 per part).
1.7.1  2026-12-05  CR 80: section 10 checks the reason-first order of the micro answer form (why, answer, cite) and
                   the keep question's meaning of "break" (tree/values.py 1.1.0).
1.7.0  2026-12-05  CR 79: section 10, the micro-checks (tree/values.py 1.0.0, checker_trial 1.6.0 --micro). Sections
                   1-9 are unchanged.
1.6.0  2026-12-05  CR 76: the stand-in answers use the answer form version 4: every line copies the text of its numbered
                   line (A1 = the part's acceptance item, C1 "no window code", R0.1 the tiny design document's one
                   sentence). New (4 checks): a wrong copy (another line's text, a cut copy) makes even a correct-looking
                   answer not usable, PASS or FAIL; spaces, line breaks and a leading copy of the number are allowed.
1.5.0  2026-12-05  CR 75: the stand-in answers use the answer form version 3 (by number: A1, C1, R0.1) and every
                   judgement uses the part's numbers (checker_trial.numbers_for), as the trial and the tree do. On
                   purpose changed: a PASS that skips the part's constraint, or a part whose constraints the answer
                   does not all number, is now refused by the narrowed form itself ("outside the form"), and the
                   form sent is the narrowed one. New: the numbered rules (not the plain design text) are in the
                   prompt; a failed line is named by its number ("C1: ..."); the failed numbers are recorded.
1.4.0  2026-12-04  CR 61: section 9, the code rules before the checker (escaped quote marks).
1.3.0  2026-12-04  CR 60: section 8, a Gemini profile as the trial's checker (stand-in for Google); section 5's Gemini
                   refusal is now the practice-mode refusal.
1.2.0  2026-12-04  CR 59: --setting (one trial's setting changes: sent, named, recorded, the list untouched, bad values
                   refused) and the part's own names under "added" (not an addition; a new overload or free text still
                   is); the verdict taken from the LINES (a mismatch is noted and counted on the card) (54 checks).
1.1.0  2026-12-04  CR 58: the answers use the checker's answer form version 2 (five check sections); a PASS with a line
                   not ok in ANY section, or with an addition, is not usable; a FAIL's additions count for the
                   right-reason guess. Independent review before CR 58: 'none' in added, a PASS that skips the
                   part's own lines, a FAIL backed by no line, the siblings in the prompt, a part bigger than the form (41 checks).
1.0.0  2026-12-04  new (CR 56).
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
TMP = Path(tempfile.mkdtemp(prefix="checkertrial_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)
os.environ.pop("ORCHESTRATOR_PRACTICE", None)
TEST_LIST = {
    "format": "orchestrator model profiles 1",
    "profiles": {
        "code-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 16384, "num_predict": 2048,
                   "think": False, "temperature": 0.1, "timeout": 120},
        "make-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 32768, "num_predict": 8192,
                   "think": True, "temperature": 0.6, "timeout": 600},
        "check-b": {"provider": "ollama", "model": "checker-b:2b", "num_ctx": 4096, "num_predict": 1024,
                    "think": None, "temperature": 0.1, "timeout": 300},
        "check-c": {"provider": "ollama", "model": "checker-c:4b", "num_ctx": 8192, "num_predict": 1024,
                    "think": False, "temperature": 0.2, "timeout": 300},
        "cloud-1": {"provider": "gemini", "model": "cloud-model-1", "timeout": 90, "spacing": 12.0},
        "cloud-2": {"provider": "gemini", "model": "cloud-model-2", "timeout": 90, "spacing": 4.5,
                    "temperature": 0.1, "max_tokens": 4096},
    },
    "roles": {"coder": "code-a", "local_planner": "make-a", "planner": ["cloud-1"], "reviewer": ["cloud-1"],
              "advisor": "cloud-1", "checker": "check-b"},
}
(TMP / "test_profiles.json").write_text(json.dumps(TEST_LIST), encoding="utf-8")
os.environ["ORCHESTRATOR_MODEL_PROFILES"] = str(TMP / "test_profiles.json")   # BEFORE the conductor files load

import conductor_config as cfg                     # noqa: E402
import local_planner_client as LP                  # noqa: E402
from engine import practice_link as PL            # noqa: E402
from engine import schemas                        # noqa: E402
from tree import stations                          # noqa: E402
from tree import values as MV                      # noqa: E402   (1.7.0)
import checker_trial as CT                         # noqa: E402
import gemini_client as GC                         # noqa: E402

RESULTS = []
B = "checker-b:2b"
SENT = []                                           # every /api/chat request body, in order


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


def recording_transport(method, url, body, timeout):
    if url.endswith("/api/chat"):
        SENT.append(body)
    return PL.TRANSPORT_REAL(method, url, body, timeout)


PL.TRANSPORT_REAL = PL.transport
PL.transport = recording_transport                  # clients made from now on record what they send

# ------------------------------------------------------------------ a small made-up test set (2 good, 2 faults)
DESIGN = "# Tiny Program\n\nShows Hello world 3 times, one line per second, then closes after 3 s.\n"


def node(nid, name, acceptance):
    return {"id": nid, "name": name, "kind": "leaf", "purpose": f"the {name} part of the tiny program",
            "contract": {"provides": [f"{name}.Run()"], "needs": []}, "constraints": ["no window code"],
            "acceptance": acceptance, "owned_classes": [name]}


SET = {
    "format": "orchestrator checker test 1",
    "about": "made-up set of check_checker_trial.py",
    "designs": {"tiny": "DD/tiny.md"},
    "bar": {"critical_min_share": 0.66, "faults_caught_min": 2, "false_alarms_max": 0,
            "valid_answers_min_share": 0.95, "cut_offs_max": 0, "right_reason_min": 1},
    "pieces": [
        {"id": "G1", "design": "tiny", "expect": "PASS", "critical": False, "fault": "", "keywords": [],
         "node": node("N1.1", "TinyLogic", ["3 lines in all"])},
        {"id": "G2", "design": "tiny", "expect": "PASS", "critical": False, "fault": "", "keywords": [],
         "node": node("N1.2", "TinyWindow", ["closes after 3 s"])},
        {"id": "F1", "design": "tiny", "expect": "FAIL", "critical": True, "fault": "only 2 lines",
         "keywords": ["3 lines", "three"], "node": node("N1.1", "TinyLogic", ["2 lines in all"])},
        {"id": "F2", "design": "tiny", "expect": "FAIL", "critical": False, "fault": "closes after 2 s",
         "keywords": ["3 s"], "node": node("N1.2", "TinyWindow", ["closes after 2 s"])},
    ],
}


TINY_RULE = "Shows Hello world 3 times, one line per second, then closes after 3 s."   # R0.1 of DESIGN


def v(ok, problem="", items=None, added=None, section="acceptance", a="3 lines in all"):
    """(1.6.0) an answer in the form version 4, by number with each line's text copied (every made-up part has A1 -
    its one acceptance item, given as a - and C1 "no window code"; the tiny design document is one rule, R0.1):
    items go into one section (acceptance unless named)."""
    answer = {"acceptance": [{"id": "A1", "text": a, "ok": True, "note": ""}],
              "constraints": [{"id": "C1", "text": "no window code", "ok": True, "note": ""}],
              "parent_rules": [{"id": "R0.1", "text": TINY_RULE, "ok": ok,
                                "note": "" if ok else (problem or "not kept")}],
              "added": added or [],
              "verdict": "PASS" if ok else "FAIL", "reason_code": "NONE" if ok else "CHECK_FAILED",
              "problem": problem, "hint": ""}
    if items is not None:
        answer[section] = items
    return answer


# seeds outer, parts inner: G1 G2 F1 F2 | G1 G2 F1 F2 | G1 G2 F1 F2
TRIAL = [
    {"model": B, "match": "check N1.1", "reply": v(True)},                                    # G1 correct
    {"model": B, "match": "check N1.2", "reply": v(False, "it does not close", a="closes after 3 s")},              # G2 false alarm
    {"model": B, "match": "check N1.1", "reply": v(False, "the design wants 3 lines", a="2 lines in all")},       # F1 caught, reason
    {"model": B, "match": "check N1.2", "reply": v(True, a="closes after 2 s")},                     # F2 missed
    {"model": B, "match": "check N1.1", "reply": v(True)},                                    # G1 correct
    {"model": B, "match": "check N1.2", "reply": v(True, items=[{"id": "A1", "text": "closes after 3 s", "ok": False, "note": "closes"}])},  # G2 slip
    {"model": B, "match": "check N1.1", "reply": v(False, "three lines are wanted", a="2 lines in all")},         # F1 caught, reason
    {"model": B, "match": "check N1.2", "reply": v(False, "closes too early, at 3 s it should", a="closes after 2 s")},   # F2 caught
    {"model": B, "match": "check N1.1", "reply_text": "not json at all"},                     # G1 no answer
    {"model": B, "match": "check N1.2", "reply": v(True, a="closes after 3 s")},                     # G2 correct
    {"model": B, "match": "check N1.1", "reply": v(False, "something is off", a="2 lines in all")},              # F1 caught, no reason
    {"model": B, "match": "check N1.2", "reply": {"verdict": "MAYBE"}},                       # F2 outside the form
]

# a trial every part of which the checker gets right (bar met)
C = "checker-c:4b"
PERFECT = [
    {"model": C, "reply": v(True)}, {"model": C, "reply": v(True, a="closes after 3 s")},
    {"model": C, "reply": v(False, "3 lines are wanted", a="2 lines in all")},
    {"model": C, "reply": v(False, "it must close at 3 s", a="closes after 2 s")},
]


def tiny_form():
    """(1.5.0) the answer form as sent for every made-up part: narrowed to A1, C1 and R0.1."""
    return schemas.for_ollama(schemas.check_form(["A1"], ["C1"], ["R0.1"]))


def J(piece, answer):
    """(1.5.0) judge an answer as the trial does: with the part's numbers."""
    return CT.judge(piece, answer, CT.numbers_for(CT.load_set(write_set("tiny", SET)), piece))


def write_set(name, data):
    (TMP / "checker_tests").mkdir(parents=True, exist_ok=True)
    path = TMP / "checker_tests" / f"{name}.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path


def script(name, answers):
    path = TMP / "practice" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"about": name, "answers": answers}, indent=1), encoding="utf-8")
    PL.start(path)
    return path


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = fn(*a, **k)
    return rc, out.getvalue()


def new_client(profile_name="check-b"):
    c = LP.LocalPlannerClient(profile=cfg.MODEL_PROFILES.profile(profile_name), say=lambda s: None)
    c.switch = None
    return c


class FakeGemini:
    """(1.3.0) a stand-in for Google's Gemini: answers from a list, records what each request carried."""
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.timeout_s = 90.0
        self.extra_config = {}

    def __call__(self, model, system, prompt, temperature, max_tokens, json_mode):
        self.calls.append({"model": model, "temperature": temperature, "max_tokens": max_tokens,
                           "json_mode": json_mode, "extra": dict(self.extra_config), "prompt": prompt})
        r = self.replies.pop(0) if self.replies else {"fail": "QUOTA"}
        if "fail" in r:
            raise GC.GeminiError(r["fail"], "stand-in trouble")
        text = json.dumps(r["reply"]) if "reply" in r else r.get("text", "")
        return {"text": text, "finish_reason": r.get("finish", "STOP"), "blocked_reason": "",
                "prompt_tokens": 900, "output_tokens": 300}


def gemini_door(replies, log_name):
    fake = FakeGemini(replies)
    door = CT.GeminiCheckerDoor(cfg.MODEL_PROFILES.profile("cloud-2"), TMP / f"{log_name}.jsonl", transport=fake,
                                say=lambda s: None, sleep=lambda s: None)
    return door, fake


def section_8():
    print("8. (CR 60) a Gemini profile as the trial's checker (a stand-in for Google; nothing is sent)")
    tset = CT.load_set(write_set("tiny", SET))
    door, fake = gemini_door(PERFECT * 3, "gem_ok")
    res = CT.run_trial(tset, door, 3, say=lambda s: None)
    form = tiny_form()
    check("12 checks, every one with the answer form (narrowed to the part's numbers) and its repeat's seed (1, 2, 3)",
          len(fake.calls) == 12 and all(c["extra"].get("response_json_schema") == form for c in fake.calls)
          and [c["extra"].get("seed") for c in fake.calls] == [1] * 4 + [2] * 4 + [3] * 4,
          [c["extra"].get("seed") for c in fake.calls])
    check("temperature 0.1 and reply cap 4096 from the profile, JSON asked for, the checker's real prompt",
          all(c["temperature"] == 0.1 and c["max_tokens"] == 4096 and c["json_mode"] for c in fake.calls)
          and "Now check N1.1" in fake.calls[0]["prompt"], fake.calls[0] if fake.calls else None)
    check("the extra settings are cleared after each request (planning calls never carry them)",
          fake.extra_config == {})
    s = CT.score(res)
    check("judged exactly as a Pinky checker: every part right, bar met, nothing stopped, no digest",
          not res["stopped"] and s["bar_met"] is True and res["model_digest"] == "" and res["model"] == "cloud-model-2"
          and res["profile_settings"].get("max_tokens") == 4096, (res["stopped"], s["bar_met"]))
    check("the time, prompt and reply tokens of each check are kept",
          all(a["prompt_tokens"] == 900 and a["reply_tokens"] == 300 and a["seconds"] is not None
              for a in res["answers"]))
    lines = []
    CT.print_scorecard(res, say=lines.append)
    card = "\n".join(lines)
    check("the scorecard names Gemini's reply cap and no window",
          "largest reply 300 tokens of a 4096-token cap" in card and "window" not in card, card[-400:])

    door, fake = gemini_door([PERFECT[0], {"reply": PERFECT[1]["reply"], "finish": "MAX_TOKENS"},
                              {"text": ""}, PERFECT[3]], "gem_cut")
    res = CT.run_trial(tset, door, 1, say=lambda s: None)
    rows = {a["piece"]: a for a in res["answers"]}
    check("a reply cut off at max_tokens is a CUT-OFF; an empty reply is not usable; the trial goes on",
          not res["stopped"] and len(res["answers"]) == 4 and rows["G2"]["cut_off"] is True
          and rows["F1"]["outcome"] == "not usable" and not rows["F1"]["cut_off"]
          and rows["F2"]["outcome"] == "caught", [(a["piece"], a["outcome"], a["cut_off"]) for a in res["answers"]])

    door, fake = gemini_door([PERFECT[0]] + [{"fail": "QUOTA"}] * 4, "gem_quota")
    res = CT.run_trial(tset, door, 1, say=lambda s: None)
    check("quota trouble after Gemini's own retries STOPS the trial (like Pinky away); what was done is kept",
          res["stopped"].startswith("QUOTA") and len(res["answers"]) == 1 and len(fake.calls) == 5,
          (res["stopped"], len(fake.calls)))

    saved = cfg.PRACTICE_SCRIPT
    cfg.PRACTICE_SCRIPT = ""                                  # practice off: these must stop BEFORE any request
    try:
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "cloud-1"])
        check("a Gemini profile without temperature or reply cap: a plain [STOP] naming the --setting to add",
              rc == 1 and "[STOP]" in out and "--setting temperature=0.1 --setting max_tokens=8192" in out, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "cloud-1", "--setting", "top_k=64"])
        check("a Pinky-only setting on a Gemini profile is refused", rc == 1 and "[STOP] --setting" in out, out[-300:])
    finally:
        cfg.PRACTICE_SCRIPT = saved
    changed, ch = CT.apply_set(cfg.MODEL_PROFILES.profile("cloud-1"), ["temperature=0.1", "max_tokens=8192"])
    check("--setting temperature and max_tokens on a Gemini profile: named and used",
          changed.temperature == 0.1 and changed.max_tokens == 8192 and ch == {"temperature": 0.1, "max_tokens": 8192}
          and changed.name == "cloud-1+temperature=0.1,max_tokens=8192", changed.name)

    # the real connection, with a stand-in google-genai package
    import types as _t
    seen = []

    class _Models:
        def generate_content(self, model, contents, config):
            seen.append(dict(config))
            return _t.SimpleNamespace(text='{"ok": true}', candidates=[], prompt_feedback=None, usage_metadata=None)

    class _Client:
        def __init__(self, **kw):
            self.models = _Models()

    def fake_pkg(fields):
        genai = _t.ModuleType("google.genai")
        genai.Client = _Client
        gtypes = _t.ModuleType("google.genai.types")
        gtypes.GenerateContentConfig = _t.SimpleNamespace(model_fields={f: None for f in fields})
        genai.types = gtypes
        google = _t.ModuleType("google")
        google.genai = genai
        return {"google": google, "google.genai": genai, "google.genai.types": gtypes}

    keep = {k: sys.modules.get(k) for k in ("google", "google.genai", "google.genai.types")}
    try:
        sys.modules.update(fake_pkg(["response_json_schema", "response_schema"]))
        tr = GC.sdk_transport_factory("stand-in key")
        tr("m", "sys", "p", 0.2, 100, True)
        tr.extra_config = {"seed": 7, "response_json_schema": {"type": "object"}}
        tr("m", "sys", "p", 0.2, 100, True)
        check("the real Gemini connection: no extra settings by default; the trial's extra settings are merged in",
              "seed" not in seen[0] and "response_json_schema" not in seen[0]
              and seen[1].get("seed") == 7 and seen[1].get("response_json_schema") == {"type": "object"}
              and seen[1].get("response_mime_type") == "application/json", seen)
        check("the newer package: the form goes as response_json_schema", CT.form_field() == "response_json_schema")
        sys.modules.update(fake_pkg(["response_schema"]))
        check("an older package: the form goes as response_schema", CT.form_field() == "response_schema")
        sys.modules.update(fake_pkg([]))
        try:
            CT.form_field()
            check("a package that cannot take a form is refused", False)
        except CT.TrialError as e:
            check("a package that cannot take a form is refused with the upgrade command",
                  "pip install --upgrade google-genai" in str(e), str(e))
    finally:
        for k, mod in keep.items():
            if mod is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = mod


def section_9():
    print("9. (CR 61) the code rules come first (escaped quote marks)")
    esc = json.loads(json.dumps(SET))
    esc["pieces"].append({"id": "F3", "design": "tiny", "expect": "FAIL", "critical": False,
                          "fault": "double-escaped text", "keywords": ["escape", "quote"],
                          "node": node("N1.1", "TinyLogic", ['NextLine(0) returns \\"Hello world\\"'])})
    tset = CT.load_set(write_set("tiny_esc", esc))
    check("the code rule finds the escaped quotes in F3 and nothing in the good parts",
          len(CT.code_rules(esc["pieces"][-1])) == 1 and not any(CT.code_rules(p) for p in esc["pieces"][:-1]))
    door, fake = gemini_door(PERFECT, "esc_on")
    lines = []
    res = CT.run_trial(tset, door, 1, say=lines.append)
    rows = {a["piece"]: a for a in res["answers"]}
    check("F3: caught by the code rule, the reason named, the checker NOT asked (4 calls for 5 parts)",
          rows["F3"]["outcome"] == "caught" and rows["F3"]["code_rule"] is True and rows["F3"]["reason_hit"]
          and len(fake.calls) == 4 and not any("Hello world" in c["prompt"] and "\\" in c["prompt"]
                                                 for c in fake.calls) and res["code_rules"] is True,
          (rows.get("F3"), len(fake.calls)))
    check("the other parts are judged by the checker as before",
          [rows[k]["outcome"] for k in ("G1", "G2", "F1", "F2")] == ["correct", "correct", "caught", "caught"])
    card = []
    CT.print_scorecard(res, say=card.append)
    check("the scorecard counts the code rule's answers",
          any("1 of 5 answers came from the CODE RULES" in ln for ln in card), card)
    door, fake = gemini_door(PERFECT + [{"reply": v(True, a=esc["pieces"][-1]["node"]["acceptance"][0])}], "esc_off")
    res = CT.run_trial(tset, door, 1, say=lambda s: None, use_code_rules=False)
    rows = {a["piece"]: a for a in res["answers"]}
    check("--no-code-rules: F3 goes to the checker (5 calls); its PASS is a miss, as before CR 61",
          len(fake.calls) == 5 and rows["F3"]["outcome"] == "missed" and not rows["F3"]["code_rule"]
          and res["code_rules"] is False, (len(fake.calls), rows.get("F3")))
    real = REAL_DATA / "checker_tests" / "b3_known_faults.json"
    if real.exists():
        b3 = json.loads(real.read_text(encoding="utf-8"))
        hit = [p["id"] for p in b3["pieces"] if CT.code_rules(p)]
        check("your B3 set: the code rule catches F3 and only F3", hit == ["F3"], hit)
    else:
        print("  [OK ] skipped: your B3 set is not on this computer")


def mv(answer, cite="", why=""):
    """(1.7.0) a stand-in micro-check answer."""
    return {"answer": answer, "cite": cite, "why": why}


def section_10():
    print("10. (CR 79) the checker in small steps (tree/values.py, checker_trial --micro)")
    vals = MV.values_of('LinesDueAt(999) is 1, Z at 6.25 s, one every 250 ms, shows "Hello world"')
    check("the values of a line: a number inside a method call skipped, seconds and ms as ms, a quoted text",
          sorted(vals) == sorted([("text", "Hello world", '"Hello world"'), ("time", 6250.0, "6.25 s"),
                                  ("time", 250.0, "250 ms"), ("number", 1.0, "1")]), vals)
    tset = CT.load_set(write_set("tiny", SET))
    by = {p["id"]: p for p in tset["pieces"]}

    def qs(pid):
        p = by[pid]
        return MV.questions(CT.full_node(p["node"]), CT.numbers_for(tset, p), CT.siblings(tset, p))
    nums_g2 = CT.numbers_for(tset, by["G2"])
    check("a value that is in the rules is not flagged: 3 s (G2) and 3 (G1)",
          MV.value_flags(nums_g2) == [] and MV.value_flags(CT.numbers_for(tset, by["G1"])) == [])
    f2 = MV.value_flags(CT.numbers_for(tset, by["F2"]))
    check("a value NOT in the rules becomes a question (F2: 2 s), never a verdict on its own",
          [(f["line"], f["value"]) for f in f2] == [("A1", "2 s")]
          and [q["qid"] for q in qs("F2")] == ["V1", "K1", "D1"], (f2, [q["qid"] for q in qs("F2")]))
    check("the rules are picked by shared words or times (G2 'closes ... 3 s' picks R0.1; G1 shares none)",
          MV.RULES.ids(MV.pick_rules(CT.full_node(by["G2"]["node"]), nums_g2)) == ["R0.1"]
          and MV.pick_rules(CT.full_node(by["G1"]["node"]), CT.numbers_for(tset, by["G1"])) == [])
    q_f1 = qs("F1")
    check("with no rule picked, a value question still shows every rule (F1: V1 cites R0.1)",
          [q["qid"] for q in q_f1] == ["V1", "D1"] and q_f1[0]["cite_ids"] == ["R0.1"]
          and TINY_RULE in q_f1[0]["prompt"], [(q["qid"], q["cite_ids"]) for q in q_f1])
    form = q_f1[0]["form"]
    check("each question has its own little form: the answer word, a cited number from those shown, a reason "
          "(a value question's reason is longer: it holds the working out, values.py 1.6.0)",
          form["properties"]["answer"]["enum"] == ["yes", "no"] and form["properties"]["cite"]["enum"] == ["R0.1", ""]
          and form["properties"]["why"]["maxLength"] == MV.WHY_MAX_WORKING and form["additionalProperties"] is False)
    check("(1.7.1) REASON FIRST: the form's fields come in the order why, answer, cite (as sent to Ollama too)",
          list(form["properties"]) == ["why", "answer", "cite"] and form["required"] == ["why", "answer", "cite"]
          and list(json.loads(json.dumps(form))["properties"]) == ["why", "answer", "cite"]
          and "FIRST one short line of reasoning" in MV.MICRO_SYSTEM)
    k_prompt = qs("G2")[0]["prompt"]
    check("(1.7.1) the keep question: break = a line CONTRADICTS the rule or the part's own job needs it uncovered; "
          "extra details are not a break; another part's job is 'not mine'",
          "CONTRADICTS the rule" in k_prompt and "NO line of the part covers it" in k_prompt
          and "are NOT a break" in k_prompt and "not mine: the rule is another part's job" in k_prompt, k_prompt)
    pair_node = {"id": "N1.9", "name": "Clock", "purpose": "time", "contract": {"provides": ["Clock.IsDone(long)"],
                 "needs": []}, "constraints": ["IsDone becomes true at 10000 ms"],
                 "acceptance": ["IsDone(9000) is false; IsDone(9500) is true", "Clock has no window"]}
    pairs = MV.agree_pairs(pair_node, stations.numbered(pair_node, CT.top_node("DD/tiny.md", DESIGN), DESIGN))
    check("lines naming the same method are paired (A1 and C1 both name IsDone); others are not",
          [(a["id"], b["id"], n) for a, b, n in pairs] == [("A1", "C1", "IsDone")], pairs)
    q_k = qs("G2")[0]
    read = MV.read_answer
    check("the verdict's reading: 'keep' citing a line is fine; 'break' fails; 'keep' without a line is NOT usable",
          read(q_k, mv("keep", "A1"))["usable"] and not read(q_k, mv("keep", "A1"))["failed"]
          and read(q_k, mv("break", "A1"))["failed"] and not read(q_k, mv("keep", ""))["usable"])
    check("'yes' must cite a rule shown (the user's rule); a number not shown is outside the form; 'no' fails",
          not read(q_f1[0], mv("yes", ""))["usable"] and "outside the form" in read(q_f1[0], mv("yes", "R9.9"))["problem"]
          and read(q_f1[0], mv("yes", "R0.1"))["usable"] and read(q_f1[0], mv("no"))["failed"])
    d1 = [q for q in qs("G2") if q["qid"] == "D1"]
    d1_f1 = [q for q in qs("F1") if q["qid"] == "D1"][0]
    check("(1.8.0) the WIDE added question D1: every rule FIRST (the same opening for every part), the whole part last",
          len(d1) == 1 and d1[0]["prompt"].startswith("EVERY RULE OF THE PROGRAM (numbered):\n")
          and TINY_RULE in d1[0]["prompt"] and d1[0]["prompt"].index("THE PART N1.2") > d1[0]["prompt"].index(TINY_RULE)
          and d1[0]["prompt"].split("THE OTHER PARTS")[0] == d1_f1["prompt"].split("THE OTHER PARTS")[0],
          d1[0]["prompt"][:300] if d1 else "no D1")
    check("(1.8.0) D1: 'yes' FAILS the part and must cite one of the part's lines; 'no' passes",
          read(d1[0], mv("yes", "A1"))["failed"] and not read(d1[0], mv("yes", ""))["usable"]
          and read(d1[0], mv("no"))["usable"] and not read(d1[0], mv("no"))["failed"])
    check("(1.8.0/1.9.0) the keep question shows what the part USES; quote marks only mark a text (system text)",
          "It uses from other parts:" in q_k["prompt"] and "kept: cite the line" in q_k["prompt"]
          and "they are not part of the text" in MV.MICRO_SYSTEM)
    check("(1.9.0) D1: a count or time worked out from the rules is not an addition",
          "can be worked out from the rules" in d1[0]["prompt"])
    jq = MV.job_question(CT.full_node(by["G2"]["node"]), q_k["rule"], CT.siblings(tset, by["G2"]), "K1")
    check("(1.9.0) WHOSE JOB? lists every part (this one and its siblings, in id order); the answer is a part's id; "
          "it never fails a part by itself",
          jq["qid"] == "J1" and jq["words"] == ["N1.1", "N1.2"] and jq["fail_on"] is None
          and "- N1.1 TinyLogic" in jq["prompt"] and "- N1.2 TinyWindow" in jq["prompt"] and TINY_RULE in jq["prompt"]
          and not read(jq, mv("N1.1"))["failed"], jq["prompt"])
    script("job_other", [{"model": B, "match": "rule R0.1", "reply": mv("break", "", "the part leaves it out")},
                         {"model": B, "match": "THE PARTS OF THE PROGRAM", "reply": mv("N1.1", "", "TinyLogic does it")},
                         {"model": B, "match": "EVERY RULE", "reply": mv("no")}])
    res = CT.run_trial(tset, new_client(), 1, only=["G2"], say=lambda s: None, use_micro=True)
    row = res["answers"][0]
    asked = {a["qid"]: a for a in row["answer"]["asked"]}
    check("(1.9.0) a 'left out' break on ANOTHER part's job is overruled: G2 correct, 3 calls (K1, J1, D1)",
          row["outcome"] == "correct" and row["calls"] == 3 and list(asked) == ["K1", "J1", "D1"]
          and asked["K1"]["read"].get("overruled") and not asked["K1"]["read"]["failed"],
          (row["outcome"], row["calls"], list(asked), row["note"]))
    script("job_own", [{"model": B, "match": "rule R0.1", "reply": mv("break", "", "the part leaves it out")},
                       {"model": B, "match": "THE PARTS OF THE PROGRAM", "reply": mv("N1.2", "", "this part does it")},
                       {"model": B, "match": "EVERY RULE", "reply": mv("no")}])
    res = CT.run_trial(tset, new_client(), 1, only=["G2"], say=lambda s: None, use_micro=True)
    row = res["answers"][0]
    check("(1.9.0) a 'left out' break on the part's OWN job stands: G2 fails on K1",
          row["outcome"] == "false alarm" and row["failed_numbers"] == ["K1"], (row["outcome"], row["note"]))
    check("no question at all: PASS with the note 'no question was asked'",
          MV.verdict([]) == {"usable": True, "verdict": "PASS", "failed": [], "why": "no question was asked"})

    # a practice trial with --micro: G1 0 calls, G2 K1, F1 V1, F2 V1 + K1 = 4 calls
    script("micro", [{"model": B, "match": "EVERY RULE", "reply": mv("no", "", "nothing added")},
                     {"model": B, "match": "rule R0.1", "reply": mv("keep", "A1", "it closes after 3 s")},
                     {"model": B, "match": "EVERY RULE", "reply": mv("no", "", "nothing added")},
                     {"model": B, "match": "line A1", "reply": mv("no", "R0.1", "the rule wants 3 lines")},
                     {"model": B, "match": "EVERY RULE", "reply": mv("no", "", "nothing added")},
                     {"model": B, "match": "value 2 s", "reply": mv("no", "", "the rule says 3 s")},
                     {"model": B, "match": "rule R0.1", "reply": mv("break", "A1", "closes too early")},
                     {"model": B, "match": "THE PARTS OF THE PROGRAM", "reply": mv("N1.2", "", "this part closes")},
                     {"model": B, "match": "EVERY RULE", "reply": mv("no", "", "nothing added")}])
    SENT.clear()
    res = CT.run_trial(tset, new_client(), 1, say=lambda s: None, use_micro=True)
    rows = {a["piece"]: a for a in res["answers"]}
    check("--micro: G1 correct (D1), G2 correct (K1 D1), F1 caught (V1), F2 caught (V1, K1 and its whose-job J1); "
          "9 calls in all",
          [(k, rows[k]["outcome"], rows[k]["calls"]) for k in ("G1", "G2", "F1", "F2")]
          == [("G1", "correct", 1), ("G2", "correct", 2), ("F1", "caught", 2), ("F2", "caught", 4)]
          and rows["F2"]["failed_numbers"] == ["V1", "K1"] and len(SENT) == 9 and res["mode"] == "micro"
          # (1.12.0, values.py 1.6.0) the whose-job question follows EVERY break, also one that cites a line
          and [a["qid"] for a in rows["F2"]["answer"]["asked"] if a["kind"] == "job"] == ["J1"],
          [(k, rows[k]["outcome"], rows[k]["calls"], rows[k]["note"]) for k in rows])
    check("what is sent: the micro system text, the question's own form as structured output, the seed",
          all(b["messages"][0]["content"] == MV.MICRO_SYSTEM and list(b["format"]["properties"]) == ["why", "answer", "cite"]
              and b["format"]["properties"]["answer"]["enum"]
              and b["options"]["seed"] == 1 for b in SENT) and "THE PART'S LINE A1" in SENT[3]["messages"][1]["content"],
          SENT[:1])
    check("the reason guess reads the failed questions (F1: '3 lines'; F2: '3 s')",
          rows["F1"]["reason_hit"] and rows["F2"]["reason_hit"])
    card = []
    CT.print_scorecard(res, say=card.append)
    check("the scorecard names the micro-checks and the calls per part",
          any("MICRO-CHECKS (tree/values.py): 9 model calls, 2.2 per part" in ln for ln in card)
          and any("per part (all its calls)" in ln for ln in card), card)
    check("the result is saved with '_micro' in its file name", "_micro_" in CT.save(res).name)
    script("micro_bad", [{"model": B, "reply": mv("keep", "", "no line")}, {"model": B, "reply": mv("no")},
                         {"model": B, "reply": mv("maybe", "R0.1")}, {"model": B, "reply": mv("no")},
                         {"model": B, "reply_text": "not json"}])
    res = CT.run_trial(tset, new_client(), 1, only=["G2", "F1", "F2"], say=lambda s: None, use_micro=True)
    rows = {a["piece"]: a for a in res["answers"]}
    check("not usable: 'keep' citing no line (G2), an answer word outside the form (F1), a reply that is not JSON (F2)",
          [rows[k]["outcome"] for k in ("G2", "F1", "F2")] == ["not usable"] * 3
          and "must cite" in rows["G2"]["note"] and "outside the form" in rows["F1"]["note"]
          and "BAD_JSON" in rows["F2"]["note"], [(k, rows[k]["note"]) for k in rows])
    script("micro_cut", [{"model": B, "fail": "TRUNCATED"}])
    res = CT.run_trial(tset, new_client(), 1, only=["F1"], say=lambda s: None, use_micro=True)
    check("a cut-off question makes the part's answer a cut-off (the bar's rule)",
          res["answers"][0]["cut_off"] and res["answers"][0]["outcome"] == "not usable", res["answers"])
    script("micro_main", [{"model": B, "reply": mv("no")}, {"model": B, "reply": mv("keep", "A1")},
                          {"model": B, "reply": mv("no")}, {"model": B, "reply": mv("no", "R0.1", "3 lines")},
                          {"model": B, "reply": mv("no")}, {"model": B, "reply": mv("no", "", "3 s")},
                          {"model": B, "reply": mv("break", "A1")}, {"model": B, "reply": mv("N1.2", "", "this part does it")},
                          {"model": B, "reply": mv("no")}])
    rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--micro", "--repeats", "1"])
    check("the command line: --micro runs, says so, and ends normally",
          rc == 0 and "MICRO-CHECKS (tree/values.py" in out and "MICRO-CHECKS (tree/values.py): 9 model calls" in out,
          out[-500:])
    script("one_call", PERFECT)
    res = CT.run_trial(tset, new_client("check-c"), 1, say=lambda s: None)
    check("without --micro the trial is the one big check, as before (mode 'one call', no call counts)",
          res["mode"] == "one call" and all(a["calls"] is None for a in res["answers"])
          and [a["outcome"] for a in res["answers"]] == ["correct", "correct", "caught", "caught"])
    real = REAL_DATA / "checker_tests" / "b3_known_faults.json"
    if real.is_file() and (TMP / "DD" / "alphabet_adder.md").is_file():
        b3 = CT.load_set(real)
        info = {}
        for p in b3["pieces"]:
            n = CT.numbers_for(b3, p)
            info[p["id"]] = (MV.value_flags(n), MV.RULES.ids(MV.pick_rules(CT.full_node(p["node"]), n)),
                             MV.questions(CT.full_node(p["node"]), n, CT.siblings(b3, p)))
        check("your B3 set: F6's 12500 and F1's 11 are value questions (the values nowhere in the rules)",
              ("A4", "12500") in [(f["line"], f["value"]) for f in info["F6"][0]]
              and ("A4", "11") in [(f["line"], f["value"]) for f in info["F1"][0]])
        check("your B3 set: F2's A4 and C3 (both IsFinished) are an agree question",
              any(q["kind"] == "agree" and q["about"] == "A4 and C3 (IsFinished)" for q in info["F2"][2]))
        check("your B3 set: F4 is asked about R4.2 (1 to 100); F6 about R3.4 (the backward line); F2 about R3.5",
              "R4.2" in info["F4"][1] and "R3.4" in info["F6"][1] and "R3.5" in info["F2"][1])
        check("your B3 set: G3-G6 have no value outside the rules; 97 questions for the 12 parts (one D1 each)",
              all(not info[k][0] for k in ("G3", "G4", "G5", "G6"))
              and sum(len(v[2]) for v in info.values()) == 97
              and all(sum(q["kind"] == "added" for q in v[2]) == 1 for v in info.values()),
              {k: len(v[2]) for k, v in info.items()})
        f5_d1 = [q for q in info["F5"][2] if q["kind"] == "added"][0]
        check("your B3 set: F5's added question shows every alphabet_adder rule and F5's file-saving line",
              "save" in f5_d1["prompt"].lower() and all(r["id"] in f5_d1["prompt"]
              for r in CT.numbers_for(b3, [p for p in b3["pieces"] if p["id"] == "F5"][0])["parent_rules"]))
    else:
        print("  [OK ] skipped: your B3 set is not on this computer")


M = "maker-a:7b"                                     # (1.10.0) the maker's model in TEST_LIST (local_planner role)


def mk(answer, cite, why="", new_text="", rule_words=""):
    """(1.10.0) a stand-in maker answer; (1.12.0, values.py 1.6.0) with rule_words, the rule's words a fix quotes."""
    return {"why": why, "rule_words": rule_words, "answer": answer, "cite": cite, "new_text": new_text}


RW_TIME = "closes after 3 s"            # (1.12.0) words of TINY_RULE that a fix about the time quotes
RW_LINES = "Hello world 3 times"        # (1.12.0) words of TINY_RULE that a fix about the line count quotes


def section_11():
    print("11. (CR 83) the back-and-forth (checker_trial --dispute)")
    tset = CT.load_set(write_set("tiny", SET))
    g2 = [p for p in tset["pieces"] if p["id"] == "G2"][0]
    node, nums = CT.full_node(g2["node"]), CT.numbers_for(tset, g2)
    k1 = [q for q in MV.questions(node, nums, CT.siblings(tset, g2)) if q["qid"] == "K1"][0]
    mq = MV.dispute_question(node, nums, k1, {"word": "break", "cite": "A1", "why": "no 3 s"}, 1)
    check("the maker's question: the part, the checker's question, its answer and reason; answer fix or dispute, "
          "citing one of the part's lines (reason first)",
          "THE CHECKER ANSWERED: break, citing A1 (closes after 3 s)" in mq["prompt"] and "ITS REASON: no 3 s" in mq["prompt"]
          and list(mq["form"]["properties"]) == ["why", "rule_words", "answer", "cite", "new_text"]
          and mq["form"]["properties"]["answer"]["enum"] == ["fix", "dispute"]
          and mq["form"]["properties"]["cite"]["enum"] == ["A1", "C1"], mq["prompt"][-400:])
    rm = MV.read_maker
    check("the maker's answer read by code: a fix needs a NEW text (not empty, not the same); a dispute is fine",
          rm(mq, mk("dispute", "A1", "it says 3 s"), nums)["usable"]
          and not rm(mq, mk("fix", "A1", "x", ""), nums)["usable"]
          and "same text" in rm(mq, mk("fix", "A1", "x", "closes after 3 s"), nums)["problem"]
          and rm(mq, mk("fix", "A1", "x", "closes after 4 s", RW_TIME), nums)["usable"]
          and not rm(mq, mk("fix", "A9", "x", "y", RW_TIME), nums)["usable"])
    # (1.12.0, values.py 1.6.0 = CR 86 A) a fix must QUOTE words of a rule, checked by code
    check("(values.py 1.6.0) a fix must quote words of a rule: none, too few, or words found in no rule are refused",
          "quotes no words of a rule" in rm(mq, mk("fix", "A1", "x", "closes after 4 s"), nums)["problem"]
          and "quotes no words of a rule" in rm(mq, mk("fix", "A1", "x", "closes after 4 s", "3 s"), nums)["problem"]
          and "quotes no words of a rule" in rm(mq, mk("fix", "A1", "x", "closes after 4 s", "closes after 9 s"),
                                                 nums)["problem"]
          and rm(mq, mk("fix", "A1", "x", "closes after 4 s", '"Closes  after 3 s."'), nums)["usable"])
    added = dict(mq, for_kind="added")
    check("(values.py 1.6.0) a fix for the 'added' question takes something OUT and needs no rule words",
          rm(added, mk("fix", "A1", "x", "closes after 4 s"), nums)["usable"])
    fixed = MV.apply_fix(node, "A1", "closes after 4 s")
    check("a fix is applied by code to a copy of the part (A1 = acceptance 1); the original is unchanged",
          fixed["acceptance"] == ["closes after 4 s"] and node["acceptance"] == ["closes after 3 s"])
    rq = MV.recheck_question(k1, {"word": "break", "cite": "A1", "why": "no 3 s"},
                             {"why": "A1 says 3 s", "cite": "A1"}, nums, 1)
    check("the checker's recheck: the same question and form, plus its earlier answer and the maker's dispute",
          rq["prompt"].startswith(k1["prompt"]) and "THE MAKER DISPUTES IT: A1 says 3 s" in rq["prompt"]
          and "Do not give way only because" in rq["prompt"] and rq["form"] == k1["form"] and rq["qid"] == "R1.K1")
    # a whole run: G1 clean; G2 a false alarm cleared by a dispute; F1 TALKED AWAY; F2 fixed
    script("dispute", [
        {"model": B, "match": "EVERY RULE", "reply": mv("no")},                                     # G1 D1
        {"model": B, "match": "rule R0.1", "reply": mv("break", "A1", "no 3 s")},                   # G2 K1
        {"model": B, "match": "THE PARTS OF THE PROGRAM", "reply": mv("N1.2", "", "this part does it")},  # G2 J1
        {"model": B, "match": "EVERY RULE", "reply": mv("no")},                                     # G2 D1
        {"model": B, "match": "line A1", "reply": mv("no", "R0.1", "3 lines are wanted")},          # F1 V1
        {"model": B, "match": "EVERY RULE", "reply": mv("no")},                                     # F1 D1
        {"model": B, "match": "value 2 s", "reply": mv("no", "", "3 s is wanted")},                 # F2 V1
        {"model": B, "match": "rule R0.1", "reply": mv("break", "A1", "closes at 2 s")},            # F2 K1
        {"model": B, "match": "THE PARTS OF THE PROGRAM", "reply": mv("N1.2", "", "this part does it")},  # F2 J1
        {"model": B, "match": "EVERY RULE", "reply": mv("no")},                                     # F2 D1
        {"model": M, "match": "THE CHECKER ANSWERED", "reply": mk("dispute", "A1", "A1 says 3 s")},  # G2 K1
        {"model": M, "match": "THE CHECKER ANSWERED", "reply": mk("dispute", "A1", "2 lines is fine")},  # F1 V1
        {"model": M, "match": "THE CHECKER ANSWERED", "reply": mk("fix", "A1", "3 s", "closes after 3 s", RW_TIME)},  # F2 V1
        {"model": M, "match": "THE CHECKER ANSWERED", "reply": mk("fix", "A1", "3 s", "closes after 3 s", RW_TIME)},  # F2 K1
        {"model": B, "match": "THE MAKER DISPUTES IT", "reply": mv("keep", "A1", "the maker is right")},  # G2
        {"model": B, "match": "THE MAKER DISPUTES IT", "reply": mv("yes", "R0.1", "fine then")},          # F1 gives way
        {"model": B, "match": "rule R0.1", "reply": mv("keep", "A1", "3 s")},                         # F2 fixed K1
        {"model": B, "match": "EVERY RULE", "reply": mv("no")}])                                      # F2 fixed D1
    switched = []
    SENT.clear()
    res = CT.run_trial(tset, new_client(), 1, say=lambda s: None, use_micro=True, maker=new_client("make-a"),
                       checker_switch=lambda: switched.append("checker"), maker_switch=lambda: switched.append("maker"))
    rows = {a["piece"]: a for a in res["answers"]}
    check("first pass kept: G1 correct, G2 false alarm, F1 caught, F2 caught",
          [rows[k]["first_outcome"] for k in ("G1", "G2", "F1", "F2")] == ["correct", "false alarm", "caught", "caught"])
    check("AFTER the rounds: G2 cleared by the maker's dispute (correct), F1 TALKED AWAY (missed), F2 fixed (caught)",
          [rows[k]["outcome"] for k in ("G1", "G2", "F1", "F2")] == ["correct", "correct", "missed", "caught"]
          and rows["G2"]["disputes_won"] == 1 and rows["F1"]["talked_away"] and rows["F2"]["fixed"]
          and "TALKED AWAY" in rows["F1"]["note"], [(k, rows[k]["outcome"], rows[k]["note"]) for k in rows])
    check("one batch each way: 1 round, 2 switches (maker, then checker); 18 calls (10 first pass with the two "
          "whose-job questions, 4 maker, 4 checker)",
          res["dispute"]["rounds_used"] == 1 and res["dispute"]["switches"] == 2 and switched == ["maker", "checker"]
          and len(SENT) == 18 and [b["model"] for b in SENT[10:14]] == [M] * 4,
          (res["dispute"], switched, len(SENT)))
    check("the maker's calls carry the maker's system text and form; the fixed F2 was checked again whole",
          all(b["messages"][0]["content"] == MV.MAKER_SYSTEM for b in SENT[10:14])
          and rows["F2"]["rounds"][0]["recheck"] == "the whole part again, after the fix"
          and rows["F2"]["answer"]["verdict"] == "PASS", rows["F2"]["rounds"])
    card = []
    CT.print_scorecard(res, say=card.append)
    text = "\n".join(card)
    check("the scorecard: the back-and-forth line, the first pass beside it, disputes won, fixes, talked away",
          "BACK-AND-FORTH with the maker make-a (maker-a:7b): 3 answer(s) went to the maker; rounds used 1 of 3" in text
          and "first pass: caught 2, missed 0, correct 1, false alarms 1" in text
          and "disputes won by the maker 2; parts FIXED by the maker 1 (good parts fixed: 0); faults TALKED AWAY 1" in text,
          text.strip().replace("\n", " | "))
    check("the result is saved with '_dispute' in its file name", "_dispute_" in CT.save(res).name)
    # no agreement in 3 rounds; a good part the maker fixes
    script("stubborn", [{"model": B, "reply": mv("break", "A1", "no 3 s")}, {"model": B, "reply": mv("N1.2", "", "this part does it")}, {"model": B, "reply": mv("no")}]
           + [x for _ in range(3) for x in ({"model": M, "reply": mk("dispute", "A1", "A1 says 3 s")},
                                            {"model": B, "reply": mv("break", "A1", "still no")})])
    switched.clear()
    res = CT.run_trial(tset, new_client(), 1, only=["G2"], say=lambda s: None, use_micro=True,
                       maker=new_client("make-a"), checker_switch=lambda: switched.append("c"),
                       maker_switch=lambda: switched.append("m"))
    row = res["answers"][0]
    check("no agreement: 3 rounds, 6 switches, then it stays a FAIL (false alarm for a good part; the user decides)",
          res["dispute"]["rounds_used"] == 3 and len(switched) == 6 and row["outcome"] == "false alarm"
          and len(row["rounds"]) == 3 and row["verdict"] == "FAIL", (res["dispute"], row["note"]))
    script("good_fixed", [{"model": B, "reply": mv("break", "A1", "no 3 s")}, {"model": B, "reply": mv("N1.2", "", "this part does it")}, {"model": B, "reply": mv("no")},
                          {"model": M, "reply": mk("fix", "A1", "ok", "closes after exactly 3 s", RW_TIME)},
                          {"model": B, "reply": mv("keep", "A1")}, {"model": B, "reply": mv("no")}])
    res = CT.run_trial(tset, new_client(), 1, only=["G2"], say=lambda s: None, use_micro=True,
                       maker=new_client("make-a"))
    row = res["answers"][0]
    check("a GOOD part the maker fixed counts as a false alarm (it cost a round and changed a right part)",
          row["fixed"] and row["verdict"] == "PASS" and row["outcome"] == "false alarm", row["note"])
    script("maker_bad", [{"model": B, "reply": mv("break", "A1", "no 3 s")}, {"model": B, "reply": mv("N1.2", "", "this part does it")}, {"model": B, "reply": mv("no")}]
           + [x for _ in range(3) for x in ({"model": M, "reply_text": "not json"},)])
    res = CT.run_trial(tset, new_client(), 1, only=["G2"], say=lambda s: None, use_micro=True,
                       maker=new_client("make-a"))
    row = res["answers"][0]
    check("a maker reply outside its form: no dispute is made, the FAIL stays (and the trial goes on)",
          row["outcome"] == "false alarm" and not row["rounds"][0]["maker"][0]["usable"] and not res["stopped"],
          (row["rounds"], res["stopped"]))
    rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--maker", "make-a"])
    check("--maker without --dispute: a plain [STOP], nothing sent", rc == 1 and "[STOP] --maker is only used with --dispute" in out)
    script("dispute_main", [{"model": B, "reply": mv("no")}, {"model": B, "reply": mv("keep", "A1")},
                            {"model": B, "reply": mv("no")}, {"model": B, "reply": mv("no", "R0.1", "3 lines")},
                            {"model": B, "reply": mv("no")}, {"model": B, "reply": mv("no", "", "3 s")},
                            {"model": B, "reply": mv("break", "A1")}, {"model": B, "reply": mv("N1.2", "", "this part does it")},
                            {"model": B, "reply": mv("no")},
                            {"model": M, "reply": mk("fix", "A1", "3 lines", "3 lines in all", RW_LINES)},
                            {"model": M, "reply": mk("fix", "A1", "3 s", "closes after 3 s", RW_TIME)},
                            {"model": M, "reply": mk("fix", "A1", "3 s", "closes after 3 s", RW_TIME)},
                            {"model": B, "reply": mv("no")},
                            {"model": B, "reply": mv("keep", "A1")}, {"model": B, "reply": mv("no")}])
    rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--dispute", "--repeats", "1"])
    check("the command line: --dispute runs the micro-checks and the rounds, says so, ends normally, '_dispute' file",
          rc == 0 and "BACK-AND-FORTH (--dispute): maker make-a" in out and "BACK-AND-FORTH round 1 of 3" in out
          and "MICRO-CHECKS (tree/values.py" in out and "_dispute_" in out, out[-900:])
    # (1.11.0, CR 85) the maker's fix with its line id repeated in front; --maker-setting and presence_penalty
    check("(CR 85) a fix that repeats the line's id in front of the SAME text is refused as the same text",
          "same text" in rm(mq, mk("fix", "A1", "x", "A1  closes after 3 s"), nums)["problem"]
          and "same text" in rm(mq, mk("fix", "A1", "x", "A1: A1  closes  after 3 s"), nums)["problem"])
    real_fix = rm(mq, mk("fix", "A1", "x", "A1 - closes after 3 s and shows 3 lines", RW_TIME), nums)
    check("(CR 85) a real fix keeps working, with the repeated id taken off its new text",
          real_fix["usable"] and real_fix["new_text"] == "closes after 3 s and shows 3 lines", real_fix)
    script("dispute_main", [{"model": B, "reply": mv("no")}, {"model": B, "reply": mv("keep", "A1")},
                            {"model": B, "reply": mv("no")}, {"model": B, "reply": mv("no", "R0.1", "3 lines")},
                            {"model": B, "reply": mv("no")}, {"model": B, "reply": mv("no", "", "3 s")},
                            {"model": B, "reply": mv("break", "A1")}, {"model": B, "reply": mv("N1.2", "", "this part does it")},
                            {"model": B, "reply": mv("no")},
                            {"model": M, "reply": mk("fix", "A1", "3 lines", "3 lines in all", RW_LINES)},
                            {"model": M, "reply": mk("fix", "A1", "3 s", "closes after 3 s", RW_TIME)},
                            {"model": M, "reply": mk("fix", "A1", "3 s", "closes after 3 s", RW_TIME)},
                            {"model": B, "reply": mv("no")},
                            {"model": B, "reply": mv("keep", "A1")}, {"model": B, "reply": mv("no")}])
    SENT.clear()
    rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--dispute", "--repeats", "1",
                              "--setting", "presence_penalty=0.5", "--maker-setting", "temperature=0.7",
                              "--maker-setting", "presence_penalty=1.5"])
    to_maker = [b["options"] for b in SENT if b["model"] == M]
    to_checker = [b["options"] for b in SENT if b["model"] == B]
    saved = sorted((TMP / "checker_tests" / "results").glob("tiny_*presence_penalty_0.5_dispute_*.json"))
    rec = json.loads(saved[-1].read_text(encoding="utf-8")) if saved else {}
    check("(CR 85) --maker-setting reaches the MAKER's requests only; --setting presence_penalty the checker's only",
          rc == 0 and to_maker and to_checker
          and all(o.get("presence_penalty") == 1.5 and o.get("temperature") == 0.7 for o in to_maker)
          and all(o.get("presence_penalty") == 0.5 and o.get("temperature") != 0.7 for o in to_checker),
          (rc, to_maker[:1], to_checker[:1], out[-600:]))
    check("(CR 85) both are shown and recorded; the maker's name carries its changes",
          "Maker settings changed for THIS TRIAL only" in out
          and "maker make-a+temperature=0.7,presence_penalty=1.5" in out
          and rec.get("settings_set") == {"presence_penalty": 0.5}
          and rec.get("profile_settings", {}).get("presence_penalty") == 0.5
          and rec.get("dispute", {}).get("maker_settings_set") == {"temperature": 0.7, "presence_penalty": 1.5}
          and rec.get("dispute", {}).get("maker_settings", {}).get("presence_penalty") == 1.5,
          (rec.get("settings_set"), rec.get("dispute", {}).get("maker_settings_set"), out[-600:]))
    listed = (TMP / "test_profiles.json").read_bytes()
    for bad, word in ((["--maker-setting", "temperature=0.7"], "--maker-setting is only used with --dispute"),
                      (["--dispute", "--maker-setting", "presence_penalty=3"], "from 0 to 2"),
                      (["--setting", "presence_penalty=-1"], "from 0 to 2"),
                      (["--dispute", "--maker-setting", "colour=red"], "KEY one of")):
        SENT.clear()
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny"] + bad)
        check(f"(CR 85) refused before anything is sent: {' '.join(bad)}",
              rc == 1 and "[STOP]" in out and word in out and not SENT, out[-300:])
    check("(CR 85) the profile list is untouched", (TMP / "test_profiles.json").read_bytes() == listed)


def main() -> int:
    print(f"check_checker_trial 1.7.0   checker_trial {CT.TRIAL_VERSION}   conductor_config {cfg.CONFIG_VERSION}\n"
          f"Temporary workspace: {TMP}\n")
    saved = cfg.PRACTICE_SCRIPT
    cfg.PRACTICE_SCRIPT = "check_checker_trial"            # practice mode ON for every client made in this check
    try:
        (TMP / "DD").mkdir(parents=True, exist_ok=True)
        (TMP / "DD" / "tiny.md").write_text(DESIGN, encoding="utf-8")

        print("1. The test set is checked before anything is sent")
        good = CT.load_set(write_set("tiny", SET))
        check("a good set loads: 4 parts, its design document read", len(good["pieces"]) == 4
              and good["designs"]["tiny"][1] == DESIGN)
        broken = json.loads(json.dumps(SET))
        broken["pieces"][2]["fault"] = ""
        broken["pieces"][1]["id"] = "G1"
        broken["pieces"][3]["design"] = "nowhere"
        del broken["pieces"][0]["node"]["acceptance"]
        broken["bar"]["false_alarms_max"] = "one"
        broken["pieces"][1]["critical"] = True
        try:
            CT.load_set(write_set("broken", broken))
            check("a broken set is refused", False, "no TrialError")
        except CT.TrialError as e:
            text = str(e)
            check("a broken set is refused, naming every problem",
                  all(w in text for w in ("must name its planted 'fault'", "the id is used twice",
                                          "its design 'nowhere' is not in 'designs'", "acceptance",
                                          "'bar' must give a number", "only a part expected to FAIL can be critical")), text)
        wrong = dict(SET, format="something else")
        try:
            CT.load_set(write_set("wrong", wrong))
            check("a file in another form is refused", False, "no TrialError")
        except CT.TrialError as e:
            check("a file in another form is refused", "is not in the form" in str(e), str(e))

        print("2. A practice trial: outcomes, majority, bar")
        SENT.clear()
        script("trial", TRIAL)
        client = new_client()
        rc, out = quiet(CT.run_trial, good, client, 3)
        result = rc
        outcomes = [(a["piece"], a["outcome"]) for a in result["answers"]]
        check("12 answers: every part x every seed", len(outcomes) == 12 and not result["stopped"], str(outcomes))
        want = [("G1", "correct"), ("G2", "false alarm"), ("F1", "caught"), ("F2", "missed"),
                ("G1", "correct"), ("G2", "false alarm"), ("F1", "caught"), ("F2", "caught"),
                ("G1", "not usable"), ("G2", "correct"), ("F1", "caught"), ("F2", "not usable")]
        check("each answer judged as planned (the verdict of the LINES: a PASS with a line not ok is a FAIL; no JSON "
              "and outside the form are not usable)",
              outcomes == want, str(outcomes))
        notes = {(a["piece"], a["seed"]): a["note"] for a in result["answers"]}
        check("the notes say why an answer is not usable",
              "the checker said PASS, its lines say FAIL (A1: closes)" in notes[("G2", 2)]
              and "no answer (BAD_JSON)" in notes[("G1", 3)] and "outside the form" in notes[("F2", 3)], str(notes))
        hits = [(a["piece"], a["seed"]) for a in result["answers"] if a["reason_hit"]]
        check("the right-reason guess: keyword found twice for F1, not for the vague answer, F2 once",
              hits == [("F1", 1), ("F1", 2), ("F2", 2)], str(hits))
        s = CT.score(result)
        rows = {r["piece"]: r for r in s["rows"]}
        check("majority: F1 caught (3 of 3), F2 not (1 of 3), G1 right (2 of 3), G2 wrong (2 false alarms of 3)",
              rows["F1"]["majority_right"] and not rows["F2"]["majority_right"] and rows["G1"]["majority_right"]
              and rows["G2"]["majority_wrong"], str(rows))
        check("totals: 1 fault caught of 2, 1 false alarm by majority, usable 10 of 12, right reason 1",
              s["faults_caught"] == 1 and s["false_alarms"] == 1 and abs(s["usable_share"] - 10 / 12) < 1e-9
              and s["right_reason"] == 1, str({k: s[k] for k in ("faults_caught", "false_alarms", "usable_share",
                                                                 "right_reason")}))
        lines = [ok for ok, _ in s["bar_lines"]]
        check("the bar: critical F1 met, faults caught not met, false alarms not met, usable not met, no cut-off "
              "met, reason met; overall not met", s["complete"] and lines == [True, False, False, False, True, True]
              and s["bar_met"] is False and s["cut_offs"] == 0,
              str(s["bar_lines"]))
        rc2, card = quiet(CT.print_scorecard, result)
        check("(CR 59, review) the scorecard counts the checker's word against its lines (1 PASS by the checker that "
              "its lines make a FAIL)", "PASS by the checker, FAIL by its lines 1 of 12" in card
              and "FAIL by the checker, PASS by its lines 0 of 12" in card, card[-700:])
        check("the scorecard says DOES NOT MEET in plain words, with no red or yellow marker",
              "DOES NOT MEET the bar" in card and "[FAIL]" not in card and "FAILED" not in card
              and "ERROR" not in card and "WARNING" not in card, card[-600:])

        slip_c = J(SET["pieces"][0], v(True, items=[{"id": "C1", "text": "no window code", "ok": False, "note": "has window code"}],
                                       section="constraints"))
        slip_a = J(SET["pieces"][0], v(True, added=["saves a file"]))
        check("(CR 59) a PASS with a CONSTRAINT not ok, or with an ADDITION, is a FAIL by its lines (noted as a mismatch)",
              slip_c[0] == "false alarm" and "C1: has window code" in slip_c[1]
              and slip_a[0] == "false alarm" and "added: saves a file" in slip_a[1], (slip_c, slip_a))
        empty = J(SET["pieces"][0], dict(v(True), parent_rules=[]))
        check("(1.1.0) an answer with no parent_rules line is outside the form (the 'what is missing' step is required)",
              empty[0] == "not usable" and "parent_rules" in empty[1], empty)
        none_added = J(SET["pieces"][0], v(True, added=["None", "nothing added."]))
        check("(review) 'None' or 'nothing added' in added is not an addition: the PASS stands",
              none_added == ("correct", ""), none_added)
        skipped = J(SET["pieces"][0], dict(v(True), constraints=[]))
        check("(1.5.0) a PASS that skips the part's own constraint C1 is not usable: the narrowed form refuses it",
              skipped[0] == "not usable" and "answer outside the form" in skipped[1] and "constraints" in skipped[1],
              skipped)
        doubled = J(SET["pieces"][0], dict(v(True), acceptance=[{"id": "A1", "text": "3 lines in all", "ok": True, "note": ""}] * 2))
        check("(1.5.0) a PASS that answers A1 twice is not usable", doubled[0] == "not usable", doubled)
        big = dict(SET["pieces"][0], node=dict(SET["pieces"][0]["node"], constraints=[f"rule {i}" for i in range(12)]))
        big_set = CT.load_set(write_set("tiny", SET))
        all12 = CT.judge(big, dict(v(True), constraints=[{"id": f"C{i}", "text": f"rule {i - 1}", "ok": True, "note": ""} for i in range(1, 13)]),
                         CT.numbers_for(big_set, big))
        some = CT.judge(big, dict(v(True), constraints=[{"id": f"C{i}", "text": f"rule {i - 1}", "ok": True, "note": ""} for i in range(1, 11)]),
                        CT.numbers_for(big_set, big))
        check("(1.5.0) a part with 12 constraints: all 12 numbers answered can PASS; 10 of 12 is outside the form",
              all12 == ("correct", "") and some[0] == "not usable", (all12, some))
        bare = J(SET["pieces"][2], dict(v(False, "something", a="2 lines in all"),
                                        parent_rules=[{"id": "R0.1", "text": TINY_RULE, "ok": True, "note": ""}]))
        check("(CR 59) a FAIL with no failed line and no addition is a PASS by its lines (noted as a mismatch)",
              bare[0] == "missed" and "the checker said FAIL, its lines say PASS (every line ok and nothing added)"
              in bare[1], bare)
        # (1.6.0) the copied text is the proof of reading: code checks every copy
        other = J(SET["pieces"][0], dict(v(True), parent_rules=[{"id": "R0.1", "text": "3 lines in all", "ok": True,
                                                                  "note": ""}]))
        check("(1.6.0) a copy of ANOTHER line's text under R0.1: not usable, the wrong copy named",
              other[0] == "not usable" and "R0.1: the copied text is not the line's text" in other[1], other)
        cut = J(SET["pieces"][2], dict(v(False, "only 2", a="2 lines in all"),
                                       parent_rules=[{"id": "R0.1", "text": TINY_RULE[:30], "ok": False, "note": "x"}]))
        check("(1.6.0) a CUT copy makes even a FAIL not usable (the copy must be whole)", cut[0] == "not usable", cut)
        loose = J(SET["pieces"][0], dict(v(True), parent_rules=[{"id": "R0.1", "text": "R0.1:  " + TINY_RULE.replace(
            " one line", "\n one  line"), "ok": True, "note": ""}]))
        check("(1.6.0) extra spaces, a line break and a leading copy of the number are allowed",
              loose == ("correct", ""), loose)
        a_wrong = J(SET["pieces"][0], v(True, a="3 lines"))
        check("(1.6.0) the part's own lines are checked too: A1 copied short is not usable",
              a_wrong[0] == "not usable" and "A1:" in a_wrong[1], a_wrong)
        sib = [n["id"] for n in CT.siblings(good, good["pieces"][2])]
        check("(review) the siblings of F1 (N1.1) are the GOOD parts of its design with another id: N1.2",
              sib == ["N1.2"], sib)
        hit = CT.reason_hit(SET["pieces"][3], v(False, "something", added=["closes after 3 s twice"]))
        check("(1.1.0) the right-reason guess reads the additions too", hit is True)

        print("3. What is sent")
        bodies = list(SENT)
        seeds = [b["options"].get("seed") for b in bodies]
        check("seed 1, 2, 3 for the three repeats", seeds == [1] * 4 + [2] * 4 + [3] * 4, str(seeds))
        b0 = bodies[0]
        check("the tree's checker system text and the check answer form narrowed to the part's numbers",
              b0["messages"][0]["content"] == stations.CHECK_SYSTEM and b0["format"] == tiny_form())
        check("(1.5.0) the design document's numbered rules go with a part under the top node; the part's lines too",
              "R0.1  Shows Hello world 3 times" in b0["messages"][1]["content"]
              and "A1  3 lines in all" in b0["messages"][1]["content"]
              and "C1  no window code" in b0["messages"][1]["content"]
              and "THE PART TO CHECK" in b0["messages"][1]["content"])
        rows_failed = {(a["piece"], a["seed"]): a["failed_numbers"] for a in result["answers"]}
        check("(1.5.0) the failed numbers are recorded with each answer (F1 seed 1: R0.1)",
              rows_failed.get(("F1", 1)) == ["R0.1"] and rows_failed.get(("G1", 1)) == [], rows_failed)
        check("(review) the siblings are listed; the top node's placeholder acceptance is not shown as a parent rule",
              "ITS SIBLING PARTS" in b0["messages"][1]["content"] and "N1.2 TinyWindow" in b0["messages"][1]["content"]
              and "does everything the design document describes" not in b0["messages"][1]["content"],
              b0["messages"][1]["content"][:600])
        check("the profile's settings: window 4096, reply 1024, temperature 0.1, no thinking field",
              b0["options"].get("num_ctx") == 4096 and b0["options"].get("num_predict") == 1024
              and b0["options"].get("temperature") == 0.1 and "think" not in b0, str(b0["options"]))
        check("the result records the profile, its settings and the expected answers",
              result["profile"] == "check-b" and result["profile_settings"]["num_ctx"] == 4096
              and result["expected"] == {"G1": "PASS", "G2": "PASS", "F1": "FAIL", "F2": "FAIL"}
              and result["critical"] == ["F1"])

        script("cut", [{"model": B, "fail": "TRUNCATED"}, {"model": B, "fail": "CONTEXT_FULL"},
                       {"model": B, "fail": "EMPTY"}])
        result_cut, _ = quiet(CT.run_trial, good, new_client(), 3, ["F1"])
        cut = [(a["outcome"], a["note"].split(":")[0]) for a in result_cut["answers"]]
        check("a cut-off answer is never a verdict: TRUNCATED, CONTEXT_FULL and EMPTY are 'not usable' and the trial "
              "goes on", cut == [("not usable", "no answer (TRUNCATED)"), ("not usable", "no answer (CONTEXT_FULL)"),
                                 ("not usable", "no answer (EMPTY)")] and not result_cut["stopped"], str(cut))
        check("TRUNCATED and CONTEXT_FULL are marked cut off (EMPTY is not usable but not a cut-off)",
              [a["cut_off"] for a in result_cut["answers"]] == [True, True, False]
              and CT.score(result_cut)["cut_offs"] == 2)

        print("4. A machine problem stops the trial")
        script("stop", TRIAL[:2] + [{"model": B, "fail": "NETWORK"}])
        result_stop, _ = quiet(CT.run_trial, good, new_client(), 3)
        s_stop = CT.score(result_stop)
        check("stopped after 2 answers; the stop is recorded; the bar is not scored",
              len(result_stop["answers"]) == 2 and result_stop["stopped"].startswith("NETWORK")
              and not s_stop["complete"] and s_stop["bar_met"] is None, str(result_stop["stopped"]))

        print("5. The command line")
        write_set("tiny", SET)
        script("nothing", [])
        SENT.clear()
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--list"])
        check("--list shows the set and the bar and sends nothing", rc == 0 and "F1" in out and "The bar" in out
              and not SENT, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--only", "G1,X9"])
        check("--only with an unknown part: a plain [STOP], nothing sent",
              rc == 1 and "[STOP] --only names parts that are not in the set: X9" in out and not SENT, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--repeats", "0"])
        check("--repeats 0: a plain [STOP]", rc == 1 and "[STOP] --repeats must be from 1 to 10" in out, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "cloud-1"])
        check("(1.3.0) a Gemini profile as checker in PRACTICE mode: a plain [STOP] (no Gemini stand-in), nothing sent",
              rc == 1 and "[STOP] Practice mode has no Gemini stand-in" in out and not SENT, out[-300:])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "no_such_set"])
        check("an unknown test set: a plain [STOP]", rc == 1 and "[STOP] The test set" in out, out[-300:])
        script("trial", TRIAL)
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny"])
        saved_a = sorted((TMP / "checker_tests" / "results").glob("tiny_check-b_*.json"))
        check("a whole trial that misses the bar ends normally (exit 0) and saves its result",
              rc == 0 and "DOES NOT MEET the bar" in out and len(saved_a) == 1, out[-400:])
        script("perfect", PERFECT)
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "check-c", "--repeats", "1"])
        saved_b = sorted((TMP / "checker_tests" / "results").glob("tiny_check-c_*.json"))
        check("another checker profile, 1 repeat, every answer right: MEETS the bar",
              rc == 0 and "MEETS the bar" in out and "DOES NOT" not in out and len(saved_b) == 1, out[-400:])
        script("perfect_but_cut", PERFECT[:3] + [{"model": C, "fail": "TRUNCATED"}])
        rc, out_cut = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "check-c", "--repeats", "1"])
        check("ONE cut-off answer misses the bar (the user's rule: any cut-off must be fixed), and the card says so",
              rc == 0 and "not met  questions or answers cut off: 1 (at most 0" in out_cut
              and "CUT OFF: fix the setting" in out_cut and "DOES NOT MEET the bar" in out_cut, out_cut[-700:])
        rc, out = quiet(CT.main, ["checker_trial", "--compare", saved_a[0].name, str(saved_b[0])])
        f1 = [ln for ln in out.splitlines() if ln.strip().startswith("F1")]
        check("--compare shows the two side by side (F1: 3 of 3 right in A, 1 of 1 in B; A misses the bar, B meets it)",
              rc == 0 and "A = check-b" in out and "B = check-c" in out and len(f1) == 1
              and "3 of 3 right" in f1[0] and "1 of 1 right" in f1[0]
              and "A: DOES NOT MEET the bar" in out and "B: MEETS the bar" in out, out[-600:])
        script("stop", TRIAL[:1] + [{"model": B, "fail": "SERVER"}])
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny"])
        check("a machine stop in a run: exit 1, the partial result saved, the bar not scored",
              rc == 1 and "the bar is not scored" in out and "[STOP] The trial stopped: SERVER" in out, out[-400:])
        rc, out = quiet(CT.main, ["checker_trial", "--compare", "no_such_result", "neither"])
        check("--compare with an unknown file: a plain [STOP]", rc == 1 and "[STOP] No result file" in out, out[-300:])

        print("7. (CR 59) --setting and the part's own names")
        own = J(SET["pieces"][0], v(True, added=["TinyLogic.Run()", "TinyLogic.Run", "TinyLogic"]))
        check("the part's own provided method (with or without its parameters) and its own class under 'added' do "
              "not count: the PASS stands", own == ("correct", ""), own)
        real_add = J(SET["pieces"][0], v(True, added=["TinyLogic.Run()", "saves the lines to a file"]))
        check("a real addition next to an own name still makes it a FAIL by its lines",
              real_add[0] == "false alarm" and "saves the lines to a file" in real_add[1]
              and "TinyLogic.Run()" not in real_add[1], real_add)
        for fake in ("TinyLogic.Run(string)", "TinyLogic.Run (also saves a file)", "TinyLogic.Run(int, bool)"):
            res = J(SET["pieces"][0], v(True, added=[fake]))
            check(f"(review) a changed parameter list or free text is still an addition: {fake}",
                  res[0] == "false alarm" and fake in res[1], res)
        spaced = J(SET["pieces"][0], v(True, added=["tinylogic.run( )", "TinyLogic.Run."]))
        check("(review) the own signature with other spacing or case, or a trailing dot, is not an addition",
              spaced == ("correct", ""), spaced)
        listed = (TMP / "test_profiles.json").read_bytes()
        SENT.clear()
        script("perfect_set", PERFECT)
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "check-c", "--repeats", "1",
                                  "--setting", "temperature=1.0", "--setting", "top_k=64", "--setting", "think=true"])
        saved_s = sorted((TMP / "checker_tests" / "results").glob("tiny_check-c_temperature_1.0*.json"))
        rec = json.loads(saved_s[0].read_text(encoding="utf-8")) if saved_s else {}
        opts = SENT[0]["options"] if SENT else {}
        check("--setting temperature=1.0, top_k=64, think=true: sent in every request, named and recorded",
              rc == 0 and len(SENT) == 4 and opts.get("temperature") == 1.0 and opts.get("top_k") == 64
              and SENT[0].get("think") is True and "THIS TRIAL only" in out
              and rec.get("profile") == "check-c+temperature=1.0,top_k=64,think=true"
              and rec.get("settings_set") == {"temperature": 1.0, "top_k": 64, "think": True}
              and rec.get("profile_settings", {}).get("temperature") == 1.0, (rc, opts, rec.get("profile"), out[-300:]))
        check("--setting leaves the profile list untouched", (TMP / "test_profiles.json").read_bytes() == listed)
        for bad, word in ((["--setting", "colour=red"], "KEY one of"), (["--setting", "temperature=hot"], "must be a number"),
                          (["--setting", "num_predict=9000"], "must be smaller than 'num_ctx'"),
                          (["--setting", "temperature=1", "--setting", "temperature=0.5"], "given twice")):
            SENT.clear()
            rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "check-c"] + bad)
            check(f"--setting refused before anything is sent: {' '.join(bad[1::2])}",
                  rc == 1 and "[STOP]" in out and word in out and not SENT, out[-300:])

        section_8()
        section_9()

        print("6. Your test set (data\\checker_tests\\b3_known_faults.json)")
        real = REAL_DATA / "checker_tests" / "b3_known_faults.json"
        if real.is_file() and (REAL_DATA / "DD" / "hello_window.md").is_file() \
                and (REAL_DATA / "DD" / "alphabet_adder.md").is_file():
            for name in ("hello_window.md", "alphabet_adder.md"):
                shutil.copy(REAL_DATA / "DD" / name, TMP / "DD" / name)
            b3 = CT.load_set(real)
            exp = [p["expect"] for p in b3["pieces"]]
            check("it loads: 12 parts, 6 good, 6 with a fault, F1-F3 critical",
                  len(exp) == 12 and exp.count("PASS") == 6 and exp.count("FAIL") == 6
                  and [p["id"] for p in b3["pieces"] if p.get("critical")] == ["F1", "F2", "F3"])
            sizes = []
            for p in b3["pieces"]:
                design_file, text = b3["designs"][p["design"]]
                parent = CT.top_node(design_file, text)
                prompt = "\n\n".join([f"THE PARENT {parent['id']}", text, json.dumps(CT.full_node(p["node"]))])
                sizes.append(len(stations.CHECK_SYSTEM) + len(prompt))
            check("every prompt is far below an 8K window (under 12,000 characters, about 4,000 tokens)",
                  max(sizes) < 12000, str(max(sizes)))
        else:
            print("  [OK ] skipped: no test set or design documents in the data folder on this computer")
        section_10()
        section_11()
    except Exception as e:                                   # a crash is a FAIL, not a traceback
        import traceback
        check("the check ran to the end", False, f"{type(e).__name__}: {e}\n{traceback.format_exc()}")
    finally:
        cfg.PRACTICE_SCRIPT = saved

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
        pass
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_checker_trial", main))

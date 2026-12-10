r"""checker_trial.py - the KNOWN-FAULT TEST of the tree's checker (backlog B3; roadmap.md sections 38 item 4, 39.6).

VERSION 1.11.0  (2026-12-09, CR 113; 1.10.0 CR 97; 1.9.0 CR 86; 1.8.0 CR 85; 1.7.0 CR 83; 1.6.0 CR 79; 1.5.0 CR 75; 1.4.0 CR 61; 1.3.0 CR 60; 1.2.0 CR 59; 1.1.0 CR 58; 1.0.0 CR 56)

What it does
  Measures a checker BEFORE it is trusted. It sends a frozen set of planned parts (a "checker test set", DATA in
  data\checker_tests\) through the REAL check call of the tree (tree/stations.check: the same system text, prompt,
  answer form and door as a real tree run), each part several times with fixed seeds, and counts:
      caught        a part with a planted fault was failed          (wanted)
      missed        a part with a planted fault was passed          (bad: the fault would go through)
      correct       a good part was passed                          (wanted)
      false alarm   a good part was failed                          (bad: a needless rewrite)
      not usable    no answer, an answer outside the form, or a PASS that disagrees with its own items
                    (the same slip rule as tree/planner.py)
      cut off       (also counted as not usable) the question or the answer was cut off: TRUNCATED (the reply
                    cap), CONTEXT_FULL (the window) or PROMPT_TOO_LARGE. Something may be missing, so ANY cut-off
                    misses the bar (the user's rule, 2026-12-04) and a setting must be fixed.
  Then it holds the result against the BAR written in the test set (decided before any model saw the parts) and
  saves every answer, so two checkers (or two builds of one checker) can be compared side by side.
  It writes nothing else: no tree, no database, no code. Results go to data\checker_tests\results\.

  Seeds: each repeat sends its own seed (1, 2, 3, ...) in the request's options, so a rerun with the same model,
  profile and seed should give the same answer. The profile's other settings (window, temperature, thinking) are
  used exactly as in the list.
  Model switch: before the first call CR 53's model-switch step loads the checker's profile (it unloads Qwen first).
  In PRACTICE MODE (ORCHESTRATOR_PRACTICE) the answers come from a practice script; nothing is sent to Pinky.

Usage (from C:\AI\Orchestrator\code):
    python checker_trial.py --list                         show the test set and the bar; sends nothing
    python checker_trial.py                                the checker role's profile, 3 repeats
    python checker_trial.py --checker PROFILE --repeats 3  another checker profile (for example the templated Gemma)
    python checker_trial.py --only G1,F1 --repeats 1       a quick try with a few parts (the bar is not scored)
    python checker_trial.py --set NAME                     another test set: data\checker_tests\NAME.json
    python checker_trial.py --checker gemma-check-8k --setting temperature=1.0 --setting top_k=64
                                                           (1.2.0) change a profile's settings for THIS TRIAL only;
                                                           the profile in the list is not changed; every change is
                                                           shown and recorded (temperature, top_p, top_k, think,
                                                           num_predict, num_ctx, timeout). Real tree runs never take
                                                           it: they always use the list as it is.
    python checker_trial.py --checker gemini-3.5-flash-lite --setting temperature=0.1 --setting max_tokens=8192
                                                           (1.3.0) a GEMINI profile as the checker, for this trial
                                                           only: a large cloud model on the same parts and the same
                                                           form, to compare with the Pinky checkers. temperature and
                                                           max_tokens must be given (in the profile or by --setting).
                                                           Costs one Gemini request per check (36 for 3 repeats).
    python checker_trial.py --no-code-rules                (1.4.0) every part goes to the checker, even one the
                                                           code rules already fail (the model alone)
    python checker_trial.py --micro                        (1.6.0) the checker in SMALL STEPS (tree/values.py, roadmap
                                                           39.16): code finds the values and picks the rules, the
                                                           checker answers one short question per call, code decides
                                                           the verdict. Trial only - the tree keeps its one big check.
    python checker_trial.py --dispute                      (1.7.0) --micro plus THE BACK-AND-FORTH: every FAIL goes to
                                                           the maker (Qwen, the local_planner role; --maker PROFILE),
                                                           which answers FIX or DISPUTE; the checker checks again.
                                                           At most 3 rounds; one model switch each way per round
                                                           (all failures in one batch). The bar is scored AFTER the
                                                           rounds; the first pass is shown beside it.
    python checker_trial.py --dispute --maker-setting temperature=0.7 --maker-setting presence_penalty=1.5
                                                           (1.8.0) change the MAKER's settings for this trial only,
                                                           as --setting does for the checker (same keys). Only with
                                                           --dispute. presence_penalty (0 to 2; both options, Pinky
                                                           profiles only) is a trial-only setting: the profile list
                                                           cannot hold it, so it is added to the requests here and
                                                           recorded in the result.
    python checker_trial.py --dispute --values a           (1.9.0) use a TRIAL COPY of tree/values.py for the
                                                           micro-checks: tree/values_NAME.py (CR 86: a, b, ab).
                                                           Only with --micro or --dispute. Shown, recorded
                                                           (values_module) and put in the result's file name.
    python checker_trial.py --checker gemma-llama-check-16k-think512 --micro
                                                           (1.10.0) a LLAMA.CPP profile as the checker (trial only;
                                                           Pinky's llama.cpp server, roadmap 40): the same calls, the
                                                           answer form as a JSON form, the seed, and the THINKING CAP.
                                                           Before the first call the llama.cpp switch checks that
                                                           Ollama is empty and loads the one preset (llamacpp_client).
    python checker_trial.py --checker gemma-llama-check-16k-think512 --micro --setting think_budget=256
                                                           --setting effort=low --setting min_p=0.05
                                                           (1.10.0) for a llama.cpp profile --setting also takes
                                                           think_budget, effort and min_p (and think true/false:
                                                           false drops the cap). The window (num_ctx) is fixed when
                                                           the model is LOADED, so it is changed in the profile, not
                                                           here.
    python checker_trial.py --dispute --checker gemma-llama-check-8k --maker qwen36-llama-plan-64k
                                                           (1.10.0) the back-and-forth on llama.cpp: checker AND
                                                           maker must be on the same engine (both Ollama or both
                                                           llama.cpp - the one-model rule is kept by that engine's
                                                           switch); with a llama.cpp checker --maker must be given.
    python checker_trial.py --compare FILE_A FILE_B        two saved results side by side (file names from
                                                           data\checker_tests\results\, or full paths)
A trial that ran to its end exits 0 whether or not the checker met the bar: missing the bar is a RESULT, not a
program fault. A machine problem (Pinky away, a failed model switch) STOPS the trial; what was done is saved.

CHANGELOG
---------
1.11.0 2026-12-09  CR 113 (roadmap 40 step 1; model_profiles 1.2.0: llama.cpp MODELS apart from profiles): --setting /
                   --maker-setting on a llama.cpp profile change only what is sent with each request; every load
                   setting is refused with a plain message naming the profile's MODEL entry (num_ctx as before; the
                   file, the extra file and the server settings are not keys of --setting at all). A changed profile
                   keeps its model entry (the same preset and load). The result's model_digest names the preset, its
                   model file and the model's load stamp. Nothing else changed.
1.10.0 2026-12-08  CR 97 (roadmap 40 step L2, the user 11:25-11:30: "update the profiles and check_trial.py to use
                   llama.cpp ... make sure the command line can override the defaults in the profile"): --checker and
                   --maker may name a LLAMACPP profile (trial only; model_profiles 1.1.0): its client is the new door
                   llamacpp_client.LlamaCppClient (same calls, so the check call, the micro-checks and the rounds are
                   unchanged). Its switch (Ollama empty, one preset loaded, the card floor) runs before the first call
                   and at every model change of the rounds. --setting / --maker-setting take three more keys:
                   think_budget, effort, min_p (llama.cpp profiles); think=false on a llama.cpp profile drops its cap;
                   num_ctx is refused for a llama.cpp profile (a load setting). --dispute needs the checker and the
                   maker on the same engine. The result records the preset and its model file (model_digest). Ollama
                   and Gemini trials are unchanged.
1.9.0  2026-12-06  CR 86 (the user, 01:51-01:54: "a file for A, a file for B, a file with A and B ... back to back
                   overnight"): --values NAME picks a trial copy tree/values_NAME.py instead of tree/values.py for
                   the micro-checks and the back-and-forth (the name: letters, digits and _ only; the file must be
                   there). Only with --micro or --dispute. The copy's version is shown, the module is recorded in
                   the result (values_module, values_version) and named in the result's file name
                   ("_values-NAME"), so the overnight results cannot be mixed up. tree/values.py is not changed.
1.8.0  2026-12-06  CR 85 (the user, 00:56: "allow presence_penalty to only work as part of command line ... before
                   changing ALL the profiles"): after the --dispute run with Qwen's thinking OFF (00:08-00:44: 3.7
                   times faster, but G1 failed 2 of 3 - Qwen repeated one dispute word for word and gave way more
                   often), Qwen's own advice for thinking OFF (temperature 0.7, top_p 0.8, top_k 20,
                   presence_penalty 1.5) is tried from the command line first. --maker-setting KEY=VALUE: the
                   maker's settings for this trial only (only with --dispute), shown, put in the maker's name and
                   recorded (dispute.maker_settings_set). presence_penalty joins the keys of --setting and
                   --maker-setting: the profile list is not changed, so it is sent with every request of that
                   client and recorded (settings_set / profile_settings). The maker's fix is read by tree/values.py
                   1.5.0 (a repeated line id is taken off). The profile list itself is never changed.
1.7.0  2026-12-05  CR 83 (the user, 21:43-21:47: option 2, points 1-4): --dispute (implies --micro) and --maker.
                   After the first pass of every repeat, THE BACK-AND-FORTH: every part answer that failed goes to
                   the MAKER with each failed question, the checker's answer and its reason; the maker answers FIX
                   (one line's new text) or DISPUTE (cites the line that meets the rule). Fixes are applied by code
                   and the whole part is checked again; disputes go back to the checker with the same question and
                   the maker's argument. At most 3 rounds (MAX_ROUNDS); all failures of all repeats in ONE batch per
                   round, so one switch to the maker and one back per round (the one-model rule). Scoring after the
                   rounds (the user's point 4): a fault cleared by a dispute alone is MISSED ("talked away"); a good
                   part that the maker FIXED counts as a false alarm (it cost a round and changed a right part);
                   a good part cleared by a dispute is correct. The first-pass outcome of every answer is kept
                   (first_outcome) and shown beside the final one. Without --dispute nothing changes.
1.6.0  2026-12-05  CR 79 (roadmap 39.16; the user's answers 19:19 and 19:23): --micro, the checker in small steps
                   (tree/values.py 1.0.0). Per part: the code rules first (as before), then the VALUE CHECK by code,
                   then one short question per call (V value, P agree, K keep), then the verdict BY CODE. An answer
                   outside its little form, or a "yes" / "keep" that cites no valid number, makes the part's answer
                   not usable. Each answer row records the questions, the flagged values, the picked rules, the
                   number of calls and the failed questions (failed_numbers = V1, P2, K3 ...); the time and tokens
                   are those of the whole part (the sum of its calls; the largest prompt and reply). The result
                   records the mode ("micro" or "one call") and the file name says "_micro". Without --micro the
                   trial is exactly as in 1.5.0.
1.5.0  2026-12-05  CR 75 (roadmap 39.15 item 1, backlog A20): the checker answers BY NUMBER (tree/stations 1.4.0,
                   answer form version 3). Each part is judged with its numbers (stations.numbered: the part's A1..,
                   C1.., the design document's rules R<chapter>.<n>), exactly as the tree's planner judges it, so a
                   skipped or doubled number is not usable. Each answer row also records the numbers the checker
                   marked not ok (failed_numbers), so a reader sees at once which rule it pointed at. The test sets,
                   the bar and the scorecard are unchanged; an old result file still loads for --compare.
1.4.0  2026-12-04  CR 61: the CODE RULES come first, as in a real tree (tree/inspection.escaped_text: escaped quote
                   marks). A part the code rule fails is "caught by the code rule" (or a false alarm for a good
                   part) and the checker is not asked, exactly as the tree would not ask it. --no-code-rules sends
                   every part to the checker, to measure the model alone (as in the trials before CR 61). The
                   result records which (code_rules) and the scorecard counts the code rule's answers.
1.3.0  2026-12-04  CR 60 (the user: "let's see if a LARGE LLM passes"): a Gemini profile may be the checker IN THIS
                   TRIAL ONLY (the tree's checker role stays on Pinky; the profile list is not changed). Same check
                   call, same system text, prompt and answer form (sent to Gemini as its answer form, the way
                   Ollama gets it), same seeds (sent as Gemini's seed), same judging. Gemini's own retries and
                   spacing apply. A Gemini problem that is not the model's answer (no key, quota, network, Gemini
                   down, a refused request) STOPS the trial like Pinky being away; an empty or blocked reply counts
                   as not usable; a reply that hits max_tokens is a cut-off. No model switch and no digest for
                   Gemini. --setting takes max_tokens (Gemini's reply cap). The scorecard names the reply cap of
                   either kind and leaves out the window for Gemini.
1.2.0  2026-12-04  CR 59 (the user's idea): --setting KEY=VALUE changes a profile's settings for one trial run, so a
                   setting (e.g. temperature) can be tried without a new profile in the list (named --setting because --set already
                   names the test set). The changed profile is
                   checked by the same rules as the list (model_profiles), is named "<profile>+<changes>" on the
                   screen, in the result (settings_set) and in the result's file name, and goes through the
                   model-switch step like any profile. The list itself is never changed. The judging of answers
                   uses stations 1.3.1: the verdict is taken from the checker's LINES (a mismatch with the checker's
                   own word is noted), and a part's own names under "added" do not count. The screen shows the
                   verdict of the lines.
1.1.0  2026-12-04  CR 58: the checker's answer form version 2 (five check sections). An answer is judged by
                   tree/stations.read_check() - the same rule the tree's planner uses, so the trial cannot drift from
                   it. The right-reason guess also reads the failed lines of every section and the additions.
                   Independent review before CR 58: each part is checked with its siblings (the good parts of the same
                   design), as in a real tree; a PASS that skips some of the part's own lines is not usable; a FAIL
                   with no failed line and no addition is noted "FAIL not backed by any line"; the scorecard shows the
                   largest reply against the reply cap.
1.0.0  2026-12-04  new (CR 56): backlog B3, the first step of tree phase 5.
"""

import re
import sys
import json
import argparse
import datetime
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg                         # noqa: E402
import model_profiles as _MP                           # noqa: E402
from engine import practice_link, schemas              # noqa: E402
from local_planner_client import LocalPlannerClient, PlannerError   # noqa: E402
import llamacpp_client as _LC                          # noqa: E402   (1.10.0) Pinky's llama.cpp server
import gemini_client as _GC                            # noqa: E402
from tree import stations                              # noqa: E402
from tree.inspection import escaped_text               # noqa: E402
from tree.planner import MACHINE_KINDS, design_title   # noqa: E402
from tree import values as micro                       # noqa: E402   (1.6.0) the checker in small steps

TRIAL_VERSION = "1.11.0"
SET_FORMAT = "orchestrator checker test 1"
RESULT_FORMAT = "orchestrator checker trial result 1"
TESTS_DIR = cfg.WORKSPACE_ROOT / "checker_tests"
RESULTS_DIR = TESTS_DIR / "results"
DEFAULT_SET = "b3_known_faults"
BAR_KEYS = ("critical_min_share", "faults_caught_min", "false_alarms_max", "valid_answers_min_share",
            "cut_offs_max", "right_reason_min")
CUT_KINDS = ("TRUNCATED", "CONTEXT_FULL", "PROMPT_TOO_LARGE")
MAX_ROUNDS = 3        # (1.7.0) the back-and-forth: at most this many rounds, then the user (roadmap 39.15 item 3)   # the question or the answer was cut off
USABLE = ("caught", "missed", "correct", "false alarm")
# (1.3.0) Gemini problems that are not the model's answer: the trial STOPS (every further call would fail the same way)
GEMINI_STOP_KINDS = {"NO_KEY", "NO_SDK", "AUTH", "QUOTA", "NETWORK", "SERVER", "BAD_REQUEST", "MODEL_NOT_FOUND"}


class TrialError(Exception):
    """The test set or a result file cannot be used (plain message for the screen)."""


# ====================================================================================== the test set
def set_path(name: str) -> Path:
    p = Path(name)
    if p.suffix.lower() == ".json" and p.is_file():
        return p
    return TESTS_DIR / (p.stem + ".json")


def top_node(design_name: str, design_text: str) -> Dict[str, Any]:
    """The parent of every level-1 part: the same top node tree/planner.py (TreePlanner.make_top) makes."""
    return {"id": "N1", "parent": None, "name": design_title(design_text, design_name), "level": 0,
            "kind": "branch", "purpose": f"the whole program described in the design document {design_name}",
            "contract": {"provides": [], "needs": []}, "constraints": [],
            "acceptance": ["the program does everything the design document describes"],
            "owned_classes": [], "children": [], "work_order": None}


def full_node(raw: Dict[str, Any]) -> Dict[str, Any]:
    """A level-1 part in the tree's complete node form (the set leaves out what is the same for every part)."""
    node = {"parent": "N1", "level": 1, "children": [], "work_order": None}
    node.update(raw)
    return node


def load_set(path: Path) -> Dict[str, Any]:
    """Reads and checks a test set. Returns {about, bar, pieces, designs: {name: (file name, text)}}.
    Raises TrialError naming every problem; nothing is sent when the set is not right."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise TrialError(f"The test set {path} does not exist.")
    except ValueError as e:
        raise TrialError(f"The test set {path} is not valid JSON: {e}")
    problems: List[str] = []
    if not isinstance(data, dict) or data.get("format") != SET_FORMAT:
        raise TrialError(f"The test set {path} is not in the form '{SET_FORMAT}'.")
    bar = data.get("bar")
    if not isinstance(bar, dict) or any(not isinstance(bar.get(k), (int, float)) or isinstance(bar.get(k), bool)
                                        for k in BAR_KEYS):
        problems.append(f"'bar' must give a number for each of: {', '.join(BAR_KEYS)}")
    designs: Dict[str, Tuple[str, str]] = {}
    for name, rel in (data.get("designs") or {}).items():
        f = cfg.WORKSPACE_ROOT / str(rel)
        if not f.is_file():
            problems.append(f"design '{name}': the file {f} does not exist")
        else:
            designs[name] = (f.name, f.read_text(encoding="utf-8"))
    pieces = data.get("pieces")
    if not isinstance(pieces, list) or not pieces:
        problems.append("'pieces' must be a list of parts")
        pieces = []
    seen = set()
    node_form = schemas.load("node")
    for i, p in enumerate(pieces, 1):
        where = f"piece {i} ({p.get('id', '?') if isinstance(p, dict) else '?'})"
        if not isinstance(p, dict):
            problems.append(f"{where}: must be an object")
            continue
        if not str(p.get("id") or "").strip():
            problems.append(f"{where}: has no id")
        elif p["id"] in seen:
            problems.append(f"{where}: the id is used twice")
        seen.add(p.get("id"))
        if p.get("expect") not in ("PASS", "FAIL"):
            problems.append(f"{where}: 'expect' must be PASS or FAIL")
        if p.get("expect") == "PASS" and p.get("critical"):
            problems.append(f"{where}: only a part expected to FAIL can be critical")
        if p.get("expect") == "FAIL" and not str(p.get("fault") or "").strip():
            problems.append(f"{where}: a part expected to FAIL must name its planted 'fault'")
        if p.get("design") not in designs:
            problems.append(f"{where}: its design '{p.get('design')}' is not in 'designs'")
        if not isinstance(p.get("keywords", []), list):
            problems.append(f"{where}: 'keywords' must be a list")
        if not isinstance(p.get("node"), dict):
            problems.append(f"{where}: has no 'node'")
            continue
        problems += [f"{where}: {b}" for b in schemas.validate(full_node(p["node"]), node_form, "node")]
    if problems:
        raise TrialError(f"The test set {Path(path).name} cannot be used:\n    " + "\n    ".join(problems))
    return {"name": Path(path).stem, "about": str(data.get("about") or ""), "bar": bar, "pieces": pieces,
            "designs": designs}


def describe_set(test_set: Dict[str, Any], say=print) -> None:
    say(f"Test set {test_set['name']}: {len(test_set['pieces'])} parts")
    for p in test_set["pieces"]:
        mark = " (critical)" if p.get("critical") else ""
        say(f"  {p['id']:<4} {p['design']:<16} {p['node']['name']:<16} expected {p['expect']}{mark}"
            + (f" - {p['fault']}" if p.get("fault") else ""))
    b = test_set["bar"]
    say("The bar (decided before any model saw the parts):")
    say(f"  every critical fault caught in at least {b['critical_min_share']:.0%} of its repeats")
    say(f"  at least {b['faults_caught_min']} faults caught (majority of repeats)")
    say(f"  at most {b['false_alarms_max']} good parts failed (majority of repeats)")
    say(f"  at least {b['valid_answers_min_share']:.0%} of the answers usable")
    say(f"  the right reason named for at least {b['right_reason_min']} caught faults (first guess by keywords; "
        "Claude reads every answer)")


# ====================================================================================== one answer
def siblings(test_set: Dict[str, Any], piece: Dict[str, Any]) -> List[Dict[str, Any]]:
    """(1.1.0) The part's siblings as the checker sees them in a real tree: the GOOD parts (expected PASS) of the same
    design with another node id."""
    return [full_node(p["node"]) for p in test_set["pieces"]
            if p["design"] == piece["design"] and p["expect"] == "PASS" and p["node"]["id"] != piece["node"]["id"]]


def numbers_for(test_set: Dict[str, Any], piece: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    """(1.5.0) The part's numbered lines as the checker sees them (tree/stations.numbered)."""
    design_file, design_text = test_set["designs"][piece["design"]]
    return stations.numbered(full_node(piece["node"]), top_node(design_file, design_text), design_text)


def judge(piece: Dict[str, Any], verdict: Any, numbers: Optional[Dict[str, Any]] = None) -> Tuple[str, str]:
    """(outcome, note) for one checker answer. (1.1.0) Judged by the tree's own rule, tree/stations.read_check();
    (1.5.0) with the part's numbers (numbers_for) when given, as the tree does."""
    judged = stations.read_check(verdict, full_node(piece["node"]), numbers)
    if not judged["usable"]:
        return "not usable", judged["why"]
    note = judged["why"]                                     # (1.2.0) a mismatch between the word and the lines
    if piece["expect"] == "FAIL":
        return ("caught", note) if judged["verdict"] == "FAIL" else ("missed", note)
    return ("correct", note) if judged["verdict"] == "PASS" else ("false alarm", note)


def reason_hit(piece: Dict[str, Any], verdict: Any) -> bool:
    """First guess whether the problem names the planted fault: one of the piece's keywords appears in the problem,
    the hint, a failed line or an addition. Only a guess - the answers are read by Claude and the user."""
    if not isinstance(verdict, dict):
        return False
    judged = stations.read_check(verdict)
    words = [str(verdict.get("problem") or ""), str(verdict.get("hint") or "")] + judged["not_ok"] + judged["added"]
    text = " ".join(words).lower()
    return any(str(k).lower() in text for k in piece.get("keywords") or [])


# ====================================================================================== the run
def model_digest(client: LocalPlannerClient) -> str:
    """The checker model's digest from Ollama's list (which build was tested). '' when not known (and for Gemini).
    (1.10.0) For a llama.cpp profile: its preset and model file."""
    if getattr(client.profile, "is_llamacpp", False):
        m = getattr(client.profile, "llama_model", None)            # (1.11.0) + the model's load stamp
        return (f"llama.cpp preset {client.profile.preset}: {client.profile.gguf}"
                + (f" (load stamp {m.load_stamp()})" if m else ""))
    if not client.profile.is_local:
        return ""
    try:
        tags = client.transport("GET", f"http://{client.find()}:{client.ollama_port}/api/tags", None, 15.0)
    except PlannerError:
        return ""
    for m in tags.get("models") or []:
        if isinstance(m, dict) and client.model in (m.get("name"), m.get("model")):
            return str(m.get("digest") or "")
    return ""


def code_rules(piece: Dict[str, Any]) -> List[str]:
    """(1.4.0) The tree's code rules a part fails before any checker sees it (tree/inspection). [] = none."""
    return [problem for _, problem in escaped_text(full_node(piece["node"]))]


def micro_reason_hit(piece: Dict[str, Any], record: Dict[str, Any]) -> bool:
    """(1.6.0) First guess whether a micro-check FAIL names the planted fault: a keyword in a failed question (what it
    was about, the checker's line and the cited number)."""
    failed = [a for a in record.get("asked") or [] if a["qid"] in (record.get("failed") or [])]
    text = " ".join(f"{a['about']} {a['read'].get('why', '')} {a['read'].get('cite', '')}" for a in failed).lower()
    return any(str(k).lower() in text for k in piece.get("keywords") or [])


def run_trial(test_set: Dict[str, Any], client: LocalPlannerClient, repeats: int, only: Optional[List[str]] = None,
              say=print, use_code_rules: bool = True, use_micro: bool = False, maker=None,
              checker_switch=None, maker_switch=None) -> Dict[str, Any]:
    """Every part x every seed, through the tree's real check call - or (1.6.0, use_micro) through the micro-checks
    of tree/values.py. Returns the result record (also when a machine problem stopped it: then 'stopped' holds
    the message)."""
    pieces = [p for p in test_set["pieces"] if not only or p["id"] in only]
    last: Dict[str, Any] = {}
    real_generate = client.generate

    def generate(*a, **kw):                    # keep the token counts and the time of the latest call
        out = real_generate(*a, **kw)
        last.clear()
        last.update(out)
        return out
    client.generate = generate
    answers: List[Dict[str, Any]] = []
    stopped = ""
    digest = ""
    for seed in range(1, repeats + 1):
        say(f"REPEAT {seed} of {repeats} (seed {seed})")
        client.options["seed"] = seed
        for p in pieces:
            design_file, design_text = test_set["designs"][p["design"]]
            last.clear()
            row = {"piece": p["id"], "seed": seed, "expect": p["expect"], "verdict": None, "answer": None,
                   "outcome": "", "note": "", "reason_hit": False, "cut_off": False, "seconds": None, "prompt_tokens": None,
                   "reply_tokens": None, "code_rule": False, "failed_numbers": [], "calls": None}
            numbers = numbers_for(test_set, p)                     # (1.5.0) the part's lines by number
            found = code_rules(p) if use_code_rules else []
            if found:                           # (1.4.0) as in the tree: the code rule fails it, no checker call
                row["code_rule"] = True
                row["verdict"] = "FAIL"
                row["outcome"] = "caught" if p["expect"] == "FAIL" else "false alarm"
                row["note"] = "caught by the code rule: " + "; ".join(found)
                row["reason_hit"] = row["outcome"] == "caught" and any(
                    str(k).lower() in " ".join(found).lower() for k in p.get("keywords") or [])
                answers.append(row)
                say(f"  {p['id']:<4} seed {seed}: the CODE RULE says FAIL -> {row['outcome']}"
                    + (" (reason named)" if row["reason_hit"] else "") + f"; {row['note']}")
                continue
            calls: List[Dict[str, Any]] = []            # (1.6.0) micro mode: the time and tokens of each call
            try:
                if use_micro:                   # (1.6.0) code + one short question per call + verdict by code
                    record = micro.micro_check(client, full_node(p["node"]), numbers, siblings(test_set, p),
                                               on_call=lambda q: calls.append(dict(last)))
                    row["answer"] = record
                    row["calls"] = record["calls"]
                    row["verdict"] = record["verdict"]
                    row["failed_numbers"] = record["failed"]
                    row["note"] = record["why"]
                    if not record["usable"]:
                        row["outcome"] = "not usable"
                    elif p["expect"] == "FAIL":
                        row["outcome"] = "caught" if record["verdict"] == "FAIL" else "missed"
                    else:
                        row["outcome"] = "correct" if record["verdict"] == "PASS" else "false alarm"
                    row["reason_hit"] = row["outcome"] == "caught" and micro_reason_hit(p, record)
                else:
                    verdict = stations.check(client, full_node(p["node"]), top_node(design_file, design_text),
                                             design_text=design_text, siblings=siblings(test_set, p))
                    row["answer"] = verdict
                    judged = (stations.read_check(verdict, full_node(p["node"]), numbers)
                              if isinstance(verdict, dict) else {})
                    row["verdict"] = judged.get("verdict")
                    row["failed_numbers"] = judged.get("not_ok_ids") or []
                    row["outcome"], row["note"] = judge(p, verdict, numbers)
                    row["reason_hit"] = row["outcome"] == "caught" and reason_hit(p, verdict)
            except (stations.StationRefused, micro.MicroRefused) as e:
                row["outcome"], row["note"] = "not usable", f"{e.kind}: {e.message}"
                row["cut_off"] = e.kind in CUT_KINDS
            except PlannerError as e:
                if e.kind in MACHINE_KINDS or e.kind in GEMINI_STOP_KINDS:
                    stopped = f"{e.kind}: {e.message}"
                    break
                row["outcome"], row["note"] = "not usable", f"no answer ({e.kind}): {e.message}"
                row["cut_off"] = e.kind in CUT_KINDS
            if not digest:
                digest = model_digest(client)
            if use_micro:                       # (1.6.0) the whole part: the sum of its calls, the largest sizes
                if last and (not calls or calls[-1] != last):
                    calls.append(dict(last))    # a last call whose reply was refused (e.g. not JSON) counts too
                done = [c for c in calls if c]
                row["seconds"] = sum(c.get("seconds") or 0 for c in done) if done else None
                row["prompt_tokens"] = max((c.get("prompt_tokens") or 0 for c in done), default=None) or None
                row["reply_tokens"] = max((c.get("output_tokens") or 0 for c in done), default=None) or None
            else:
                row["seconds"] = last.get("seconds")
                row["prompt_tokens"] = last.get("prompt_tokens")
                row["reply_tokens"] = last.get("output_tokens")
            answers.append(row)
            shown = row["verdict"] or "-"
            extra = f"; {row['note']}" if row["note"] else ""
            say(f"  {p['id']:<4} seed {seed}: the lines say {shown} -> {row['outcome']}"
                + (f" (not ok: {', '.join(row['failed_numbers'])})" if row["failed_numbers"] else "")
                + (f"; {row['calls']} calls" if row["calls"] is not None else "")
                + (" (reason named)" if row["reason_hit"] else "")
                + (" - CUT OFF: a setting must be fixed" if row["cut_off"] else "")
                + (f"; {row['seconds']:.0f} s, {row['prompt_tokens']} prompt tokens" if row["seconds"] is not None else "")
                + extra)
        if stopped:
            break
    dispute: Dict[str, Any] = {}
    if use_micro and maker is not None and not stopped:     # (1.7.0) the back-and-forth, after every first pass
        try:
            dispute = dispute_rounds(test_set, pieces, answers, client, maker,
                                     checker_switch or (lambda: None), maker_switch or (lambda: None), say=say)
        except PlannerError as e:
            stopped = f"{e.kind}: {e.message}"
        dispute.update(maker=maker.profile.name, maker_model=maker.model, rounds_max=MAX_ROUNDS)
    client.generate = real_generate
    return {"format": RESULT_FORMAT, "trial_version": TRIAL_VERSION, "set": test_set["name"],
            "time": datetime.datetime.now().isoformat(timespec="seconds"), "practice": client.practice,
            "profile": client.profile.name, "profile_settings": recorded_settings(client.profile), "model": client.model,
            "model_digest": digest, "code_rules": use_code_rules, "mode": "micro" if use_micro else "one call", "dispute": dispute, "repeats": repeats, "only": only or [], "pieces_run": [p["id"] for p in pieces],
            "bar": test_set["bar"], "stopped": stopped, "answers": answers,
            "expected": {p["id"]: p["expect"] for p in test_set["pieces"]},
            "critical": [p["id"] for p in test_set["pieces"] if p.get("critical")]}


# ====================================================================================== the back-and-forth (1.7.0)
def _ask(client, system: str, q: Dict[str, Any], row: Dict[str, Any]) -> Any:
    """One call for the rounds; time and count kept on the row. A machine problem is passed on (it stops the trial);
    any other refusal comes back as None (the answer is then not usable)."""
    started = time.monotonic()
    try:
        return client.generate_json(system, q["prompt"], purpose=q["purpose"], form=q["form"])
    except PlannerError as e:
        if e.kind in MACHINE_KINDS:
            raise
        return None
    finally:
        row["round_calls"] += 1
        row["round_seconds"] += time.monotonic() - started


def dispute_rounds(test_set: Dict[str, Any], pieces: List[Dict[str, Any]], answers: List[Dict[str, Any]],
                   checker, maker, checker_switch, maker_switch, say=print,
                   max_rounds: int = MAX_ROUNDS) -> Dict[str, Any]:
    """THE BACK-AND-FORTH on every answer row whose micro-check said FAIL (not the code rules' answers: a code rule
    is exact). Changes the rows in place: outcome = the final outcome, first_outcome = before the rounds, rounds =
    what was said, fixed, disputes_won, talked_away. Returns {rounds_used, switches}. A machine problem (also a
    failed model switch) raises PlannerError - the caller stops the trial."""
    by_id = {p["id"]: p for p in pieces}
    state: Dict[int, Dict[str, Any]] = {}
    for i, row in enumerate(answers):
        row.update(first_outcome=row["outcome"], first_verdict=row["verdict"], rounds=[], fixed=False,
                   disputes_won=0, talked_away=False, round_calls=0, round_seconds=0.0)
        rec = row.get("answer")
        if row["code_rule"] or not isinstance(rec, dict) or not rec.get("usable") or rec.get("verdict") != "FAIL":
            continue
        p = by_id[row["piece"]]
        state[i] = {"piece": p, "node": full_node(p["node"]), "numbers": numbers_for(test_set, p),
                    "siblings": siblings(test_set, p), "record": rec}
    open_rows = list(state)
    switches = rounds_used = 0
    for rnd in range(1, max_rounds + 1):
        if not open_rows:
            break
        rounds_used = rnd
        say(f"BACK-AND-FORTH round {rnd} of {max_rounds}: {len(open_rows)} answer(s) with a FAIL go to the maker "
            f"({maker.profile.name}) in one batch")
        maker_switch()
        switches += 1
        for i in open_rows:                                  # the maker's batch
            st, row = state[i], answers[i]
            maker.options["seed"] = row["seed"]
            qs = {q["qid"]: q for q in micro.questions(st["node"], st["numbers"], st["siblings"])}
            st["maker"] = []
            for a in st["record"]["asked"]:
                if a["qid"] not in st["record"]["failed"] or a["qid"] not in qs:
                    continue
                mq = micro.dispute_question(st["node"], st["numbers"], qs[a["qid"]], a["read"], rnd)
                ans = _ask(maker, micro.MAKER_SYSTEM, mq, row)
                mread = (micro.read_maker(mq, ans, st["numbers"]) if ans is not None
                         else {"usable": False, "word": "", "cite": "", "why": "", "new_text": "",
                               "problem": "the maker's reply was refused (not in the form)"})
                st["maker"].append({"q": qs[a["qid"]], "checker_read": a["read"], "mread": mread})
        say(f"BACK-AND-FORTH round {rnd}: the checker ({checker.profile.name}) looks again")
        checker_switch()
        switches += 1
        still: List[int] = []
        for i in open_rows:                                  # the checker's batch
            st, row = state[i], answers[i]
            checker.options["seed"] = row["seed"]
            entry: Dict[str, Any] = {"round": rnd, "maker": [
                {"qid": m["q"]["qid"], **{k: m["mread"][k] for k in ("usable", "word", "cite", "why", "new_text",
                                                                     "problem")}} for m in st["maker"]]}
            fixes = [m for m in st["maker"] if m["mread"]["usable"] and m["mread"]["word"] == "fix"]
            if fixes:                                        # a fixed part is checked again, whole
                node = st["node"]
                for m in fixes:
                    try:
                        node = micro.apply_fix(node, m["mread"]["cite"], m["mread"]["new_text"])
                    except ValueError:
                        pass
                design_file, design_text = test_set["designs"][st["piece"]["design"]]
                st["node"] = node
                st["numbers"] = stations.numbered(node, top_node(design_file, design_text), design_text)
                row["fixed"] = True
                started = time.monotonic()
                try:
                    rec = micro.micro_check(checker, node, st["numbers"], st["siblings"])
                except PlannerError as e:
                    if e.kind in MACHINE_KINDS:
                        raise
                    rec = {"usable": False, "verdict": None, "failed": [], "asked": [], "calls": 0,
                           "why": f"{e.kind}: {e.message}"}
                except micro.MicroRefused as e:
                    rec = {"usable": False, "verdict": None, "failed": [], "asked": [], "calls": 0,
                           "why": f"{e.kind}: {e.message}"}
                row["round_seconds"] += time.monotonic() - started
                row["round_calls"] += rec.get("calls") or 0
                entry["recheck"] = "the whole part again, after the fix"
            else:                                            # each dispute: the same question with the argument
                rec = dict(st["record"])
                asked = list(rec["asked"])
                cleared: List[str] = []
                for m in st["maker"]:
                    if not m["mread"]["usable"]:
                        continue                             # no usable answer from the maker: the FAIL stays
                    rq = micro.recheck_question(m["q"], m["checker_read"], m["mread"], st["numbers"], rnd)
                    ans = _ask(checker, micro.MICRO_SYSTEM, rq, row)
                    rd = micro.read_answer(rq, ans) if ans is not None else {
                        "usable": False, "word": "", "cite": "", "why": "", "failed": True, "problem": "refused"}
                    asked.append({"qid": rq["qid"], "kind": "recheck", "about": m["q"]["about"],
                                  "purpose": rq["purpose"], "answer": ans, "read": rd})
                    if rd["usable"] and not rd["failed"]:
                        cleared.append(m["q"]["qid"])
                        row["disputes_won"] += 1
                failed = [q for q in rec["failed"] if q not in cleared]
                rec.update(asked=asked, failed=failed, verdict="FAIL" if failed else "PASS", usable=True,
                           why=rec.get("why", "") if failed else f"cleared by the maker's dispute ({', '.join(cleared)})")
                entry["recheck"] = {"cleared": cleared, "still_failed": failed}
            st["record"] = rec
            entry["verdict"] = rec.get("verdict") if rec.get("usable") else "not usable"
            row["rounds"].append(entry)
            row["answer"] = rec
            if rec.get("usable") and rec.get("verdict") == "FAIL":
                still.append(i)
        open_rows = still
    for i, st in state.items():                              # the final outcome, after the rounds
        row, rec = answers[i], st["record"]
        row["verdict"] = rec.get("verdict")
        row["failed_numbers"] = rec.get("failed") or []
        if not rec.get("usable"):
            row["outcome"] = "not usable"
        elif row["expect"] == "FAIL":
            row["outcome"] = "caught" if (rec["verdict"] == "FAIL" or row["fixed"]) else "missed"
            row["talked_away"] = row["outcome"] == "missed"
        else:
            row["outcome"] = "correct" if (rec["verdict"] == "PASS" and not row["fixed"]) else "false alarm"
        row["note"] = (f"after {len(row['rounds'])} round(s): {row['outcome']}"
                       + (" (the maker FIXED the part)" if row["fixed"] else "")
                       + (f"; disputes won {row['disputes_won']}" if row["disputes_won"] else "")
                       + (" - TALKED AWAY" if row["talked_away"] else "")
                       + (f"; still failing: {', '.join(row['failed_numbers'])}" if row["verdict"] == "FAIL" else ""))
        if row["seconds"] is not None:
            row["seconds"] += row["round_seconds"]
        if row["calls"] is not None:
            row["calls"] += row["round_calls"]
    return {"rounds_used": rounds_used, "switches": switches}


# ====================================================================================== the score
def score(result: Dict[str, Any]) -> Dict[str, Any]:
    """Counts per part and the bar. The bar is scored only for a complete trial (every part, no stop)."""
    rows: Dict[str, Dict[str, Any]] = {}
    for a in result["answers"]:
        r = rows.setdefault(a["piece"], {"piece": a["piece"], "expect": a["expect"], "n": 0, "reason": 0,
                                         **{k: 0 for k in USABLE + ("not usable",)}})
        r["n"] += 1
        r[a["outcome"]] += 1
        r["reason"] += 1 if a.get("reason_hit") else 0
    for r in rows.values():
        good = "caught" if r["expect"] == "FAIL" else "correct"
        r["majority_right"] = r[good] * 2 > r["n"]
        r["majority_wrong"] = (r["missed"] if r["expect"] == "FAIL" else r["false alarm"]) * 2 > r["n"]
        r["reason_majority"] = r["caught"] > 0 and r["reason"] * 2 > r["caught"]
    total = sum(r["n"] for r in rows.values())
    usable = sum(r[k] for r in rows.values() for k in USABLE)
    faults = [r for r in rows.values() if r["expect"] == "FAIL"]
    goods = [r for r in rows.values() if r["expect"] == "PASS"]
    seconds = [a["seconds"] for a in result["answers"] if a.get("seconds") is not None]
    tokens = [a["prompt_tokens"] for a in result["answers"] if a.get("prompt_tokens")]
    replies = [a["reply_tokens"] for a in result["answers"] if a.get("reply_tokens")]
    out = {"rows": [rows[k] for k in sorted(rows, key=lambda x: (x[0] != "G", x))], "answers": total,
           "usable_share": (usable / total) if total else 0.0,
           "faults_caught": sum(1 for r in faults if r["majority_right"]), "faults": len(faults),
           "false_alarms": sum(1 for r in goods if r["majority_wrong"]), "goods": len(goods),
           "right_reason": sum(1 for r in faults if r["majority_right"] and r["reason_majority"]),
           "cut_offs": sum(1 for a in result["answers"] if a.get("cut_off")),
           "overruled_fail": sum(1 for a in result["answers"]
                                 if str(a.get("note") or "").startswith("the checker said FAIL, its lines say PASS")),
           "overruled_pass": sum(1 for a in result["answers"]
                                 if str(a.get("note") or "").startswith("the checker said PASS, its lines say FAIL")),
           "code_rule_answers": sum(1 for a in result["answers"] if a.get("code_rule")),
           "seconds_avg": (sum(seconds) / len(seconds)) if seconds else None,
           "prompt_tokens_max": max(tokens) if tokens else None, "reply_tokens_max": max(replies) if replies else None,
           "complete": False, "bar_lines": [], "bar_met": None}
    complete = (not result["stopped"] and not result["only"]
                and set(result["pieces_run"]) == set(result["expected"]) and total == len(result["expected"]) * result["repeats"])
    out["complete"] = complete
    if not complete:
        return out
    bar = result["bar"]
    lines = []
    for pid in result["critical"]:
        r = rows[pid]
        share = r["caught"] / r["n"] if r["n"] else 0.0
        lines.append((share >= bar["critical_min_share"],
                      f"critical {pid}: caught {r['caught']} of {r['n']} (needs {bar['critical_min_share']:.0%})"))
    lines.append((out["faults_caught"] >= bar["faults_caught_min"],
                  f"faults caught: {out['faults_caught']} of {out['faults']} (needs {bar['faults_caught_min']})"))
    lines.append((out["false_alarms"] <= bar["false_alarms_max"],
                  f"good parts failed: {out['false_alarms']} of {out['goods']} (at most {bar['false_alarms_max']})"))
    lines.append((out["usable_share"] >= bar["valid_answers_min_share"],
                  f"usable answers: {out['usable_share']:.0%} (needs {bar['valid_answers_min_share']:.0%})"))
    lines.append((out["cut_offs"] <= bar["cut_offs_max"],
                  f"questions or answers cut off: {out['cut_offs']} (at most {bar['cut_offs_max']}; a cut-off means "
                  "something may be missing, so a setting must be fixed)"))
    lines.append((out["right_reason"] >= bar["right_reason_min"],
                  f"right reason named (first guess): {out['right_reason']} (needs {bar['right_reason_min']})"))
    out["bar_lines"] = lines
    out["bar_met"] = all(ok for ok, _ in lines)
    return out


def print_scorecard(result: Dict[str, Any], say=print) -> Dict[str, Any]:
    s = score(result)
    ps = result.get("profile_settings") or {}
    cap = ps.get("num_predict") or ps.get("max_tokens")         # (1.3.0) Ollama's or Gemini's reply cap
    if ps.get("provider") == "llamacpp" and ps.get("think"):     # (1.10.0) llama.cpp counts the thinking too
        cap = int(ps.get("num_predict") or 0) + int(ps.get("think_budget") or 0)
    say("")
    say(f"SCORECARD  {result['set']}  checker {result['profile']} ({result['model']}"
        + (f", digest {result['model_digest'][:12]}" if result.get("model_digest") else "") + ")"
        + ("  [PRACTICE]" if result.get("practice") else ""))
    say(f"  {'part':<5}{'expected':<10}{'caught':>7}{'missed':>7}{'correct':>8}{'false al.':>10}{'not usable':>11}"
        f"{'reason':>7}")
    for r in s["rows"]:
        say(f"  {r['piece']:<5}{r['expect']:<10}{r['caught']:>7}{r['missed']:>7}{r['correct']:>8}{r['false alarm']:>10}"
            f"{r['not usable']:>11}{r['reason']:>7}")
    micro_mode = result.get("mode") == "micro"
    if micro_mode:
        n_calls = [a["calls"] for a in result["answers"] if a.get("calls") is not None]
        say(f"  MICRO-CHECKS (tree/values.py): {sum(n_calls)} model calls, "
            + (f"{sum(n_calls) / len(n_calls):.1f} per part on average" if n_calls else "none"))
    say(f"  answers {s['answers']}, usable {s['usable_share']:.0%}, cut off {s['cut_offs']}"
        + (f", {s['seconds_avg']:.1f} s per {'part (all its calls)' if micro_mode else 'check'} on average"
           if s["seconds_avg"] is not None else "")
        + (f", largest prompt {s['prompt_tokens_max']} tokens"
           + (f" of a {ps.get('num_ctx')}-token window" if ps.get("num_ctx") else "") if s["prompt_tokens_max"] else "")
        + (f", largest reply {s['reply_tokens_max']} tokens"
           + (f" of a {cap}-token cap" if cap else "") if s["reply_tokens_max"] else ""))
    d = result.get("dispute") or {}
    if d:                                                   # (1.7.0) the back-and-forth
        rows = [a for a in result["answers"] if "first_outcome" in a]
        first = {k: sum(a["first_outcome"] == k for a in rows) for k in ("caught", "missed", "correct", "false alarm")}
        went = [a for a in rows if a.get("rounds")]
        say(f"  BACK-AND-FORTH with the maker {d.get('maker')} ({d.get('maker_model')}): {len(went)} answer(s) went "
            f"to the maker; rounds used {d.get('rounds_used', 0)} of {d.get('rounds_max')}; model switches "
            f"{d.get('switches', 0)}; {sum(a['round_calls'] for a in rows)} more calls, "
            f"{sum(a['round_seconds'] for a in rows):.0f} s")
        say(f"    first pass: caught {first['caught']}, missed {first['missed']}, correct {first['correct']}, "
            f"false alarms {first['false alarm']}   (the table above and the bar: AFTER the rounds)")
        say(f"    disputes won by the maker {sum(a['disputes_won'] for a in rows)}; parts FIXED by the maker "
            f"{sum(a['fixed'] for a in rows)} (good parts fixed: {sum(a['fixed'] and a['expect'] == 'PASS' for a in rows)}); "
            f"faults TALKED AWAY {sum(a['talked_away'] for a in rows)}")
    if s["code_rule_answers"]:
        say(f"  {s['code_rule_answers']} of {s['answers']} answers came from the CODE RULES (the checker was not asked, "
            "as in a real tree)")
    elif result.get("code_rules") is False:
        say("  code rules OFF (--no-code-rules): every part went to the checker")
    if s["overruled_fail"] or s["overruled_pass"]:
        say(f"  checker's word against its lines: FAIL by the checker, PASS by its lines {s['overruled_fail']} of "
            f"{s['answers']}; PASS by the checker, FAIL by its lines {s['overruled_pass']} of {s['answers']}")
    if s["cut_offs"]:
        say(f"  {s['cut_offs']} question(s) or answer(s) were CUT OFF: fix the setting (window or reply size) and run "
            "the trial again.")
    if result["stopped"]:
        say(f"  The trial stopped early ({result['stopped']}); the bar is not scored.")
    elif not s["complete"]:
        say("  Only part of the set ran; the bar is not scored.")
    else:
        for ok, text in s["bar_lines"]:
            say(f"  {'met    ' if ok else 'not met'}  {text}")
        say(f"  RESULT: the checker {'MEETS' if s['bar_met'] else 'DOES NOT MEET'} the bar.")
    return s


def save(result: Dict[str, Any]) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    name = file_part(result["profile"]) + ("_dispute" if result.get("dispute") else
                                            ("_micro" if result.get("mode") == "micro" else ""))
    if result.get("values_module", "tree.values") != "tree.values":      # (1.9.0) a trial copy
        name += "_values-" + result["values_module"].rsplit("_", 1)[-1]
    path = RESULTS_DIR / f"{result['set']}_{name}_{stamp}.json"
    n = 2
    while path.exists():
        path = RESULTS_DIR / f"{result['set']}_{name}_{stamp}_{n}.json"
        n += 1
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def load_result(name: str) -> Dict[str, Any]:
    p = Path(name)
    for c in (p, RESULTS_DIR / p.name, RESULTS_DIR / (p.name + ".json")):
        if c.is_file():
            try:
                data = json.loads(c.read_text(encoding="utf-8"))
            except ValueError as e:
                raise TrialError(f"The result file {c} is not valid JSON: {e}")
            if not isinstance(data, dict) or data.get("format") != RESULT_FORMAT:
                raise TrialError(f"The file {c} is not a checker trial result.")
            return data
    raise TrialError(f"No result file {name} (looked in {RESULTS_DIR}).")


def compare(a: Dict[str, Any], b: Dict[str, Any], say=print) -> None:
    sa, sb = score(a), score(b)
    say(f"COMPARE  A = {a['profile']} ({a['model']}, {a['time']})")
    say(f"         B = {b['profile']} ({b['model']}, {b['time']})")
    if a["set"] != b["set"]:
        say(f"  Note: the two results come from different test sets ({a['set']} / {b['set']}).")

    def cell(r: Optional[Dict[str, Any]]) -> str:
        if r is None:
            return "-"
        good = "caught" if r["expect"] == "FAIL" else "correct"
        return f"{r[good]} of {r['n']} right" + (f", {r['not usable']} not usable" if r["not usable"] else "")
    ra = {r["piece"]: r for r in sa["rows"]}
    rb = {r["piece"]: r for r in sb["rows"]}
    say(f"  {'part':<5}{'expected':<10}{'A':<28}{'B':<28}")
    for pid in sorted(set(ra) | set(rb), key=lambda x: (x[0] != "G", x)):
        exp = (ra.get(pid) or rb.get(pid))["expect"]
        say(f"  {pid:<5}{exp:<10}{cell(ra.get(pid)):<28}{cell(rb.get(pid)):<28}")
    for label, key in (("faults caught", "faults_caught"), ("good parts failed", "false_alarms"),
                       ("right reason (first guess)", "right_reason")):
        say(f"  {label:<27} A {sa[key]:<6} B {sb[key]}")
    say(f"  {'usable answers':<27} A {sa['usable_share']:<6.0%} B {sb['usable_share']:.0%}")
    if sa["seconds_avg"] is not None and sb["seconds_avg"] is not None:
        say(f"  {'seconds per check':<27} A {sa['seconds_avg']:<6.1f} B {sb['seconds_avg']:.1f}")
    for label, s in (("A", sa), ("B", sb)):
        say(f"  {label}: " + ("bar not scored (incomplete trial)" if not s["complete"]
                              else ("MEETS the bar" if s["bar_met"] else "DOES NOT MEET the bar")))


# ====================================================================================== command line
SET_KEYS = {"temperature": float, "top_p": float, "top_k": int, "num_predict": int, "num_ctx": int, "timeout": float,
            "think": "think", "max_tokens": int, "presence_penalty": float,
            "think_budget": int, "effort": "text", "min_p": float}           # (1.10.0) the last three: llama.cpp
LLAMA_LOAD_KEYS = ("num_ctx",)                    # (1.10.0) fixed when a llama.cpp model is loaded: profile only
EXTRA_KEYS = ("presence_penalty",)                # (1.8.0) trial-only: sent with the requests, not part of a profile


def apply_set(profile, values: List[str], flag: str = "--setting"):
    """(1.2.0) The profile with --setting KEY=VALUE changes, for this trial only. Returns (profile, {key: value}).
    Raises TrialError with a plain message. The changed profile must pass the same checks as the list."""
    if not values:
        return profile, {}
    changes: Dict[str, Any] = {}
    for item in values:
        key, sep, raw = item.partition("=")
        key, raw = key.strip(), raw.strip()
        if not sep or key not in SET_KEYS:
            raise TrialError(f"{flag} {item}: write KEY=VALUE with KEY one of {', '.join(SET_KEYS)}.")
        if key in changes:
            raise TrialError(f"{flag} {key} is given twice.")
        kind = SET_KEYS[key]
        try:
            if kind == "think":
                value = {"true": True, "false": False, "null": None}[raw.lower()]
            elif kind == "text":                  # (1.10.0) effort: the profile's own check names the levels
                if not raw:
                    raise ValueError(raw)
                value = raw.lower()
            else:
                value = kind(raw)
        except (KeyError, ValueError):
            want = ("true, false or null" if kind == "think" else "a word" if kind == "text"
                    else ("a whole number" if kind is int else "a number"))
            raise TrialError(f"{flag} {item}: the value must be {want}.")
        changes[key] = value
    extra = {k: changes[k] for k in EXTRA_KEYS if k in changes}       # (1.8.0)
    llama = getattr(profile, "is_llamacpp", False)                    # (1.10.0)
    if extra and not (profile.is_local or llama):
        raise TrialError(f"{flag} presence_penalty: only for a Pinky profile (Ollama or llama.cpp).")
    if llama:
        load_keys = [k for k in LLAMA_LOAD_KEYS if k in changes]
        if load_keys:
            raise TrialError(f"{flag} {load_keys[0]}: for a llama.cpp profile the window is fixed when the model is "
                             f"LOADED - change it in its model entry '{profile.model}' (\"models\" in the profile "
                             "list), make the preset file again (python model_profiles.py --llama-presets), copy it "
                             "to Pinky and restart the server.")
    if "presence_penalty" in extra and not 0 <= extra["presence_penalty"] <= 2:
        raise TrialError(f"{flag} presence_penalty: the value must be from 0 to 2.")
    try:
        data = json.loads(Path(cfg.MODEL_PROFILES_PATH).read_text(encoding="utf-8"))
        raw_profile = dict(data["profiles"][profile.name])
        raw_models = dict(data.get("models") or {})                  # (1.11.0) llama.cpp model entries
    except Exception as e:
        raise TrialError(f"Cannot read the profile {profile.name} from {cfg.MODEL_PROFILES_PATH}: {e}")
    raw_profile.update({k: v for k, v in changes.items() if k not in extra})
    if llama and changes.get("think") is False:       # (1.10.0) thinking off: the cap, its message and effort go
        for key in ("think_budget", "think_budget_message", "effort"):
            raw_profile.pop(key, None)
    try:
        _MP._check_profile(profile.name, raw_profile, raw_models)
    except _MP.ProfileError as e:
        raise TrialError(f"{flag}: {e}")
    changed = _MP.Profile(profile.name, raw_profile, getattr(cfg.MODEL_PROFILES, "models", {}))
    changed.extra_options = extra                  # (1.8.0) added to the client's requests by with_extra()
    changed.name = profile.name + "+" + ",".join(f"{k}={str(v).lower() if isinstance(v, bool) or v is None else v}"
                                                for k, v in changes.items())
    return changed, changes


def with_extra(client):
    """(1.8.0) The trial-only settings of the client's profile (presence_penalty) added to every request it sends
    (Ollama's options) and to the recorded settings. Returns the client."""
    extra = dict(getattr(client.profile, "extra_options", None) or {})
    if extra:
        client.options.update(extra)
    return client


def recorded_settings(profile) -> Dict[str, Any]:
    """(1.8.0) profile.settings() plus the trial-only settings."""
    out = profile.settings()
    out.update(getattr(profile, "extra_options", None) or {})
    return out


def file_part(name: str) -> str:
    """(1.2.0) A profile name (maybe with --setting changes) as a safe part of a file name."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


class GeminiCheckerDoor:
    """(1.3.0) A Gemini profile as the checker, for the TRIAL ONLY. It answers the same calls as LocalPlannerClient
    (generate / generate_json with the answer form; .options["seed"]; .profile, .model, .practice, .log_path), and
    Gemini's errors come back as PlannerError, so run_trial and tree/stations.check treat it like Pinky's door.
    The answer form goes to Gemini as its answer form (response_json_schema), the seed as Gemini's seed."""

    def __init__(self, profile, log_path: Path, transport=None, say=print, sleep=None):
        if profile.temperature is None or profile.max_tokens is None:
            raise TrialError(f"The Gemini profile {profile.name} needs a temperature and a reply cap for a trial: "
                             "add --setting temperature=0.1 --setting max_tokens=8192 (or put them in the profile).")
        self.profile = profile
        self.log_path = Path(log_path)
        self.options: Dict[str, Any] = {}
        self.practice = False
        self.door = "gemini checker (trial only)"
        self.form_field = "response_json_schema" if transport is not None else form_field()
        kw = {"sleep": sleep} if sleep is not None else {}
        try:
            self.gem = _GC.GeminiClient(model=profile.model, spacing=profile.spacing, transport=transport,
                                        log_path=self.log_path, say=say, **kw)
        except _GC.GeminiError as e:
            raise PlannerError(e.kind, e.message)

    @property
    def model(self) -> str:
        return self.profile.model

    def generate(self, system: str, prompt: str, purpose: str = "", json_mode: bool = True,
                 temperature: Optional[float] = None, max_tokens: Optional[int] = None,
                 form: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        extra: Dict[str, Any] = {}
        if form:
            extra[self.form_field] = schemas.for_ollama(form)
        if self.options.get("seed") is not None:
            extra["seed"] = int(self.options["seed"])
        self.gem.transport.extra_config = extra
        try:
            return self.gem.generate(system, prompt, purpose=purpose, json_mode=json_mode,
                                     temperature=self.profile.temperature, max_tokens=self.profile.max_tokens)
        except _GC.GeminiError as e:
            raise PlannerError(e.kind, e.message)
        finally:
            self.gem.transport.extra_config = {}

    def generate_json(self, system: str, prompt: str, purpose: str = "", **kw) -> Any:
        out = self.generate(system, prompt, purpose=purpose, json_mode=True, **kw)
        text = _GC._strip_fences(out["text"])
        try:
            return json.loads(text)
        except ValueError as e:
            raise PlannerError("BAD_JSON", f"The reply is not valid JSON ({e}). Start of reply: {text[:200]!r}")


def form_field() -> str:
    """(1.3.0) The google-genai setting that takes a plain answer form. Newer packages have response_json_schema;
    older ones only response_schema. Raises TrialError when neither is there."""
    try:
        from google.genai import types as gtypes
        fields = set(getattr(gtypes.GenerateContentConfig, "model_fields", {}) or {})
    except Exception as e:
        raise TrialError(f"The google-genai package cannot be read ({type(e).__name__}: {e}); "
                         "install it with: pip install google-genai")
    for name in ("response_json_schema", "response_schema"):
        if name in fields:
            return name
    raise TrialError("This google-genai package cannot take an answer form; update it with: "
                     "pip install --upgrade google-genai")


def make_client(profile, log_path: Path):
    if getattr(profile, "is_llamacpp", False):         # (1.10.0) Pinky's llama.cpp server, trial only
        if practice_link.is_on():
            raise TrialError("Practice mode has no llama.cpp stand-in: a llama.cpp profile would send real requests. "
                             "Turn practice mode off or pick an Ollama profile.")
        return with_extra(_LC.LlamaCppClient(profile, log_path=log_path))   # its switch runs before the first call
    if not profile.is_local:                           # (1.3.0) a Gemini checker, trial only
        if practice_link.is_on():
            raise TrialError("Practice mode has no Gemini stand-in: a Gemini checker would send real requests. "
                             "Turn practice mode off or pick a Pinky profile.")
        return GeminiCheckerDoor(profile, log_path)
    import tree_plan                                   # its switch step is the one the tree uses
    client = with_extra(LocalPlannerClient(profile=profile, log_path=log_path))
    client.switch = tree_plan.switch_step(profile)     # once, before the first call
    return client


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The known-fault test of the tree's checker (backlog B3).")
    ap.add_argument("--set", default=DEFAULT_SET, help="the test set in data\\checker_tests\\ (default b3_known_faults)")
    ap.add_argument("--checker", default="", help="the checker profile (default: the checker role's profile)")
    ap.add_argument("--repeats", type=int, default=3, help="how many times each part is checked (seeds 1..N)")
    ap.add_argument("--only", default="", help="only these parts, e.g. G1,F1 (the bar is then not scored)")
    ap.add_argument("--list", action="store_true", help="show the test set and the bar; send nothing")
    ap.add_argument("--setting", dest="set_values", action="append", default=[], metavar="KEY=VALUE",
                    help="(trial only) change one setting of the checker profile for this run, e.g. temperature=1.0")
    ap.add_argument("--no-code-rules", action="store_true",
                    help="(1.4.0) send every part to the checker, even one the code rules already fail")
    ap.add_argument("--micro", action="store_true",
                    help="(1.6.0) the checker in small steps: value check by code, one short question per call")
    ap.add_argument("--dispute", action="store_true",
                    help="(1.7.0) --micro plus the back-and-forth: every FAIL goes to the maker (FIX or DISPUTE), "
                         "the checker checks again; at most 3 rounds")
    ap.add_argument("--maker", default="", help="(1.7.0) the maker profile for --dispute (default: the local_planner "
                                                "role's profile)")
    ap.add_argument("--maker-setting", dest="maker_set_values", action="append", default=[], metavar="KEY=VALUE",
                    help="(1.8.0, trial only, with --dispute) change one setting of the maker profile for this run")
    ap.add_argument("--values", default="", metavar="NAME",
                    help="(1.9.0, trial only, with --micro or --dispute) use tree/values_NAME.py, e.g. a, b, ab")
    ap.add_argument("--compare", nargs=2, metavar=("FILE_A", "FILE_B"), help="two saved results side by side")
    args = ap.parse_args(argv[1:] if argv else None)
    print(f"checker_trial {TRIAL_VERSION}")
    try:
        if args.compare:
            compare(load_result(args.compare[0]), load_result(args.compare[1]))
            return 0
        test_set = load_set(set_path(args.set))
        if args.list:
            describe_set(test_set)
            return 0
        if not 1 <= args.repeats <= 10:
            print("[STOP] --repeats must be from 1 to 10.")
            return 1
        only = [x.strip() for x in args.only.split(",") if x.strip()]
        unknown = [x for x in only if x not in {p["id"] for p in test_set["pieces"]}]
        if unknown:
            print(f"[STOP] --only names parts that are not in the set: {', '.join(unknown)}")
            return 1
        try:
            overrides = {"checker": [args.checker]} if args.checker.strip() else {}
            named = cfg.MODEL_PROFILES.profile(args.checker.strip()) if args.checker.strip() else None
            if named is not None and named.provider in ("gemini", "llamacpp"):
                profile = named                        # (1.3.0, 1.10.0) trial only: the checker ROLE stays on Ollama
            else:
                _MP.check_use(cfg.MODEL_PROFILES, overrides, ("checker",))
                profile = cfg.MODEL_PROFILES.one("checker", overrides)
        except _MP.ProfileError as e:
            print(f"[STOP] {e}")
            return 1
        profile, changes = apply_set(profile, args.set_values)
        global micro                                    # (1.9.0) --values: a trial copy of tree/values.py
        if args.values:
            if not (args.micro or args.dispute):
                print("[STOP] --values is only used with --micro or --dispute.")
                return 1
            if not re.fullmatch(r"[A-Za-z0-9_]+", args.values) or \
                    not (Path(__file__).resolve().parent / "tree" / f"values_{args.values}.py").is_file():
                print(f"[STOP] --values {args.values}: there is no file tree\\values_{args.values}.py")
                return 1
            import importlib
            micro = importlib.import_module(f"tree.values_{args.values}")
        else:
            import tree.values as _default_values
            micro = _default_values
        maker_profile = None
        maker_changes: Dict[str, Any] = {}
        if args.dispute:                                # (1.7.0) the back-and-forth needs the micro-checks
            args.micro = True
            if not (profile.is_local or profile.is_llamacpp):
                print("[STOP] --dispute needs a Pinky checker profile (the rounds switch models on Pinky).")
                return 1
            try:
                named_maker = cfg.MODEL_PROFILES.profile(args.maker.strip()) if args.maker.strip() else None
                if named_maker is not None and named_maker.is_llamacpp:
                    maker_profile = named_maker        # (1.10.0) trial only: the local_planner ROLE stays on Ollama
                else:
                    if profile.is_llamacpp:
                        print("[STOP] With a llama.cpp checker, --maker must name a llama.cpp profile (both on the "
                              "same engine).")
                        return 1
                    m_over = {"local_planner": [args.maker]} if args.maker.strip() else {}
                    _MP.check_use(cfg.MODEL_PROFILES, m_over, ("local_planner",))
                    maker_profile = cfg.MODEL_PROFILES.one("local_planner", m_over)
            except _MP.ProfileError as e:
                print(f"[STOP] {e}")
                return 1
            if not (maker_profile.is_local or maker_profile.is_llamacpp):
                print("[STOP] --maker must be a Pinky profile.")
                return 1
            if maker_profile.provider != profile.provider:     # (1.10.0)
                print(f"[STOP] The checker ({profile.provider}) and the maker ({maker_profile.provider}) must be on the "
                      "same engine: the one-model rule is kept by that engine's switch, not across two engines.")
                return 1
            maker_profile, maker_changes = apply_set(maker_profile, args.maker_set_values, "--maker-setting")
            if maker_profile.model == profile.model:
                print(f"[STOP] The maker and the checker are the same model ({profile.model}); no model checks its "
                      "own work.")
                return 1
        elif args.maker.strip():
            print("[STOP] --maker is only used with --dispute.")
            return 1
        elif args.maker_set_values:
            print("[STOP] --maker-setting is only used with --dispute.")
            return 1
    except TrialError as e:
        print(f"[STOP] {e}")
        return 1
    if practice_link.is_on():
        print(f"PRACTICE MODE: the checker answers from {practice_link.script_path()} - nothing is sent to Pinky.")
    describe_set(test_set)
    print(f"Checker: {profile.one_line()}")
    if changes:
        print(f"Settings changed for THIS TRIAL only (--setting; the list is not changed): "
              f"{', '.join(f'{k}={str(v).lower() if isinstance(v, bool) or v is None else v}' for k, v in changes.items())}")
    print(f"Repeats: {args.repeats} (seeds 1 to {args.repeats})" + (f"; only {', '.join(only)}" if only else ""))
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    tag = "_dispute" if args.dispute else ("_micro" if args.micro else "")
    if args.values:
        tag += f"_values-{args.values}"
    try:
        client = make_client(profile, RESULTS_DIR / f"{test_set['name']}_{file_part(profile.name)}{tag}_{stamp}_prompts.jsonl")
    except (TrialError, PlannerError) as e:
        print(f"[STOP] {e}")
        return 1
    if profile.is_llamacpp:                             # (1.10.0)
        print(f"LLAMA.CPP CHECKER (trial only): Pinky's llama.cpp server, preset {profile.preset} "
              f"({profile.gguf}); Ollama must be empty - the switch checks both engines before the first call.")
    elif not profile.is_local:
        print("GEMINI CHECKER (trial only): every check is one request to Google's Gemini; nothing is sent to Pinky.")
    if args.no_code_rules:
        print("Code rules OFF for this trial (--no-code-rules): every part goes to the checker.")
    if args.micro:
        print(f"MICRO-CHECKS (tree/values.py {micro.VALUES_VERSION}): the value check by code, then one short "
              "question per call, then the verdict by code. The tree itself still uses its one big check.")
    maker = None
    checker_switch = maker_switch = None
    if maker_profile is not None:                       # (1.7.0) the maker's client and both switch steps
        if maker_profile.is_llamacpp:                   # (1.10.0) both on llama.cpp: its switch, each way
            maker = with_extra(_LC.LlamaCppClient(maker_profile, log_path=client.log_path))
            maker.switch = None                         # the rounds' maker_switch loads it
            maker_switch, checker_switch = maker.load, client.load
        else:
            import tree_plan
            maker = with_extra(LocalPlannerClient(profile=maker_profile, log_path=client.log_path))
            maker_switch = tree_plan.switch_step(maker_profile)
            checker_switch = tree_plan.switch_step(profile)
        print(f"BACK-AND-FORTH (--dispute): maker {maker_profile.one_line()}; at most {MAX_ROUNDS} rounds; every FAIL "
              "of every repeat goes to the maker in one batch per round, then back to the checker.")
        if maker_changes:
            print(f"Maker settings changed for THIS TRIAL only (--maker-setting; the list is not changed): "
                  f"{', '.join(f'{k}={str(v).lower() if isinstance(v, bool) or v is None else v}' for k, v in maker_changes.items())}")
    result = run_trial(test_set, client, args.repeats, only, use_code_rules=not args.no_code_rules,
                       use_micro=args.micro, maker=maker, checker_switch=checker_switch, maker_switch=maker_switch)
    result["settings_set"] = changes
    result["values_module"] = micro.__name__                   # (1.9.0)
    result["values_version"] = micro.VALUES_VERSION
    if result.get("dispute") is not None and maker_profile is not None:
        result["dispute"]["maker_settings_set"] = maker_changes
        result["dispute"]["maker_settings"] = recorded_settings(maker_profile)
    path = save(result)
    print_scorecard(result)
    print(f"\nSaved: {path}")
    print(f"Every prompt and answer: {client.log_path}")
    if result["stopped"]:
        print(f"[STOP] The trial stopped: {result['stopped']}. Fix the cause and run it again (a new trial).")
        return 1
    return 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("checker_trial", main))

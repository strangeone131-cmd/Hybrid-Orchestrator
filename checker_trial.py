r"""checker_trial.py - the KNOWN-FAULT TEST of the tree's checker (backlog B3; roadmap.md sections 38 item 4, 39.6).

VERSION 1.5.0  (2026-12-05, CR 75; 1.4.0 CR 61; 1.3.0 CR 60; 1.2.0 CR 59; 1.1.0 CR 58; 1.0.0 CR 56)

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
    python checker_trial.py --compare FILE_A FILE_B        two saved results side by side (file names from
                                                           data\checker_tests\results\, or full paths)
A trial that ran to its end exits 0 whether or not the checker met the bar: missing the bar is a RESULT, not a
program fault. A machine problem (Pinky away, a failed model switch) STOPS the trial; what was done is saved.

CHANGELOG
---------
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
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg                         # noqa: E402
import model_profiles as _MP                           # noqa: E402
from engine import practice_link, schemas              # noqa: E402
from local_planner_client import LocalPlannerClient, PlannerError   # noqa: E402
import gemini_client as _GC                            # noqa: E402
from tree import stations                              # noqa: E402
from tree.inspection import escaped_text               # noqa: E402
from tree.planner import MACHINE_KINDS, design_title   # noqa: E402

TRIAL_VERSION = "1.5.0"
SET_FORMAT = "orchestrator checker test 1"
RESULT_FORMAT = "orchestrator checker trial result 1"
TESTS_DIR = cfg.WORKSPACE_ROOT / "checker_tests"
RESULTS_DIR = TESTS_DIR / "results"
DEFAULT_SET = "b3_known_faults"
BAR_KEYS = ("critical_min_share", "faults_caught_min", "false_alarms_max", "valid_answers_min_share",
            "cut_offs_max", "right_reason_min")
CUT_KINDS = ("TRUNCATED", "CONTEXT_FULL", "PROMPT_TOO_LARGE")   # the question or the answer was cut off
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
    """The checker model's digest from Ollama's list (which build was tested). '' when not known (and for Gemini)."""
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


def run_trial(test_set: Dict[str, Any], client: LocalPlannerClient, repeats: int, only: Optional[List[str]] = None,
              say=print, use_code_rules: bool = True) -> Dict[str, Any]:
    """Every part x every seed, through the tree's real check call. Returns the result record (also when a machine
    problem stopped it: then 'stopped' holds the message)."""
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
                   "reply_tokens": None, "code_rule": False, "failed_numbers": []}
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
            try:
                verdict = stations.check(client, full_node(p["node"]), top_node(design_file, design_text),
                                         design_text=design_text, siblings=siblings(test_set, p))
                row["answer"] = verdict
                judged = stations.read_check(verdict, full_node(p["node"]), numbers) if isinstance(verdict, dict) else {}
                row["verdict"] = judged.get("verdict")
                row["failed_numbers"] = judged.get("not_ok_ids") or []
                row["outcome"], row["note"] = judge(p, verdict, numbers)
                row["reason_hit"] = row["outcome"] == "caught" and reason_hit(p, verdict)
            except stations.StationRefused as e:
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
            row["seconds"] = last.get("seconds")
            row["prompt_tokens"] = last.get("prompt_tokens")
            row["reply_tokens"] = last.get("output_tokens")
            answers.append(row)
            shown = row["verdict"] or "-"
            extra = f"; {row['note']}" if row["note"] else ""
            say(f"  {p['id']:<4} seed {seed}: the lines say {shown} -> {row['outcome']}"
                + (f" (not ok: {', '.join(row['failed_numbers'])})" if row["failed_numbers"] else "")
                + (" (reason named)" if row["reason_hit"] else "")
                + (" - CUT OFF: a setting must be fixed" if row["cut_off"] else "")
                + (f"; {row['seconds']:.0f} s, {row['prompt_tokens']} prompt tokens" if row["seconds"] is not None else "")
                + extra)
        if stopped:
            break
    client.generate = real_generate
    return {"format": RESULT_FORMAT, "trial_version": TRIAL_VERSION, "set": test_set["name"],
            "time": datetime.datetime.now().isoformat(timespec="seconds"), "practice": client.practice,
            "profile": client.profile.name, "profile_settings": client.profile.settings(), "model": client.model,
            "model_digest": digest, "code_rules": use_code_rules, "repeats": repeats, "only": only or [], "pieces_run": [p["id"] for p in pieces],
            "bar": test_set["bar"], "stopped": stopped, "answers": answers,
            "expected": {p["id"]: p["expect"] for p in test_set["pieces"]},
            "critical": [p["id"] for p in test_set["pieces"] if p.get("critical")]}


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
    say("")
    say(f"SCORECARD  {result['set']}  checker {result['profile']} ({result['model']}"
        + (f", digest {result['model_digest'][:12]}" if result.get("model_digest") else "") + ")"
        + ("  [PRACTICE]" if result.get("practice") else ""))
    say(f"  {'part':<5}{'expected':<10}{'caught':>7}{'missed':>7}{'correct':>8}{'false al.':>10}{'not usable':>11}"
        f"{'reason':>7}")
    for r in s["rows"]:
        say(f"  {r['piece']:<5}{r['expect']:<10}{r['caught']:>7}{r['missed']:>7}{r['correct']:>8}{r['false alarm']:>10}"
            f"{r['not usable']:>11}{r['reason']:>7}")
    say(f"  answers {s['answers']}, usable {s['usable_share']:.0%}, cut off {s['cut_offs']}"
        + (f", {s['seconds_avg']:.1f} s per check on average" if s["seconds_avg"] is not None else "")
        + (f", largest prompt {s['prompt_tokens_max']} tokens"
           + (f" of a {ps.get('num_ctx')}-token window" if ps.get("num_ctx") else "") if s["prompt_tokens_max"] else "")
        + (f", largest reply {s['reply_tokens_max']} tokens"
           + (f" of a {cap}-token cap" if cap else "") if s["reply_tokens_max"] else ""))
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
    name = file_part(result["profile"])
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
            "think": "think", "max_tokens": int}


def apply_set(profile, values: List[str]):
    """(1.2.0) The profile with --setting KEY=VALUE changes, for this trial only. Returns (profile, {key: value}).
    Raises TrialError with a plain message. The changed profile must pass the same checks as the list."""
    if not values:
        return profile, {}
    changes: Dict[str, Any] = {}
    for item in values:
        key, sep, raw = item.partition("=")
        key, raw = key.strip(), raw.strip()
        if not sep or key not in SET_KEYS:
            raise TrialError(f"--setting {item}: write KEY=VALUE with KEY one of {', '.join(SET_KEYS)}.")
        if key in changes:
            raise TrialError(f"--setting {key} is given twice.")
        kind = SET_KEYS[key]
        try:
            if kind == "think":
                value = {"true": True, "false": False, "null": None}[raw.lower()]
            else:
                value = kind(raw)
        except (KeyError, ValueError):
            want = "true, false or null" if kind == "think" else ("a whole number" if kind is int else "a number")
            raise TrialError(f"--setting {item}: the value must be {want}.")
        changes[key] = value
    try:
        data = json.loads(Path(cfg.MODEL_PROFILES_PATH).read_text(encoding="utf-8"))
        raw_profile = dict(data["profiles"][profile.name])
    except Exception as e:
        raise TrialError(f"Cannot read the profile {profile.name} from {cfg.MODEL_PROFILES_PATH}: {e}")
    raw_profile.update(changes)
    try:
        _MP._check_profile(profile.name, raw_profile)
    except _MP.ProfileError as e:
        raise TrialError(f"--setting: {e}")
    changed = _MP.Profile(profile.name, raw_profile)
    changed.name = profile.name + "+" + ",".join(f"{k}={str(v).lower() if isinstance(v, bool) or v is None else v}"
                                                for k, v in changes.items())
    return changed, changes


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
    if not profile.is_local:                           # (1.3.0) a Gemini checker, trial only
        if practice_link.is_on():
            raise TrialError("Practice mode has no Gemini stand-in: a Gemini checker would send real requests. "
                             "Turn practice mode off or pick a Pinky profile.")
        return GeminiCheckerDoor(profile, log_path)
    import tree_plan                                   # its switch step is the one the tree uses
    client = LocalPlannerClient(profile=profile, log_path=log_path)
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
            if named is not None and named.provider == "gemini":
                profile = named                        # (1.3.0) trial only: the checker ROLE stays on Pinky
            else:
                _MP.check_use(cfg.MODEL_PROFILES, overrides, ("checker",))
                profile = cfg.MODEL_PROFILES.one("checker", overrides)
        except _MP.ProfileError as e:
            print(f"[STOP] {e}")
            return 1
        profile, changes = apply_set(profile, args.set_values)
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
    try:
        client = make_client(profile, RESULTS_DIR / f"{test_set['name']}_{file_part(profile.name)}_{stamp}_prompts.jsonl")
    except (TrialError, PlannerError) as e:
        print(f"[STOP] {e}")
        return 1
    if not profile.is_local:
        print("GEMINI CHECKER (trial only): every check is one request to Google's Gemini; nothing is sent to Pinky.")
    if args.no_code_rules:
        print("Code rules OFF for this trial (--no-code-rules): every part goes to the checker.")
    result = run_trial(test_set, client, args.repeats, only, use_code_rules=not args.no_code_rules)
    result["settings_set"] = changes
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

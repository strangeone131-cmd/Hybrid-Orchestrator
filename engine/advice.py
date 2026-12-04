r"""engine/advice.py - part of the run engine (run_engine.py): advice between rounds (Gemini, or the manual relay) and the engine's advice steps.

VERSION 1.1.0  (model profiles, CR 53; 1.0.1 model texts harness -> orchestrator, CR 50; 1.0.0 2026-11-28: split out of run_engine.py 1.6.0 word for word; no behaviour change)

CHANGELOG
---------
1.1.0  2026-12-04  MODEL PROFILES (CR 53, backlog A2). GeminiAdvisor takes a PROFILE (default: the advisor role's profile
                   in data\model_profiles.json): its model, temperature and reply size come from the profile (were
                   gemini-3.5-flash-lite, 0.2 and 2048 written here; the default profile has the same values).
                   The advice request names the coder from the coder profile's label (the engine passes the profile
                   of the run); it said "Qwen 2.5 Coder 14B", out of date since 2026-11-28. Text the advisor reads.
1.0.1  2026-12-03  CR 50 (rename harness -> orchestrator, texts the models read):
                   the advice retry tells Gemini "REFUSED BY THE ORCHESTRATOR" (was "... THE HARNESS"); the manual
                   advisor is shown as "manual relay (advice pasted by hand, milestone 4)" (was "claude-stand-in ...").
                   No change in what the program does; the models read one word differently.
1.0.0  2026-11-28  split out (see the VERSION line).
"""

import re
import sys
import json
import time
import shutil
import hashlib
import datetime
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import conductor_config as cfg
from engine.basics import _say, _now_stamp
from engine.feedback import tidy_feedback, feedback_for_next, kind_of, _feedback_of

ADVICE_REPLY_NAME = "advice_reply.txt"

ADVICE_MAX_CHARS = 4000

_ADVICE_MARK = re.compile(r"ADVICE_FOR_ROUND=(\d+);GUIDANCE_ID=(\d+)")

def same_advice(a: str, b: str) -> bool:
    """True when two pieces of advice are the same apart from spacing and capitals."""
    norm = lambda t: " ".join((t or "").split()).lower()
    return bool(a) and bool(b) and norm(a) == norm(b)

class ManualAdvisor:
    """Writes the advice request to a file and waits for tools\\advice_reply.txt to be written."""

    name = "manual relay (advice pasted by hand, milestone 4)"

    def __init__(self, folder: Path, ask: Callable[[str], str] = input):
        self.folder = Path(folder)
        self.ask = ask

    def get_advice(self, step: Dict[str, Any], finished_round: int, request_text: str,
                   refuse: Tuple[str, ...] = ()) -> Optional[str]:
        """Returns the advice text, or None if the user chose to stop. Text equal to anything in 'refuse'
        (the advice already in use) is not accepted."""
        self.folder.mkdir(parents=True, exist_ok=True)
        req_file = self.folder / f"advice_request_step{step['step_id']}_round{finished_round}.txt"
        reply_file = self.folder / ADVICE_REPLY_NAME
        req_file.write_text(request_text, encoding="utf-8")
        written_at = time.time()
        # A reply file left over from earlier must not be taken as the answer.
        if reply_file.exists():
            reply_file.replace(self.folder / f"advice_reply_unused_{_now_stamp()}.txt")

        _say("")
        _say("=" * 70)
        _say(f"  ADVICE NEEDED  (step {step['step_id']} '{step['step_name']}', round {finished_round} used up)")
        _say("=" * 70)
        _say(f"  Request written to : {req_file}")
        _say(f"  Put the advice in  : {reply_file}")
        _say("  Then press Enter here.   (Type S and press Enter to stop instead.)")
        while True:
            try:
                answer = self.ask("> ").strip().upper()
            except (EOFError, KeyboardInterrupt):
                return None
            if answer == "S":
                return None
            if not reply_file.exists():
                _say(f"  {ADVICE_REPLY_NAME} is not there yet. Press Enter when it is, or S to stop.")
                continue
            if reply_file.stat().st_mtime < written_at - 1:
                _say(f"  {ADVICE_REPLY_NAME} is older than this request. Write the new advice, then press Enter.")
                continue
            text = reply_file.read_text(encoding="utf-8", errors="replace").strip()
            if not text:
                _say(f"  {ADVICE_REPLY_NAME} is empty. Write the advice, then press Enter.")
                continue
            if "```" in text:
                _say("  The advice contains a code block. Advice must be words only (no code). Fix it, then press Enter.")
                continue
            if len(text) > ADVICE_MAX_CHARS:
                _say(f"  The advice is {len(text)} characters; the limit is {ADVICE_MAX_CHARS}. Shorten it, then press Enter.")
                continue
            if any(same_advice(text, old) for old in refuse):
                _say("  This is the SAME advice as the round before, so it cannot help. Write new advice, then press Enter.")
                continue
            used = self.folder / f"advice_reply_step{step['step_id']}_round{finished_round}.txt"
            if used.exists():
                used = self.folder / f"advice_reply_step{step['step_id']}_round{finished_round}_{_now_stamp()}.txt"
            reply_file.replace(used)
            _say(f"  Advice accepted ({len(text)} characters). Saved as {used.name}.")
            return text

ADVICE_SYSTEM = """You are a senior C# reviewer. A small local code model keeps failing to write one class. You
give it ADVICE IN PLAIN WORDS: the likely cause and what to change. You never write code.

Reply with ONE JSON object and nothing else:
{"cause": "one sentence: the most likely reason the tries failed",
 "advice": ["short instruction 1", "short instruction 2"]}

RULES
- 1 to 10 advice lines, each one short sentence that names the member, the condition, the value or the check to
  change (e.g. "IsFinished must return true when linesShown equals 10, not only when it is greater than 10").
- NO CODE of any kind: no code blocks, no statements, no lines ending with ';', no braces, no declarations.
  Member names such as IsFinished or GetLineText(int) inside a sentence are fine.
- Base the advice on the specification, the test cases, the last code and the exact error given. If earlier advice
  is listed, it did not fix the problem: say something different and more specific.
"""

ADVICE_MAX_LINES = 10

_CODE_LINE = re.compile(
    r"(;\s*$)|[{}]|=>|^\s*(public|private|protected|internal|static|using|namespace|class|var|int|string|bool|"
    r"void|return\s+[^a-z])\b|^\s*(if|for|foreach|while|switch)\s*\(")

def advice_from_reply(data: Any, refuse: Tuple[str, ...] = ()) -> Tuple[str, List[str]]:
    """Gemini's JSON reply -> (advice text, problems). The text is what the next tries receive."""
    if not isinstance(data, dict):
        return "", ["the reply must be one JSON object with 'cause' and 'advice'."]
    cause = str(data.get("cause") or "").strip()
    items = data.get("advice")
    problems: List[str] = []
    if not cause:
        problems.append("'cause' is empty: say in one sentence why the tries failed.")
    if not isinstance(items, list) or not [x for x in items if str(x).strip()]:
        problems.append("'advice' must be a list of 1 to 10 short instructions.")
        items = []
    lines = [str(x).strip() for x in items if str(x).strip()]
    if len(lines) > ADVICE_MAX_LINES:
        problems.append(f"{len(lines)} advice lines; give at most {ADVICE_MAX_LINES}.")
    text = "\n".join([f"Likely cause: {cause}"] + [f"- {x}" for x in lines])
    if "```" in text:
        problems.append("the advice contains a code block; words only.")
    for x in [cause] + lines:
        for part in x.splitlines():
            if _CODE_LINE.search(part):
                problems.append(f"this looks like code, which is not allowed: \"{part.strip()[:120]}\"")
                break
    if len(text) > ADVICE_MAX_CHARS:
        problems.append(f"the advice is {len(text)} characters; the limit is {ADVICE_MAX_CHARS}.")
    if any(same_advice(text, old) for old in refuse):
        problems.append("this is the SAME advice as the round before, which did not fix the problem; say something "
                        "different and more specific.")
    return text, problems

class GeminiAdvisor:
    """Milestone 7: asks Gemini for advice in words; checks it by code; one second try.
    (1.1.0) The model, temperature and reply size come from a profile (default: the advisor role's profile)."""

    def __init__(self, client=None, log_path: Optional[Path] = None, profile=None):
        self.profile = profile or cfg.ADVISOR_PROFILE
        if client is None:
            from gemini_client import GeminiClient           # raises GeminiError (e.g. NO_KEY) at once
            client = GeminiClient(model=self.profile.model,
                                  log_path=log_path or (cfg.TOOLS_DIR / "gemini_advice_log.jsonl"))
        self.client = client
        self.temperature = self.profile.temperature if self.profile.temperature is not None else 0.2
        self.max_tokens = self.profile.max_tokens or 2048
        self.last_error = ""
        self.last_raw = ""

    @property
    def name(self) -> str:
        return str(getattr(self.client, "model", "gemini"))

    def get_advice(self, step: Dict[str, Any], finished_round: int, request_text: str,
                   refuse: Tuple[str, ...] = ()) -> Optional[str]:
        """Returns the advice text, or None (the reason is in self.last_error) - the run then stops uncounted."""
        from gemini_client import GeminiError
        self.last_error = ""
        prompt = request_text
        _say("")
        _say(f"Asking {self.name} for advice (words only) ...")
        for attempt in (1, 2):
            try:
                data = self.client.generate_json(
                    ADVICE_SYSTEM, prompt + "\nReturn the advice JSON now.",
                    purpose=f"advice step {step['step_id']} after round {finished_round}"
                            + (" (second try)" if attempt == 2 else ""),
                    temperature=self.temperature, max_tokens=self.max_tokens)
            except GeminiError as e:
                self.last_error = f"Gemini could not be used: [{e.kind}] {e.message}"
                return None
            self.last_raw = json.dumps(data, ensure_ascii=False)
            text, problems = advice_from_reply(data, refuse)
            if not problems:
                _say(f"Advice from {self.name}:")
                for line in text.splitlines():
                    _say("    " + line)
                return text
            _say(f"  The advice was refused ({len(problems)} problem(s)):")
            for pr in problems:
                _say(f"    - {pr}")
            prompt = (request_text + "\n\nYOUR PREVIOUS ANSWER WAS REFUSED BY THE ORCHESTRATOR:\n"
                      + "\n".join(f"- {pr}" for pr in problems) + "\nYOUR PREVIOUS ANSWER:\n" + self.last_raw[:3000])
        self.last_error = "the advice was refused twice (see the problems above)."
        return None

def build_advice_request(step: Dict[str, Any], finished_round: int, round_attempts: List[Dict[str, Any]],
                         last_code: str, last_error: str, earlier_advice: List[str], coder_label: str = "") -> str:
    """The text the advisor gets. In milestone 7 the same content goes to Gemini.
    (1.1.0) coder_label: the coder profile's label (default: the coder role's profile)."""
    lines = [
        "ROLE",
        f"You are a senior C# reviewer advising a small local code model ({coder_label or cfg.CODER_PROFILE.label}).",
        f"It has failed {len(round_attempts)} tries in a row on the class below.",
        "",
        "YOUR ANSWER",
        "- Plain words only. Do NOT write code, not even a single line or a code block.",
        "- At most 10 short lines: what is wrong, and what to change (name the member, the condition,",
        "  the missing check). The model will read your advice together with its last code and error.",
        "",
        "CLASS",
        f"  Name: {step.get('class_name')}   Namespace: {step.get('namespace') or '(global)'}   "
        f"Type: {step.get('unit_type')}   File: {step.get('filename')}",
        f"  Round just finished: {finished_round}",
        "",
        "SPECIFICATION GIVEN TO THE MODEL",
        (step.get("spec_prompt") or "").strip(),
        "",
    ]
    if step.get("test_cases"):
        lines += ["TEST CASES THE CODE MUST PASS (JSON)", json.dumps(step["test_cases"], indent=1), ""]
    if earlier_advice:
        lines += ["ADVICE ALREADY GIVEN IN EARLIER ROUNDS (it did not fix the problem)"]
        for i, adv in enumerate(earlier_advice, start=1):
            lines += [f"--- advice {i} ---", adv.strip()]
        lines.append("")
    lines += ["WHAT HAPPENED IN THIS ROUND"]
    for a in round_attempts:
        first = (a.get("failure_summary") or "").strip().splitlines()
        lines.append(f"  try {a['try_no']}: {a['status']} at {a.get('stage_reached') or '-'}: "
                     f"{first[0] if first else ''}")
    lines += ["", "LAST CODE THE MODEL WROTE", last_code.strip() or "(none)", "",
              "LAST ERROR", last_error.strip() or "(none)", ""]
    return "\n".join(lines)

class AdviceSteps:
    """The run engine's advice steps (part of RunEngine)."""

    # ------------------------------------------------------------------ advice bookkeeping
    # The circuit_breakers.description field remembers which round the stored advice belongs to, so a run
    # that stopped while waiting for advice asks again, and a --retry-step never reuses old advice.
    def _advice_marker(self, step_id: int) -> Tuple[int, int]:
        cb = self.db.get_circuit_breaker(step_id) or {}
        m = _ADVICE_MARK.search(cb.get("description") or "")
        return (int(m.group(1)), int(m.group(2))) if m else (0, 0)

    def _set_advice_marker(self, step_id: int, round_no: int, guidance_id: int) -> None:
        text = f"ADVICE_FOR_ROUND={round_no};GUIDANCE_ID={guidance_id}" if round_no else ""
        with self.db.get_connection() as conn:
            conn.execute("UPDATE circuit_breakers SET description = ?, updated_at = CURRENT_TIMESTAMP "
                         "WHERE step_id = ?;", (text, step_id))

    def _advice_for_round(self, step_id: int, round_no: int) -> Optional[str]:
        marked_round, gid = self._advice_marker(step_id)
        if marked_round != round_no:
            return None
        for g in self.db.get_all_guidance(step_id):
            if g["guidance_id"] == gid:
                return g["guidance_text"]
        return None

    def _ask_for_advice(self, project_id: int, step: Dict[str, Any], finished_round: int) -> Optional[str]:
        sid = step["step_id"]
        attempts = self.db.get_attempts(sid)
        coded = [a for a in attempts if a["status"] in ("PASSED", "FAILED")]
        round_attempts = [a for a in coded if a["round_no"] == finished_round][-cfg.PINKY_TRIES_PER_ROUND:]
        last = self.db.get_last_failed_attempt(sid) or {}
        # advice already given in THIS cycle (the advice the finished round was working with)
        current = self._advice_for_round(sid, finished_round)
        earlier = [current] if current else []
        coder = getattr(self, "coder_profile", None)
        request = build_advice_request(step, finished_round, round_attempts,
                                       last.get("code_returned") or "", feedback_for_next(last) if last else "", earlier,
                                       coder_label=coder.label if coder is not None else "")
        advice = self.advisor.get_advice(step, finished_round, request, refuse=tuple(earlier))
        if advice is None:
            reason = getattr(self.advisor, "last_error", "") or "the advisor gave no advice."
            self.db.log_execution_event(project_id, sid, "GEMINI_CLOUD", "LAPTOP", "ADVICE_FAILED",
                                        payload_json={"after_round": finished_round}, description=reason[:500])
            self._advice_stop_reason = reason
            return None
        if any(same_advice(advice, old) for old in earlier):
            _say("[STOP] The advisor repeated the advice already in use; it cannot help. Nothing was counted.")
            return None
        gid = self.db.record_guidance(sid, finished_round, advice,
                                      raw_response=getattr(self.advisor, "last_raw", "") or advice,
                                      model_name=getattr(self.advisor, "name", "advisor"))
        self._set_advice_marker(sid, finished_round + 1, gid)
        self.db.log_execution_event(project_id, sid, "GEMINI_CLOUD", "LAPTOP", "ADVICE_RECEIVED",
                                    payload_json={"after_round": finished_round, "guidance_id": gid,
                                                  "advisor_profile": getattr(getattr(self.advisor, "profile", None),
                                                                             "name", "")},
                                    description=f"Advice for round {finished_round + 1} "
                                                f"({getattr(self.advisor, 'name', 'advisor')}).")
        return advice

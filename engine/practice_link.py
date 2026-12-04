r"""engine/practice_link.py - PRACTICE MODE: fake Qwen / Gemma / Pinky that answer from a script of stored answers.

VERSION 1.0.0  (2026-12-04, CR 55; roadmap.md section 39.11)

Why
  The tree machinery (splits, checks, retries, routing by reason) must be tested without Pinky - Pinky is on Windows
  during phases 1-4, and a real model gives a different answer every time. Practice mode puts a stand-in (industry
  word: a TEST DOUBLE, or "fake") where the models would be. It answers from a PRACTICE SCRIPT the user or Claude
  writes: the same answers in the same order every time, including planned mistakes, so each route can be tried.

How it is switched on (nothing changes while it is off)
  The Windows environment variable ORCHESTRATOR_PRACTICE names the script (conductor_config.PRACTICE_SCRIPT):
      $env:ORCHESTRATOR_PRACTICE = "example"          -> uses data\practice\example.json
      Remove-Item Env:ORCHESTRATOR_PRACTICE            -> off again (or close the PowerShell window)
  While it is on, every model call says "[PRACTICE]" on screen and NOTHING is sent to Pinky.
  Use it with PRACTICE projects only (a stored answer is not real code).

The script (DATA, so it lives in data\practice\, never in code\):
  {"about": "what this script tries out",
   "answers": [
     {"model": "qwen3.6:35b", "match": "split", "reply": {...}},          the JSON the model "answers"
     {"model": "gemma4:12b-it-q4_K_M", "reply_text": "not json"},        a raw text answer (e.g. a broken one)
     {"model": "qwen3.6:35b", "fail": "TRUNCATED"},                       a planned failure (see FAILS)
     {"worker": true, "answer": {"status": "SUCCESS", ...}}                Pinky's worker answer for one try
   ]}
  The model names are those of YOUR list (data\model_profiles.json). After the maker's or checker's model changes,
  make the golden script again (python check_tree_two_level.py --write-example) and change the names in your own
  scripts; check_tree_groundwork.py tells you when a script names a model your list does not use for the tree.
  Answers are used IN ORDER. "model" (optional) must be the model asked for; "match" (optional) is a word that must
  appear in the prompt. If either does not fit, or the script has run out, the call fails with the kind PRACTICE
  ("the script is out of step") - that is a fault in the script or in the machinery, and the message says which.

  transport(method, url, body, timeout)   the stand-in for Ollama (same calls as local_planner_client.http_transport)
  worker_answer(payload)                  the stand-in for Pinky's worker (/run_task), used by pinky_link 1.2.0

CHANGELOG
---------
1.0.0  2026-12-04  new (CR 55): phase 2 groundwork of the tree redesign. Independent review before CR 55: the
                   example names Gemma's real tag (no 'latest'); a note on keeping scripts in step with the list.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import conductor_config as cfg

FAILS = ("TRUNCATED", "EMPTY", "NETWORK", "SERVER", "CONTEXT_FULL")
HOST = "practice"          # the "address" practice mode reports instead of Pinky's


def _error(kind: str, message: str) -> Exception:
    from local_planner_client import PlannerError      # here, not at the top: local_planner_client imports this file
    return PlannerError(kind, message)


def is_on() -> bool:
    return bool(cfg.PRACTICE_SCRIPT)


def script_path(name: Optional[str] = None) -> Path:
    name = (name or cfg.PRACTICE_SCRIPT or "").strip()
    p = Path(name)
    return p if p.suffix.lower() == ".json" and p.is_absolute() else cfg.PRACTICE_DIR / (p.stem + ".json")


class PracticeScript:
    """The answers of one script and how far it has got."""

    def __init__(self, path: Path):
        self.path = Path(path)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise RuntimeError(f"Practice mode is on, but the script {self.path} does not exist.")
        except ValueError as e:
            raise RuntimeError(f"The practice script {self.path} is not valid JSON: {e}")
        answers = data.get("answers") if isinstance(data, dict) else None
        if not isinstance(answers, list) or not all(isinstance(a, dict) for a in answers):
            raise RuntimeError(f"The practice script {self.path} needs a list 'answers' of objects.")
        self.about = str(data.get("about") or "")
        self.answers: List[Dict[str, Any]] = answers
        self.position = 0

    def left(self) -> int:
        return len(self.answers) - self.position

    def take(self, worker: bool) -> Dict[str, Any]:
        what = "a worker answer" if worker else "a model answer"
        if self.position >= len(self.answers):
            raise _error("PRACTICE", f"the practice script {self.path.name} has run out: {what} was asked for after "
                                     f"all {len(self.answers)} answers were used.")
        entry = self.answers[self.position]
        if bool(entry.get("worker")) != worker:
            raise _error("PRACTICE", f"the practice script {self.path.name} is out of step at answer "
                                     f"{self.position + 1}: {what} was asked for, the script has "
                                     f"{'a worker' if entry.get('worker') else 'a model'} answer there.")
        self.position += 1
        return entry


_current: Optional[PracticeScript] = None


def current() -> PracticeScript:
    """The script named by ORCHESTRATOR_PRACTICE, read once per run."""
    global _current
    if _current is None:
        _current = PracticeScript(script_path())
    return _current


def start(path: Path) -> PracticeScript:
    """Use this script from now on (the checks use it; a run uses current())."""
    global _current
    _current = PracticeScript(path)
    return _current


def transport(method: str, url: str, body: Optional[Dict[str, Any]], timeout: float) -> Dict[str, Any]:
    """The stand-in for Ollama on Pinky. Answers /api/tags, /api/ps, /health and /api/chat."""
    if url.endswith("/api/tags") or url.endswith("/api/ps"):
        models = sorted({str(a.get("model")) for a in current().answers if a.get("model")}
                        | {cfg.LOCAL_PLANNER_MODEL, cfg.CODER_MODEL})
        return {"models": [{"name": m, "model": m, "size": 1, "size_vram": 1} for m in models]}
    if url.endswith("/health"):
        return {"status": "HEALTHY", "busy": False, "practice": True}
    if not url.endswith("/api/chat"):
        raise _error("PRACTICE", f"practice mode does not answer {url}")
    body = body or {}
    asked = str(body.get("model") or "")
    prompt = " ".join(str(m.get("content") or "") for m in body.get("messages") or [])
    script = current()
    number = script.position + 1
    entry = script.take(worker=False)
    if entry.get("model") and entry["model"] != asked:
        raise _error("PRACTICE", f"the practice script {script.path.name} is out of step at answer {number}: it "
                                 f"answers as {entry['model']}, but {asked} was asked.")
    if entry.get("match") and str(entry["match"]).lower() not in prompt.lower():
        raise _error("PRACTICE", f"the practice script {script.path.name} is out of step at answer {number}: the "
                                 f"prompt does not contain '{entry['match']}'.")
    print(f"  [PRACTICE] answer {number} of {len(script.answers)} for {asked}"
          f"{' (planned failure ' + entry['fail'] + ')' if entry.get('fail') else ''}", flush=True)
    fail = str(entry.get("fail") or "").upper()
    if fail in ("NETWORK", "SERVER"):
        raise _error(fail, f"planned failure from the practice script (answer {number})")
    if "reply_text" in entry:
        text = str(entry["reply_text"])
    else:
        text = json.dumps(entry.get("reply", {}), ensure_ascii=False)
    options = body.get("options") or {}
    num_ctx = int(options.get("num_ctx") or 0)
    p_tok = int(len(prompt) / 3) + 1
    o_tok = int(len(text) / 3) + 1
    done = "stop"
    if fail == "EMPTY":
        text = ""
    elif fail == "TRUNCATED":
        done = "length"
    elif fail == "CONTEXT_FULL" and num_ctx:
        p_tok = num_ctx
    return {"model": asked, "message": {"role": "assistant", "content": text, "thinking": ""},
            "done": True, "done_reason": done, "prompt_eval_count": p_tok, "eval_count": o_tok, "practice": True}


def worker_answer(payload: Dict[str, Any]) -> Dict[str, Any]:
    """The stand-in for Pinky's worker (/run_task): the next worker answer of the script. Trouble with the script
    becomes an INFRA_ERROR answer (never an exception), like real network trouble: nothing is counted."""
    try:
        entry = current().take(worker=True)
    except Exception as e:
        return {"status": "INFRA_ERROR", "error_kind": "PRACTICE", "message": str(e)}
    answer = entry.get("answer")
    if not isinstance(answer, dict) or answer.get("status") not in ("SUCCESS", "FAILED", "INFRA_ERROR"):
        return {"status": "INFRA_ERROR", "error_kind": "PRACTICE",
                "message": "the practice script's worker answer has no status SUCCESS, FAILED or INFRA_ERROR."}
    print(f"  [PRACTICE] worker answer: {answer.get('status')}", flush=True)
    return dict(answer, practice=True)

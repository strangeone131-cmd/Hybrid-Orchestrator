r"""local_planner_client.py - ZenBook Conductor: the door to the LOCAL PLANNER (Qwen 3.6 in Ollama on Pinky).

VERSION 1.2.1  (text only, CR 63: what think null means; 1.2.0 CR 55: answer forms, prompt alarm, practice mode for the tree; 1.1.0 model profiles, CR 53; 1.0.2 harness -> orchestrator, CR 48; 1.0.1 help text for the new folder layout, CR 22; 2026-11-29, CR 17; design agreed by the user 00:52: "Two seats on Pinky", design.md)

What it is
  The second door next to gemini_client.py. ingest.py asks it for the OUTLINE and the WORK ORDERS when it runs with
  --planner local. It offers the same calls as GeminiClient (generate, generate_json, model, models, fallbacks,
  calls_sent, log_path), so ingest cannot tell the two doors apart. The REVIEW stays with Gemini (the planner does
  not mark its own work).

Rules built in
  * DIRECT TO OLLAMA on Pinky (user's decision 1, 00:52): http://<Pinky>:11434/api/chat, LAN first, then Tailscale
    (conductor_config.PINKY_HOSTS). Nothing on Pinky changes. The conductor sends the COMPLETE system and user text;
    there are no hidden instructions on Pinky.
  * SERIAL: before every call the door asks Pinky's worker (/health, port 5000) whether a coding attempt is running.
    If it is busy, the door refuses (WORKER_BUSY). If the worker does not answer, no attempt can be running: the
    door says so on screen and goes on.
  * Settings come from conductor_config (LOCAL_PLANNER_*): model qwen3.6:35b, context 65536, thinking ON, at most
    16384 tokens per reply, 900 s per call, temperature 0.6 / top_p 0.95 / top_k 20 (Qwen's advice for thinking;
    user's decision 3: "let's try those"). The temperature ingest asks for (0 / 0.1) is NOT used by this door; it is
    written into the log next to the one that was used.
  * SIZE: the prompt is estimated BEFORE sending (characters / LOCAL_PLANNER_CHARS_PER_TOKEN); if it plus the reply
    room does not fit the context window, nothing is sent (PROMPT_TOO_LARGE). AFTER the call, if the prompt plus
    the reply filled the window, the answer is refused (CONTEXT_FULL): Ollama may have dropped text.
  * NO RETRIES AND NO FALLBACK: any failure raises PlannerError with a plain reason. ingest stops; nothing is
    counted and nothing is written to the database. It never switches to Gemini by itself.
  * Every call is appended to the log (JSON lines): system, prompt, the THINKING text, the reply, tokens, seconds,
    the options used. In an ingestion that is projects\<name>\prompts\gemini_log.jsonl (one log for both doors).

Failure kinds (PlannerError.kind)
  NO_PINKY          Ollama did not answer on any address
  MODEL_MISSING     Ollama answered but the model is not in its list
  WORKER_BUSY       Pinky's worker is running a coding attempt (serial rule)
  PROMPT_TOO_LARGE  the prompt would not fit the context window (nothing sent)
  NETWORK           no answer (also: no answer within the time limit)
  SERVER            Ollama answered with an HTTP 5xx error
  BAD_REQUEST       Ollama refused the request (HTTP 4xx)
  BAD_ANSWER        the answer was not in Ollama's form
  EMPTY             the reply was empty (for example the model only thought)
  TRUNCATED         the reply hit the reply limit and is cut off
  CONTEXT_FULL      prompt + reply filled the context window
  BAD_JSON          JSON was requested but the reply is not valid JSON
  PRACTICE          (practice mode only) the practice script is out of step or has run out

Command line (from C:\AI\Orchestrator\code):
    python local_planner_client.py ping PROFILE    (1.1.0) the same with any ollama profile of data\model_profiles.json
                                           (e.g. a newly added model), so a new profile can be tried with one call
    python local_planner_client.py ping    one tiny call: finds Ollama, checks the model, asks for a JSON reply with
                                           the planner settings (64K, thinking on) and shows the time. Needs Pinky's
                                           Ollama with the model; the first call may include loading it (about 22 s
                                           from the file cache, 77 s from disk).

CHANGELOG
---------
1.2.1  2026-12-04  text only (CR 63, backlog A13): think null was described as "the model cannot think" and shown
                   on screen as "thinking off". It means the field is NOT SENT, and a model that can think (Qwen 3.6,
                   Gemma 4) then thinks (Ollama's default). The comment and the screen line now say so: "thinking
                   not sent (model's default)". Nothing sent to Pinky changes.
1.2.0  2026-12-04  THE TREE REDESIGN, PHASE 2 GROUNDWORK (CR 55, after CR 53; roadmap.md section 39). With none of the new parts
                   used, the door works exactly as before:
                   * generate()/generate_json() take an optional FORM (engine/schemas): it is sent to Ollama as
                     structured output ("format" = the form) instead of plain "json".
                   * the PROMPT-SIZE ALARM (engine/prompt_size.py) looks at every prompt and its level goes into the
                     log. The WARN / STOP line is shown on screen only for the tree's calls (those with a FORM):
                     ingest's ordinary planner prompts are about 5,000-5,600 tokens, over the 4,000 warning size
                     meant for the tree's small prompts, and an expected size must not show as a yellow warning
                     (the user's rule; independent review before CR 55). This door still refuses only on its own
                     PROMPT_TOO_LARGE (the window check); refusing at the alarm's STOP size is for the tree stations.
                   * PRACTICE MODE: when conductor_config.PRACTICE_SCRIPT is set (ORCHESTRATOR_PRACTICE), the door
                     talks to the practice stand-in (engine/practice_link.py) instead of Pinky. A transport given
                     by the caller (the checks) still wins. In practice mode the address shown is "practice", never Pinky's.
1.1.0  2026-12-04  MODEL PROFILES (CR 53, backlog A2). The door's model and settings come from a PROFILE (default: the
                   local_planner role's profile in data\model_profiles.json, which holds the values used so far):
                   LocalPlannerClient(profile=...). model= still works (ingest --model): the named Ollama model with
                   the profile's settings. Every log line records the profile and its settings. 'ping PROFILE' tries
                   any ollama profile with one small call. switch= (ingest 1.6.0) runs the model-switch step once,
                   before the first call. The rules (serial, size checks, no retries) are unchanged.
1.0.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.0  2026-11-29  new (CR 17).
"""

import re
import sys
import json
import time
import datetime
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg
from engine import practice_link, prompt_size

CLIENT_VERSION = "1.2.1"
DOOR_NAME = "local"


class PlannerError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message


# ======================================================================================
# The real connection. Replaceable for testing: a transport is a function
#   transport(method, url, body, timeout) -> dict (the JSON answer)
# that raises PlannerError for failures.
# ======================================================================================

def http_transport(method: str, url: str, body: Optional[Dict[str, Any]], timeout: float) -> Dict[str, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", errors="replace")[:2000]
        except Exception:
            detail = ""
        if 500 <= e.code < 600:
            raise PlannerError("SERVER", f"Ollama answered HTTP {e.code} at {url}. {detail}")
        raise PlannerError("BAD_REQUEST", f"Ollama refused the request (HTTP {e.code}) at {url}. {detail}")
    except Exception as e:
        text = f"{type(e).__name__}: {e}"
        if "timed out" in text.lower() or "timeout" in text.lower():
            raise PlannerError("NETWORK", f"No answer within {timeout:.0f} s from {url}. {text}")
        raise PlannerError("NETWORK", f"No answer from {url}: {text}")
    try:
        answer = json.loads(raw)
    except ValueError:
        raise PlannerError("BAD_ANSWER", f"The answer from {url} is not JSON. Start: {raw[:200]!r}")
    if not isinstance(answer, dict):
        raise PlannerError("BAD_ANSWER", f"The answer from {url} is not a JSON object.")
    return answer


def _strip_fences(text: str) -> str:
    t = (text or "").strip()
    m = re.match(r"^```[A-Za-z0-9_-]*\s*\n(.*)\n```\s*$", t, re.DOTALL)
    return m.group(1).strip() if m else t


# ======================================================================================
# The client
# ======================================================================================

class LocalPlannerClient:
    def __init__(self, model: str = "", hosts=None, ollama_port: Optional[int] = None,
                 worker_port: Optional[int] = None, transport: Optional[Callable[..., Dict[str, Any]]] = None,
                 log_path: Optional[Path] = None, say: Callable[[str], None] = print, profile=None,
                 switch: Optional[Callable[[], None]] = None):
        self.profile = profile or cfg.LOCAL_PLANNER_PROFILE          # (1.1.0) the model and its settings
        if not self.profile.is_local:
            raise PlannerError("BAD_PROFILE", f"Profile '{self.profile.name}' is a {self.profile.provider} profile; "
                                              "the local planner door needs an ollama profile.")
        self.models = [model.strip() or self.profile.model]
        self.fallbacks: List[Any] = []                 # always empty: this door never switches models
        self.hosts = tuple(hosts or cfg.PINKY_HOSTS)
        if transport is None and practice_link.is_on():                    # (1.2.0) practice: no real address shown
            self.hosts = (practice_link.HOST,)
        self.ollama_port = int(ollama_port or cfg.OLLAMA_PORT)
        self.worker_port = int(worker_port or cfg.PINKY_PORT)
        self.num_ctx = int(self.profile.num_ctx)
        self.num_predict = int(self.profile.num_predict)
        self.think = self.profile.think                # True / False / None (None = not sent: the model's own default)
        self.timeout = float(self.profile.timeout)
        self.chars_per_token = float(self.profile.chars_per_token)
        self.options = {k: v for k, v in self.profile.ollama_options().items() if k not in ("num_ctx", "num_predict")}
        self.transport = transport or (practice_link.transport if practice_link.is_on() else http_transport)
        self.practice = transport is None and practice_link.is_on()     # (1.2.0) shown on screen
        self.switch_step: Optional[Callable[[], None]] = None  # (1.2.0) the tree's switch step at each batch boundary
        self.log_path = Path(log_path) if log_path else None
        self.say = say
        self.host: Optional[str] = None
        self.calls_sent = 0
        self.door = DOOR_NAME
        self.switch = switch                           # (1.1.0) the model-switch step, run once before the first call

    @property
    def model(self) -> str:
        return self.models[0]

    # ---- finding Pinky ------------------------------------------------------------------------------------
    def find(self) -> str:
        """The first address where Ollama answers and has the model. Raises PlannerError."""
        if self.host:
            return self.host
        reasons = []
        for host in self.hosts:
            url = f"http://{host}:{self.ollama_port}/api/tags"
            try:
                tags = self.transport("GET", url, None, float(cfg.HEARTBEAT_PING_TIMEOUT) + 3.0)
            except PlannerError as e:
                reasons.append(f"{host}: {e.kind}: {e.message}")
                continue
            names = {str(m.get("name", "")) for m in (tags.get("models") or []) if isinstance(m, dict)}
            names |= {str(m.get("model", "")) for m in (tags.get("models") or []) if isinstance(m, dict)}
            if self.model not in names:
                raise PlannerError("MODEL_MISSING", f"Ollama answered at {host} but has no model '{self.model}'. "
                                                    f"It has: {', '.join(sorted(n for n in names if n)) or 'none'}.")
            self.host = host
            return host
        raise PlannerError("NO_PINKY", "Ollama did not answer on any address:\n    " + "\n    ".join(reasons))

    def check_worker_idle(self) -> None:
        """Serial rule: refuse while Pinky's worker runs a coding attempt."""
        url = f"http://{self.host}:{self.worker_port}/health"
        try:
            health = self.transport("GET", url, None, float(cfg.HEARTBEAT_PING_TIMEOUT))
        except PlannerError:
            self.say(f"  [Local planner] Pinky's worker did not answer at {self.host}:{self.worker_port}; no coding "
                     "attempt can be running, so planning goes on.")
            return
        if health.get("busy"):
            raise PlannerError("WORKER_BUSY", "Pinky's worker is running a coding attempt. Everything is serial: "
                                              "wait until it has finished and run again.")

    # ---- logging ------------------------------------------------------------------------------------------
    def _log(self, record: Dict[str, Any]) -> None:
        if not self.log_path:
            return
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception:
            pass

    # ---- one request ----------------------------------------------------------------------------------------
    def generate(self, system: str, prompt: str, purpose: str = "", json_mode: bool = True,
                 temperature: Optional[float] = None, max_tokens: Optional[int] = None,
                 form: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Returns {text, thinking, finish_reason, prompt_tokens, output_tokens, seconds, tries, model}.
        temperature and max_tokens are accepted (same calls as GeminiClient) but the door's own settings are used;
        the values asked for are written into the log. (1.2.0) form = one of engine/schemas' forms: sent to Ollama
        as structured output, so the answer must have that shape."""
        alarm = prompt_size.check_prompt(system, prompt, purpose)               # (1.2.0) the prompt-size alarm
        if alarm.message and form:          # on screen only for the tree's calls (with a form); always in the log
            self.say(f"  [Local planner] {alarm.message}")
        estimate = int((len(system) + len(prompt)) / self.chars_per_token)
        if estimate + self.num_predict > self.num_ctx:
            raise PlannerError("PROMPT_TOO_LARGE", f"{purpose or 'request'}: about {estimate} tokens of prompt + "
                                                   f"{self.num_predict} for the reply do not fit the {self.num_ctx}-"
                                                   "token window. Nothing was sent.")
        if self.switch is not None:                    # (1.1.0) once: make Ollama hold exactly this profile's model
            switch, self.switch = self.switch, None
            switch()
        host = self.find()
        self.check_worker_idle()
        body: Dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "stream": False,
            "options": dict(self.options, num_ctx=self.num_ctx, num_predict=self.num_predict),
        }
        if self.think is not None:
            body["think"] = self.think
        if form:
            from engine.schemas import for_ollama
            body["format"] = for_ollama(form)                                    # (1.2.0) structured output
        elif json_mode:
            body["format"] = "json"
        url = f"http://{host}:{self.ollama_port}/api/chat"
        self.calls_sent += 1
        sent_at = datetime.datetime.now().isoformat(timespec="seconds")
        think_label = {True: "on", False: "off", None: "not sent (model's default)"}[self.think]   # (1.2.1)
        self.say(f"  [Local planner]{' [PRACTICE]' if self.practice else ''} {self.model} on {host}: "
                 f"{purpose or 'request'} (profile {self.profile.name}, "
                 f"thinking {think_label}, up to {self.timeout:.0f} s) ...")
        started = time.monotonic()
        answer: Dict[str, Any] = {}
        error: Optional[PlannerError] = None
        try:
            answer = self.transport("POST", url, body, self.timeout)
        except PlannerError as e:
            error = e
        except Exception as e:
            error = PlannerError("NETWORK", f"{type(e).__name__}: {e}")
        secs = round(time.monotonic() - started, 2)
        message = answer.get("message") if isinstance(answer.get("message"), dict) else {}
        text = str(message.get("content") or "")
        thinking = str(message.get("thinking") or "")
        finish = str(answer.get("done_reason") or "")
        p_tok = int(answer.get("prompt_eval_count") or 0)
        o_tok = int(answer.get("eval_count") or 0)
        if error is None and answer and not message:
            error = PlannerError("BAD_ANSWER", "Ollama's answer has no 'message' part.")
        if error is None and finish == "length":
            error = PlannerError("TRUNCATED", f"The reply hit the {self.num_predict}-token limit and is cut off "
                                              f"(thinking {len(thinking)} characters, reply {len(text)}).")
        if error is None and p_tok + o_tok >= self.num_ctx:
            error = PlannerError("CONTEXT_FULL", f"Prompt ({p_tok}) + reply ({o_tok}) tokens filled the {self.num_ctx}"
                                                 "-token window; Ollama may have dropped text.")
        if error is None and not text.strip():
            error = PlannerError("EMPTY", f"The reply was empty (finish reason {finish or 'unknown'}; thinking "
                                          f"{len(thinking)} characters).")
        self._log({"time": sent_at, "door": DOOR_NAME, "purpose": purpose, "model": self.model, "host": host,
                   "try": 1, "seconds": secs, "system": system, "prompt": prompt, "thinking": thinking,
                   "reply": text, "finish_reason": finish, "prompt_tokens": p_tok, "output_tokens": o_tok,
                   "num_ctx": self.num_ctx, "num_predict": self.num_predict, "think": self.think,
                   "options_used": self.options, "prompt_alarm": alarm.level, "form": (form or {}).get("title", ""),
                   "practice": self.practice, "asked_temperature": temperature, "asked_max_tokens": max_tokens,
                   "profile": self.profile.name, "profile_settings": self.profile.settings(),
                   "error": f"{error.kind}: {error.message}" if error else ""})
        if error is not None:
            self.say(f"  [Local planner] {self.model}: {error.kind} after {secs:.0f} s")
            raise error
        self.say(f"  [Local planner] {self.model}: answered in {secs:.0f} s ({p_tok} prompt tokens, {o_tok} reply "
                 f"tokens, thinking {len(thinking)} characters)")
        return {"text": text, "thinking": thinking, "finish_reason": finish, "prompt_tokens": p_tok,
                "output_tokens": o_tok, "seconds": secs, "tries": 1, "model": self.model}

    def generate_json(self, system: str, prompt: str, purpose: str = "", **kw) -> Any:
        out = self.generate(system, prompt, purpose=purpose, json_mode=True, **kw)
        text = _strip_fences(out["text"])
        try:
            return json.loads(text)
        except ValueError as e:
            raise PlannerError("BAD_JSON", f"The reply is not valid JSON ({e}). Start of reply: {text[:200]!r}")


# ======================================================================================
# ping
# ======================================================================================

def ping(profile_name: str = "") -> int:
    import model_profiles as MP
    try:
        profile = cfg.MODEL_PROFILES.profile(profile_name) if profile_name else cfg.LOCAL_PLANNER_PROFILE
    except MP.ProfileError as e:
        print(f"PING FAILED  {e}")
        return 1
    if not profile.is_local:
        print(f"PING FAILED  '{profile.name}' is a {profile.provider} profile; for Gemini use: python try_model.py "
              f"{profile.model}")
        return 1
    print(f"local_planner_client {CLIENT_VERSION} ping   {profile.one_line()}")
    print(f"  Pinky addresses: {', '.join(cfg.PINKY_HOSTS)}  (Ollama port {cfg.OLLAMA_PORT}, worker port "
          f"{cfg.PINKY_PORT})")
    log = cfg.TOOLS_DIR / "local_planner_ping_log.jsonl"
    try:
        client = LocalPlannerClient(log_path=log, profile=profile)
        host = client.find()
        print(f"  Ollama answered at {host}; model {client.model} is present")
        t0 = time.monotonic()
        data = client.generate_json("You answer with one JSON object and nothing else.",
                                    'Reply with exactly this JSON: {"reply": "pong"}', purpose="ping")
        print(f"  reply {json.dumps(data)}  ({time.monotonic() - t0:.1f} s, including loading the model if it was "
              "not loaded at this context size)")
        if not (isinstance(data, dict) and data.get("reply") == "pong"):
            print("  WARNING: the reply is valid JSON but not the expected content.")
        print(f"  full log (with the thinking text): {log}")
        print("  On Pinky, 'ollama ps' should now show the model with a CPU/GPU split (not 100% CPU).")
        print("\nPING PASSED")
        return 0
    except PlannerError as e:
        print(f"\nPING FAILED  [{e.kind}] {e.message}")
        return 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ping":
        import run_log
        sys.exit(run_log.run("local_planner_client", lambda: ping(sys.argv[2] if len(sys.argv) > 2 else "")))
    print(__doc__)
    sys.exit(2)

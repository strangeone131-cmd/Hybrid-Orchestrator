r"""gemini_client.py - ZenBook Conductor: the ONLY way the conductor talks to Gemini (Party 2).

VERSION 1.4.0  (CR 60: extra request settings for the checker trial; 1.3.2 harness -> orchestrator, CR 48; 1.3.1 help text for the new folder layout, CR 22; per-model spacing; 1.1.0 was milestone 6)

Rules built in
  * SPACING IS MEASURED SEND-TO-SEND, PER MODEL: a call is never sent less than the model's spacing
    (conductor_config.GEMINI_MODEL_SPACING: 12 s for Flash, 4.5 s for Flash Lite; else
    GEMINI_MIN_SECONDS_BETWEEN_CALLS) after the previous call was SENT. If the previous reply took 2 s, the next call waits 2.5 s more; if it took 6 s, the
    next call goes at once. Retries obey the same rule.
  * Retries only for "too many requests" (HTTP 429), Gemini-side trouble (HTTP 5xx) and network hiccups: at most
    3 retries, waiting 15 s, 30 s, 60 s (and never less than the spacing). Nothing else is retried.
  * NO FALLBACK: if Gemini cannot be used, a GeminiError with a plain reason is raised. Nothing is ever invented.
  * Gemini never writes final code: callers ask for plans, prompts, test cases and advice in words.
  * Every call (request and reply, size, time, tokens) can be appended to a log file (JSON lines).
  * MODEL CHAIN (optional): give a list of models, best first, e.g. ("gemini-3.8-flash", "gemini-3.6-flash").
    Each model except the last gets ONE try (no retries); if it is overloaded (5xx), out of quota (429), not found
    (404) or unreachable, the client switches to the next model and does not go back to the one that failed
    (a later failure can move it further down). The last model gets the normal retries.
    Key or request problems (AUTH, BAD_REQUEST) never switch models.
  * TIME LIMIT PER MODEL (conductor_config.GEMINI_PLANNER_TIMEOUTS, else GEMINI_DEFAULT_TIMEOUT): a call that
    gets no answer within the limit counts as NETWORK (so the chain moves on). Before every call the screen says
    which model is asked and how long it may take; after it, how long it took.

Failure kinds (GeminiError.kind):
  NO_SDK           the google-genai package is not installed
  NO_KEY           GEMINI_API_KEY is not set
  AUTH             the key was refused (HTTP 401/403)
  MODEL_NOT_FOUND  the model name is not known to Gemini (HTTP 404), e.g. a retired model
  BAD_REQUEST      Gemini refused the request itself (HTTP 400), e.g. too large
  QUOTA            still "too many requests" after the retries (HTTP 429)
  SERVER           still Gemini-side trouble after the retries (HTTP 5xx)
  NETWORK          no connection after the retries
  BLOCKED          Gemini refused to answer (safety filter)
  EMPTY            the reply was empty
  TRUNCATED        the reply hit the size limit and is cut off
  BAD_JSON         JSON was requested but the reply is not valid JSON

Command line (from C:\AI\Orchestrator\code):
    python gemini_client.py ping       two tiny calls: checks key, package, model and JSON replies, and shows the
                                       send-to-send spacing. Costs 2 of the 15 requests allowed per minute.

CHANGELOG
---------
1.4.0  2026-12-04  CR 60: the real connection takes EXTRA request settings (transport.extra_config, empty by
                   default), so checker_trial.py can send the answer form and a seed to Gemini. Nothing else
                   sets them: planning, review and advice calls are sent exactly as before.
1.3.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.3.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.3.0  2026-11-26  spacing per model (GEMINI_MODEL_SPACING: Flash 12 s = 5 per minute, Flash Lite 4.5 s = 15 per
                   minute); Gemini's error text kept up to 4000 characters (was cut at 500, which hid the quota
                   details); the switch message no longer says "for the rest of this run".
1.2.0  2026-11-26  time limit per model (user: 3.8 Flash 30 s, 3.6 Flash 120 s, 3.5 Flash 120 s) and a line on screen
                   before and after each call ("[Gemini] gemini-3.6-flash: work order HelloLogic (up to 120 s) ...
                   answered in 61 s"). A call cut off by the limit is reported as NETWORK ("no answer within 30 s").
1.1.0  2026-11-24  model chain with sticky fallback (the user's idea: try 3.8 Flash, fall back to 3.6 Flash).
                   client.model is the model in use now; client.fallbacks lists every switch and its reason.
1.0.0  2026-11-24  new. Replaces the old cloud_client.py (Phase 2.4, left untouched and unused), whose faults were:
                   an invented sample plan when Gemini was unreachable, repair replies treated as code, retries
                   1-8 s apart that broke the rate limit, no plain failure reasons.
"""

import os
import re
import sys
import json
import time
import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg

CLIENT_VERSION = "1.4.0"
RETRY_WAITS = (15.0, 30.0, 60.0)        # seconds before retry 1, 2, 3 (429 / 5xx / network only)
REQUEST_TIMEOUT_S = float(getattr(cfg, "GEMINI_DEFAULT_TIMEOUT", 120.0))   # one Gemini call (default)


def spacing_for(model: str) -> float:
    """Seconds between two sends for this model (conductor_config.GEMINI_MODEL_SPACING, else the default)."""
    table = getattr(cfg, "GEMINI_MODEL_SPACING", {}) or {}
    return float(table.get(model, cfg.GEMINI_MIN_SECONDS_BETWEEN_CALLS))


def timeout_for(model: str) -> float:
    """Seconds one call to this model may take (conductor_config.GEMINI_PLANNER_TIMEOUTS, else the default)."""
    table = getattr(cfg, "GEMINI_PLANNER_TIMEOUTS", {}) or {}
    return float(table.get(model, REQUEST_TIMEOUT_S))
RETRYABLE = {"QUOTA", "SERVER", "NETWORK"}
FALLBACK_KINDS = {"QUOTA", "SERVER", "NETWORK", "MODEL_NOT_FOUND"}   # reasons to move on to the next model


class GeminiError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message


# ======================================================================================
# The real connection (google-genai). Replaceable for testing: a transport is a function
#   transport(model, system, prompt, temperature, max_tokens, json_mode) -> dict with
#   text, finish_reason, prompt_tokens, output_tokens, blocked_reason
# and raises GeminiError for failures.
# ======================================================================================

def _status_of(exc: Exception) -> Optional[int]:
    for attr in ("code", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
    m = re.match(r"^\s*(\d{3})\b", str(exc))
    return int(m.group(1)) if m else None


def sdk_transport_factory(api_key: str) -> Callable[..., Dict[str, Any]]:
    try:
        from google import genai
    except ImportError:
        raise GeminiError("NO_SDK", "The google-genai package is not installed (pip install google-genai).")
    try:
        from google.genai import types as gtypes
    except ImportError:
        gtypes = None
    clients: Dict[float, Any] = {}

    def client_for(seconds: float):
        """One SDK client per time limit (the limit is fixed when the client is made)."""
        if seconds not in clients:
            try:
                if gtypes is not None and hasattr(gtypes, "HttpOptions"):
                    clients[seconds] = genai.Client(api_key=api_key,
                                                    http_options=gtypes.HttpOptions(timeout=int(seconds * 1000)))
                else:
                    clients[seconds] = genai.Client(api_key=api_key)
            except Exception as e:
                raise GeminiError("NO_SDK", f"Could not create the Gemini client: {type(e).__name__}: {e}")
        return clients[seconds]
    client_for(REQUEST_TIMEOUT_S)              # fails early (NO_SDK) if the package cannot make a client

    def transport(model, system, prompt, temperature, max_tokens, json_mode):
        seconds = float(getattr(transport, "timeout_s", REQUEST_TIMEOUT_S) or REQUEST_TIMEOUT_S)
        client = client_for(seconds)
        config: Dict[str, Any] = {"temperature": temperature, "max_output_tokens": max_tokens,
                                  "system_instruction": system}
        if json_mode:
            config["response_mime_type"] = "application/json"
        config.update(getattr(transport, "extra_config", None) or {})     # (1.4.0) checker trial only
        try:
            resp = client.models.generate_content(model=model, contents=prompt, config=config)
        except Exception as e:
            code = _status_of(e)
            text = f"{type(e).__name__}: {e}"[:4000]
            if code in (401, 403):
                raise GeminiError("AUTH", f"The API key was refused (HTTP {code}). {text}")
            if code == 404:
                raise GeminiError("MODEL_NOT_FOUND", f"Model '{model}' was not found (HTTP 404). It may be retired "
                                                     f"or misspelled; check GEMINI_CLOUD_MODEL. {text}")
            if code == 429:
                raise GeminiError("QUOTA", f"Too many requests / quota (HTTP 429). {text}")
            if code is not None and 500 <= code < 600:
                raise GeminiError("SERVER", f"Gemini-side trouble (HTTP {code}). {text}")
            if code == 400:
                raise GeminiError("BAD_REQUEST", f"Gemini refused the request (HTTP 400). {text}")
            if code is None and "timeout" in f"{type(e).__name__} {e}".lower():
                raise GeminiError("NETWORK", f"No answer within {seconds:.0f} s (the time limit for {model}). {text}")
            if code is None:
                raise GeminiError("NETWORK", f"No answer from Gemini: {text}")
            raise GeminiError("BAD_REQUEST", f"Unexpected HTTP {code}. {text}")
        finish = ""
        blocked = ""
        try:
            cands = getattr(resp, "candidates", None) or []
            if cands:
                fr = getattr(cands[0], "finish_reason", "")
                finish = str(getattr(fr, "name", fr) or "")
            pf = getattr(resp, "prompt_feedback", None)
            if pf is not None and getattr(pf, "block_reason", None):
                br = pf.block_reason
                blocked = str(getattr(br, "name", br))
        except Exception:
            pass
        try:
            text = resp.text or ""
        except Exception:
            text = ""
        usage = getattr(resp, "usage_metadata", None)
        return {
            "text": text,
            "finish_reason": finish,
            "blocked_reason": blocked,
            "prompt_tokens": int(getattr(usage, "prompt_token_count", 0) or 0) if usage else 0,
            "output_tokens": int(getattr(usage, "candidates_token_count", 0) or 0) if usage else 0,
        }
    transport.timeout_s = REQUEST_TIMEOUT_S     # set by GeminiClient before each call
    transport.extra_config = {}                 # (1.4.0) extra request settings; only checker_trial.py sets them
    return transport


# ======================================================================================
# The client
# ======================================================================================

def _strip_fences(text: str) -> str:
    t = (text or "").strip()
    m = re.match(r"^```[A-Za-z0-9_-]*\s*\n(.*)\n```\s*$", t, re.DOTALL)
    return m.group(1).strip() if m else t


class GeminiClient:
    def __init__(self, model=cfg.GEMINI_CLOUD_MODEL, api_key: Optional[str] = None,
                 spacing: Optional[float] = None, transport=None,
                 retry_waits=RETRY_WAITS, log_path: Optional[Path] = None,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
                 say: Callable[[str], None] = print):
        self.models = [model] if isinstance(model, str) else [str(m) for m in model]
        if not self.models:
            raise ValueError("At least one model name is needed.")
        self._index = 0
        self.fallbacks = []                              # (from model, to model, reason)
        self.spacing_override = None if spacing is None else float(spacing)   # None = per model
        self.retry_waits = tuple(retry_waits)
        self.log_path = Path(log_path) if log_path else None
        self.sleep = sleep
        self.clock = clock
        self.say = say
        self._last_sent: Optional[float] = None
        self.calls_sent = 0
        if transport is None:
            key = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY", "")
            if not key.strip():
                raise GeminiError("NO_KEY", "The environment variable GEMINI_API_KEY is not set on this computer.")
            transport = sdk_transport_factory(key.strip())
        self.transport = transport

    @property
    def spacing(self) -> float:
        """The spacing that applies to the model in use now."""
        return self.spacing_override if self.spacing_override is not None else spacing_for(self.model)

    # ---- which model --------------------------------------------------------------------------------------
    @property
    def model(self) -> str:
        return self.models[self._index]

    @model.setter
    def model(self, name: str) -> None:              # a plain single model (used by the survey helper)
        self.models = [name]
        self._index = 0

    # ---- spacing: send-to-send ----------------------------------------------------------------------
    def _wait_turn(self, at_least: float = 0.0) -> float:
        """Sleep until this call may be sent. Returns the seconds waited."""
        waited = 0.0
        if at_least > 0:
            self.sleep(at_least)
            waited += at_least
        if self._last_sent is not None:
            gap = self.clock() - self._last_sent
            if gap < self.spacing:
                self.sleep(self.spacing - gap)
                waited += self.spacing - gap
        return waited

    def _log(self, record: Dict[str, Any]) -> None:
        if not self.log_path:
            return
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception:
            pass

    # ---- one request (with the allowed retries) -----------------------------------------------------
    def generate(self, system: str, prompt: str, purpose: str = "", json_mode: bool = True,
                 temperature: float = cfg.DEFAULT_TEMPERATURE,
                 max_tokens: int = cfg.MAX_RESPONSE_TOKENS) -> Dict[str, Any]:
        """Returns {text, finish_reason, prompt_tokens, output_tokens, seconds, tries, model}. Raises GeminiError."""
        while True:
            last = self._index == len(self.models) - 1
            try:
                out = self._generate_one(system, prompt, purpose, json_mode, temperature, max_tokens,
                                         self.retry_waits if last else ())
                out["model"] = self.model
                return out
            except GeminiError as e:
                if last or e.kind not in FALLBACK_KINDS:
                    raise
                old, new = self.model, self.models[self._index + 1]
                self.fallbacks.append((old, new, e.kind))
                self.say(f"  [Gemini] {old} is not usable now ({e.kind}); switching to {new}.")
                self._index += 1

    def _generate_one(self, system, prompt, purpose, json_mode, temperature, max_tokens, retry_waits):
        extra_wait = 0.0
        for try_no in range(1, len(retry_waits) + 2):
            self._wait_turn(extra_wait)
            self._last_sent = self.clock()              # spacing counts from the moment of SENDING
            self.calls_sent += 1
            sent_at = datetime.datetime.now().isoformat(timespec="seconds")
            limit = timeout_for(self.model)
            try:
                self.transport.timeout_s = limit       # the real transport reads it; stand-ins may ignore it
            except AttributeError:
                pass
            self.say(f"  [Gemini] {self.model}: {purpose or 'request'} (up to {limit:.0f} s) ...")
            started = time.monotonic()
            try:
                out = self.transport(self.model, system, prompt, temperature, max_tokens, json_mode)
                error = None
            except GeminiError as e:
                out, error = None, e
            except Exception as e:
                out, error = None, GeminiError("NETWORK", f"{type(e).__name__}: {e}")
            secs = round(time.monotonic() - started, 2)
            self._log({"time": sent_at, "purpose": purpose, "model": self.model, "try": try_no,
                       "seconds": secs, "system": system, "prompt": prompt,
                       "reply": (out or {}).get("text", ""), "finish_reason": (out or {}).get("finish_reason", ""),
                       "prompt_tokens": (out or {}).get("prompt_tokens", 0),
                       "output_tokens": (out or {}).get("output_tokens", 0),
                       "error": f"{error.kind}: {error.message}" if error else ""})
            self.say(f"  [Gemini] {self.model}: " + (f"{error.kind} after {secs:.0f} s" if error else
                                                      f"answered in {secs:.0f} s"))
            if error is not None:
                if error.kind in RETRYABLE and try_no <= len(retry_waits):
                    extra_wait = retry_waits[try_no - 1]
                    left = len(retry_waits) - try_no + 1
                    self.say(f"  [Gemini] {error.kind} on try {try_no}; waiting {extra_wait:.0f} s before retrying "
                             f"({left} retr{'y' if left == 1 else 'ies'} left).")
                    continue
                raise error
            if out.get("blocked_reason"):
                raise GeminiError("BLOCKED", f"Gemini refused to answer ({out['blocked_reason']}).")
            if str(out.get("finish_reason", "")).upper() in ("MAX_TOKENS", "LENGTH"):
                raise GeminiError("TRUNCATED", f"The reply hit the {max_tokens}-token limit and is cut off.")
            if not (out.get("text") or "").strip():
                fr = out.get("finish_reason") or "unknown"
                raise GeminiError("BLOCKED" if str(fr).upper() == "SAFETY" else "EMPTY",
                                  f"The reply was empty (finish reason {fr}).")
            out["seconds"] = secs
            out["tries"] = try_no
            return out
        raise GeminiError("NETWORK", "No answer after the retries.")   # not reached

    def generate_json(self, system: str, prompt: str, purpose: str = "", **kw) -> Any:
        out = self.generate(system, prompt, purpose=purpose, json_mode=True, **kw)
        text = _strip_fences(out["text"])
        try:
            data = json.loads(text)
        except ValueError as e:
            raise GeminiError("BAD_JSON", f"The reply is not valid JSON ({e}). Start of reply: {text[:200]!r}")
        return data


# ======================================================================================
# ping
# ======================================================================================

def ping() -> int:
    print(f"gemini_client {CLIENT_VERSION} ping   model: {cfg.GEMINI_CLOUD_MODEL}   "
          f"spacing: {cfg.GEMINI_MIN_SECONDS_BETWEEN_CALLS} s send-to-send")
    key = os.environ.get("GEMINI_API_KEY", "")
    print(f"  GEMINI_API_KEY: {'set (ends ...' + key.strip()[-4:] + ')' if key.strip() else 'NOT SET'}")
    try:
        import importlib.metadata as md
        print(f"  google-genai package: {md.version('google-genai')}")
    except Exception:
        print("  google-genai package: not found")
    log = cfg.TOOLS_DIR / "gemini_ping_log.jsonl"
    try:
        client = GeminiClient(log_path=log)
        system = "You answer with one JSON object and nothing else."
        sent = []
        for n in (1, 2):
            t0 = time.monotonic()
            data = client.generate_json(system, f'Reply with exactly this JSON: {{"reply": "pong", "n": {n}}}',
                                        purpose=f"ping {n}", max_tokens=256)
            sent.append(client._last_sent)
            print(f"  call {n}: reply {json.dumps(data)}  ({time.monotonic() - t0:.1f} s including any wait)")
            if not (isinstance(data, dict) and data.get("reply") == "pong"):
                print("  WARNING: the reply is valid JSON but not the expected content.")
        print(f"  gap between the two SENDS: {sent[1] - sent[0]:.1f} s (must be at least "
              f"{cfg.GEMINI_MIN_SECONDS_BETWEEN_CALLS} s)")
        print(f"  full log: {log}")
        print("\nPING PASSED")
        return 0
    except GeminiError as e:
        print(f"\nPING FAILED  [{e.kind}] {e.message}")
        return 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ping":
        sys.exit(ping())
    print(__doc__)
    sys.exit(2)

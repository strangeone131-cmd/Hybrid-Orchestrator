r"""llamacpp_client.py - ZenBook Conductor: the door to Pinky's LLAMA.CPP server (roadmap 40, step L2; TRIAL ONLY).

VERSION 1.2.0  (2026-12-09, CR 113; 1.1.0 CR 107; 1.0.0 CR 97)

What it is
  The second engine on Pinky, beside Ollama (roadmap section 40): llama.cpp's own server, llama-server, started by
  the user in ROUTER MODE with the preset file made from the llamacpp profiles:
      llama-server --models-preset llama_presets.ini --models-max 1 --no-models-autoload --host 0.0.0.0 --port 9931
  The server holds a list of presets (1.2.0: one per llama.cpp MODEL entry of the profile list; the profiles of one
  model share its preset and its load) and loads only the one asked for; "--models-max 1" keeps ONE model loaded. This door answers the same calls as local_planner_client.LocalPlannerClient (generate,
  generate_json with the answer form, .options["seed"], .profile, .model, .practice, .log_path), so checker_trial.py
  and the tree's check call (tree/stations.check, tree/values.py) use it unchanged. For now ONLY checker_trial.py
  makes it (no role takes a llamacpp profile), so nothing else can reach llama.cpp by accident.

The switch (load) - before the first call, and at every model change of a trial (the one-model rule, both engines)
  1. (1.2.0) PINKY'S WORKER MUST ANSWER at GET /card (the user, 2026-12-09: the worker is the manager of Pinky's
     side): the card's memory from nvidia-smi and the SHA-256 of Pinky's preset file and of the router's service
     file. No answer: STOP + flag. Pinky's preset file must be IDENTICAL to data\pinky_setup\llama_presets.ini on
     the ZenBook (same SHA-256), else STOP + flag (copy the file to Pinky and restart the router).
  2. Pinky's worker must be idle (everything is serial).
  3. OLLAMA must have NOTHING loaded (asked at /api/ps); if Ollama holds a model, or answers oddly, or does not
     answer in time: STOP. (1.1.0, the user 2026-12-08 20:04) Ollama NOT RUNNING is fine: when Pinky itself answers
     that nothing listens on Ollama's port (the connection is refused), Ollama holds no model, so the switch goes on
     and says so on screen. Ollama is set aside on Pinky (it no longer starts at boot; CR 106 PART D).
  4. The llama.cpp server must answer in router mode and list this profile's preset (else: STOP, copy the new preset
     file to Pinky and restart the server).
  5. Any OTHER preset that is loaded is unloaded first, and the step waits until it is gone.
  6. (1.2.0) BEFORE the load the card must be EMPTY: memory used at most the desktop share (124 MiB: the user, 2026-12-09 23:35)
     plus 256 MiB. More = something else holds the card (a hand test, a crashed process): STOP + flag.
  7. This preset is loaded (unless it already is) and the step waits until it is loaded.
  8. Exactly ONE preset may be loaded now, and it must be this one; else STOP.
  9. (1.2.0) THE CARD AFTER THE LOAD (the user's per-model floor, 2026-12-09; replaces the single 6,144 MiB floor and
     the router's own memory report, which was always empty): the model's share = memory used minus the desktop
     share. ALWAYS a STOP + flag when it is not above 256 MiB (the model is not on the card). A STOP + flag when it
     is below 80 % of THIS MODEL's own measured figure (card_mib in its model entry), if that figure is still valid:
     its card_stamp must match the model's load settings and the router's service file today. A missing or out of
     date figure is UNKNOWN: the 80 % rule is skipped, and the switch shows the measured figure and the stamp to copy
     into the model entry (a WARNING, recorded; the trial goes on).
  Every switch is shown on screen and written to the log, with its time. Every STOP marked "+ flag" also adds a line
  to data\logs\PINKY_WORKER_ERROR.txt (run_log.py 1.4.0 shows it in RED at the start of every run until the user
  deletes it).

What is sent with every request (and so can be changed for one trial with checker_trial's --setting)
  the system and user text; the answer form as a JSON form (response_format json_schema) or plain JSON; the seed;
  temperature, top_p, top_k, min_p; the tokens allowed: max_tokens = the answer cap (num_predict) + the thinking cap
  (think_budget, with thinking on); thinking OFF = reasoning_effort "none"; thinking ON = reasoning_budget_tokens
  (the cap), plus the cap message and the effort level if the profile has them. The window, the model file and the
  load settings are the PRESET's (fixed at load time).
  The reply: the answer ("content") and the thinking ("reasoning_content") come back apart; finish "length" =
  TRUNCATED, prompt + reply filling the window = CONTEXT_FULL, an empty answer = EMPTY (all three: the answer is
  not usable, the trial goes on). No answer from Pinky, the server refusing, a failed switch: machine problems
  (they STOP a trial; same kinds as the Ollama door).

Usage (from C:\AI\Orchestrator\code):
    python llamacpp_client.py status            what both engines on Pinky have loaded now (asks only; changes nothing)
    python llamacpp_client.py ping PROFILE      the switch for that profile, then one small question; shows the
                                                thinking, the tokens, the speed and what the model holds on the card

CHANGELOG
---------
1.2.0  2026-12-09  CR 113 (roadmap 40 step 1, A32 + A31; design note OKed by the user 23:22): the preset is the
                   profile's MODEL entry (profiles of one model share one load). The card is read from Pinky's
                   worker (GET /card, nvidia-smi) instead of the router's memory report: the worker must answer;
                   Pinky's preset file must match the ZenBook's (SHA-256); the card must be empty before a load; after
                   it, always a STOP when the model is not on the card, and a STOP below 80 % of the model's own
                   figure while its stamp is valid; an unknown figure is shown with the stamp to copy. Those STOPs add
                   a line to data\logs\PINKY_WORKER_ERROR.txt (run_log 1.4.0). "status" shows the card from the
                   worker. The single 6,144 MiB floor (CARD_FLOOR_MIB) is gone.
1.1.0  2026-12-08  CR 107 (the user, 20:04: "ollama not running = fine"): a refused connection to Ollama's port (Pinky
                   answers, nothing listens there) means Ollama is not running and holds nothing - the switch goes on,
                   shows one line and records "ollama": "not running". Ollama holding a model, answering oddly or
                   not answering in time still STOPS. Only the Ollama question reads the refusal: every other call
                   (the llama.cpp server, the worker) behaves as before. "status" shows llama.cpp also when Ollama
                   is not running.
1.0.0  2026-12-08  new (CR 97; the user, 11:25-11:30: "update the profiles and check_trial.py to use llama.cpp").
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

import conductor_config as cfg                                     # noqa: E402
import model_profiles as _MP                                       # noqa: E402   (1.2.0) the preset file's path
import run_log                                                     # noqa: E402   (1.2.0) the Pinky flag
import hashlib                                                     # noqa: E402
from engine import prompt_size                                     # noqa: E402
from local_planner_client import PlannerError, _strip_fences       # noqa: E402

CLIENT_VERSION = "1.2.0"
DOOR_NAME = "llamacpp"
DEFAULT_PORT = 9931                       # llama-server's own default port
DESKTOP_MIB = 124                         # (1.2.0) the desktop's share of the card with llama.cpp running (the user, 2026-12-09 23:35: was 121)
EMPTY_SLACK_MIB = 256                     # (1.2.0) "empty" = at most the desktop share + this; "on the card" = more
CARD_SHARE = 0.80                         # (1.2.0) a load below 80 % of the model's own figure is a STOP (the user)
BUSY = ("loaded", "loading", "unloading")  # a preset in any of these holds (or is about to hold) the card
POLL_SECONDS = 1.0
# the machine kinds a failed switch keeps (tree/planner.MACHINE_KINDS); any other kind becomes MODEL_SWITCH, so a
# failed switch always stops a trial
SWITCH_STOP_KINDS = {"NO_PINKY", "MODEL_MISSING", "WORKER_BUSY", "NETWORK", "SERVER", "BAD_REQUEST", "MODEL_SWITCH"}


def port() -> int:
    return int(getattr(cfg, "LLAMACPP_PORT", DEFAULT_PORT))


# ======================================================================================
# The real connection (replaceable for testing, like local_planner_client's):
#   transport(method, url, body, timeout) -> dict (the JSON answer); raises PlannerError for failures.
# ======================================================================================

def http_transport(method: str, url: str, body: Optional[Dict[str, Any]], timeout: float) -> Dict[str, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data is not None else {})
    who = "Ollama" if ":11434/" in url or url.rstrip("/").endswith(":11434") else "The llama.cpp server"
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", errors="replace")[:2000]
        except Exception:
            detail = ""
        if 500 <= e.code < 600:
            raise PlannerError("SERVER", f"{who} answered HTTP {e.code} at {url}. {detail}")
        raise PlannerError("BAD_REQUEST", f"{who} refused the request (HTTP {e.code}) at {url}. {detail}")
    except Exception as e:
        text = f"{type(e).__name__}: {e}"
        if "timed out" in text.lower() or "timeout" in text.lower():
            raise PlannerError("NETWORK", f"No answer within {timeout:.0f} s from {url}. {text}")
        err = PlannerError("NETWORK", f"No answer from {url}: {text}")
        err.refused = refused(e)           # (1.1.0) the computer answered, but nothing listens on that port
        raise err
    try:
        answer = json.loads(raw) if raw.strip() else {}
    except ValueError:
        raise PlannerError("BAD_ANSWER", f"The answer from {url} is not JSON. Start: {raw[:200]!r}")
    if not isinstance(answer, dict):
        raise PlannerError("BAD_ANSWER", f"The answer from {url} is not a JSON object.")
    return answer


def refused(e: BaseException) -> bool:
    """(1.1.0) True when the connection was REFUSED: the computer answered that nothing listens on that port (so the
    program behind it is not running). A time-out, an unknown address or a computer that is away is NOT a refusal."""
    reason = getattr(e, "reason", e)
    return isinstance(reason, ConnectionRefusedError) or isinstance(e, ConnectionRefusedError)


TRANSPORT: Callable[..., Dict[str, Any]] = http_transport   # the checks put a stand-in server here


def local_presets_sha256() -> str:
    """(1.2.0) SHA-256 of the ZenBook's preset file (data\\pinky_setup\\llama_presets.ini). Raises PlannerError."""
    path = _MP.presets_path(cfg.MODEL_PROFILES)
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as e:
        raise PlannerError("MODEL_SWITCH", f"The preset file {path} cannot be read ({e}): make it with  python "
                                           "model_profiles.py --llama-presets  and copy it to Pinky.")


def pinky_flag(text: str) -> None:
    """(1.2.0) One line in data\\logs\\PINKY_WORKER_ERROR.txt (run_log shows it in red at the start of every run).
    Never raises: the STOP itself is what matters."""
    try:
        flag = Path(run_log.PINKY_FLAG)
        flag.parent.mkdir(parents=True, exist_ok=True)
        with open(flag, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}  {text}\n")
    except Exception:
        pass


def flagged(kind: str, message: str) -> PlannerError:
    """(1.2.0) A STOP that also raises the Pinky flag."""
    pinky_flag(f"{kind}: {message}")
    err = PlannerError(kind, message + f"  (Written to {run_log.PINKY_FLAG}: delete it once Pinky is fixed.)")
    err.flagged = True
    return err


def status_of(entry: Dict[str, Any]) -> str:
    st = entry.get("status")
    return str((st.get("value") if isinstance(st, dict) else st) or "").lower()


# ======================================================================================
# The client
# ======================================================================================

class LlamaCppClient:
    def __init__(self, profile, hosts=None, transport: Optional[Callable[..., Dict[str, Any]]] = None,
                 log_path: Optional[Path] = None, say: Callable[[str], None] = print,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic):
        if not getattr(profile, "is_llamacpp", False):
            raise PlannerError("BAD_PROFILE", f"Profile '{profile.name}' is a {profile.provider} profile; the llama.cpp "
                                              "door needs a llamacpp profile.")
        self.profile = profile
        self.hosts = tuple(hosts or cfg.PINKY_HOSTS)
        self.port = port()
        self.ollama_port = int(cfg.OLLAMA_PORT)
        self.worker_port = int(cfg.PINKY_PORT)
        self.num_ctx = int(profile.num_ctx)
        self.num_predict = int(profile.num_predict)
        self.think = bool(profile.think)
        self.timeout = float(profile.timeout)
        self.chars_per_token = float(profile.chars_per_token)
        self.options: Dict[str, Any] = {}             # the seed (set per repeat) and trial-only extras
        self.transport = transport or TRANSPORT
        self.practice = False
        self.log_path = Path(log_path) if log_path else None
        self.say = say
        self.sleep = sleep
        self.clock = clock
        self.host: Optional[str] = None
        self.calls_sent = 0
        self.door = DOOR_NAME
        self.switch: Optional[Callable[[], None]] = self.load     # run once before the first call (as LocalPlannerClient)
        self.switch_step: Optional[Callable[[], None]] = self.load
        self.last_switch: Dict[str, Any] = {}

    @property
    def model(self) -> str:
        return self.profile.model

    @property
    def preset(self) -> str:
        return self.profile.preset

    def _url(self, path: str, port_no: Optional[int] = None) -> str:
        return f"http://{self.host}:{port_no or self.port}{path}"

    # ---- finding the server ---------------------------------------------------------------------------------
    def find(self) -> str:
        """The first address where the llama.cpp server answers in router mode. Raises PlannerError."""
        if self.host:
            return self.host
        reasons = []
        for host in self.hosts:
            try:
                listing = self.transport("GET", f"http://{host}:{self.port}/models", None,
                                         float(cfg.HEARTBEAT_PING_TIMEOUT) + 3.0)
            except PlannerError as e:
                reasons.append(f"{host}: {e.kind}: {e.message}")
                continue
            if not isinstance(listing.get("data"), list):
                raise PlannerError("NO_PINKY", f"The server at {host}:{self.port} answered, but not as a llama.cpp "
                                               "router (no model list). Start it with --models-preset (see "
                                               "llamacpp_client.py).")
            self.host = host
            return host
        raise PlannerError("NO_PINKY", "The llama.cpp server did not answer on any address (is it started on "
                                       f"Pinky, port {self.port}?):\n    " + "\n    ".join(reasons))

    def check_worker_idle(self) -> None:
        """Serial rule: refuse while Pinky's worker runs a coding attempt."""
        try:
            health = self.transport("GET", self._url("/health", self.worker_port), None,
                                    float(cfg.HEARTBEAT_PING_TIMEOUT))
        except PlannerError:
            return                                      # no worker answering = no coding attempt running
        if health.get("busy"):
            raise PlannerError("WORKER_BUSY", "Pinky's worker is running a coding attempt. Everything is serial: "
                                              "wait until it has finished and run again.")

    def worker_card(self) -> Dict[str, Any]:
        """(1.2.0) GET /card from Pinky's worker: {used_mib, total_mib, presets_sha256, service_sha256}. The worker
        must answer (the user, 2026-12-09): no answer or an odd answer = STOP + flag."""
        try:
            card = self.transport("GET", self._url("/card", self.worker_port), None,
                                  float(cfg.HEARTBEAT_PING_TIMEOUT) + 20.0)
        except PlannerError as e:
            raise flagged("MODEL_SWITCH", f"Pinky's worker did not answer GET /card ({e.kind}): the card cannot be "
                                          f"checked, so nothing is loaded. Is the worker R1.4.0 running? {e.message}")
        ok = (isinstance(card.get("used_mib"), (int, float)) and isinstance(card.get("total_mib"), (int, float))
              and not isinstance(card.get("used_mib"), bool) and card.get("total_mib", 0) > 0)
        if not ok or card.get("error"):
            raise flagged("MODEL_SWITCH", "Pinky's worker could not read the card"
                          + (f": {card.get('error')}" if card.get("error") else f" (answer {json.dumps(card)[:200]})")
                          + ". Check nvidia-smi on Pinky.")
        return card

    def models(self) -> List[Dict[str, Any]]:
        listing = self.transport("GET", self._url("/models"), None, float(cfg.MODEL_CHECK_TIMEOUT))
        data = listing.get("data")
        if not isinstance(data, list):
            raise PlannerError("BAD_ANSWER", "The llama.cpp server's model list has no 'data' part.")
        return [m for m in data if isinstance(m, dict)]

    def ollama_loaded(self) -> List[str]:
        """What OLLAMA has loaded now. No answer = a machine stop (the user's two-engine check, 2026-12-07).
        (1.1.0) Ollama NOT RUNNING (the connection refused) = nothing loaded: self.ollama_state becomes "not running"."""
        self.ollama_state = "asked"
        try:
            ps = self.transport("GET", self._url("/api/ps", self.ollama_port), None, float(cfg.MODEL_CHECK_TIMEOUT))
        except PlannerError as e:
            if getattr(e, "refused", False):
                self.ollama_state = "not running"
                return []
            raise PlannerError("MODEL_SWITCH", f"Ollama did not answer ({e.kind}): both engines are checked before "
                                               f"a llama.cpp model is loaded. {e.message}")
        self.ollama_state = "running"
        return [str(m.get("name") or m.get("model") or "?") for m in (ps.get("models") or []) if isinstance(m, dict)]

    def _wait(self, name: str, want_busy: bool, limit: float) -> Dict[str, Any]:
        """Poll the model list until the preset is loaded (want_busy) or gone. Returns its entry."""
        start = self.clock()
        while True:
            entry = next((m for m in self.models() if m.get("id") == name), {})
            st = status_of(entry)
            if want_busy and st == "loaded":
                return entry
            if not want_busy and st not in BUSY:
                return entry
            if want_busy and st not in ("loading", "loaded"):
                raise PlannerError("MODEL_SWITCH", f"The llama.cpp server did not load '{name}' (status "
                                                   f"'{st or 'unknown'}'). Its terminal on Pinky shows why.")
            if self.clock() - start > limit:
                raise PlannerError("MODEL_SWITCH", f"'{name}' was not {'loaded' if want_busy else 'unloaded'} within "
                                                   f"{limit:.0f} s (status '{st}').")
            self.sleep(POLL_SECONDS)

    # ---- the switch -----------------------------------------------------------------------------------------
    def load(self) -> Dict[str, Any]:
        """Make the llama.cpp server hold exactly this profile's preset, with Ollama empty. Raises PlannerError
        (MODEL_SWITCH and the other machine kinds stop a trial). Returns the switch record."""
        started = self.clock()
        record: Dict[str, Any] = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "door": DOOR_NAME,
                                  "purpose": "switch", "profile": self.profile.name, "preset": self.preset,
                                  "model": self.model, "unloaded": [], "loaded_already": False, "card_mib": None,
                                  "card_before_mib": None, "card_expected_mib": None, "card_stamp": "",
                                  "warning": "", "error": ""}
        model = self.profile.llama_model
        try:
            host = self.find()
            record["host"] = host
            card = self.worker_card()                    # (1.2.0) the worker must answer, before anything else
            mine = local_presets_sha256()
            record["presets_sha256"] = mine[:12]
            if card.get("presets_sha256") != mine:
                raise flagged("MODEL_SWITCH", "Pinky's preset file is not the ZenBook's (SHA-256 "
                              f"{str(card.get('presets_sha256') or 'none')[:12]} on Pinky, {mine[:12]} here): copy "
                              "data\\pinky_setup\\llama_presets.ini to Pinky and restart the router.")
            service = str(card.get("service_sha256") or "")
            record["service_sha256"] = service[:12]
            self.check_worker_idle()
            held = self.ollama_loaded()
            record["ollama"] = self.ollama_state
            if self.ollama_state == "not running":
                self.say("  [llama.cpp] Ollama is not running on Pinky (nothing listens on its port): it holds no model")
            if held:
                raise PlannerError("MODEL_SWITCH", f"Ollama has {', '.join(held)} loaded. One model at a time, on both "
                                                   f"engines: on Pinky run  ollama stop {held[0]}  and start again.")
            listing = self.models()
            ids = [m.get("id") for m in listing]
            if self.preset not in ids:
                raise PlannerError("MODEL_MISSING", f"The llama.cpp server has no preset '{self.preset}' (it has: "
                                                    f"{', '.join(str(i) for i in ids) or 'none'}). Make the preset "
                                                    "file (python model_profiles.py --llama-presets), copy it to "
                                                    "Pinky and restart the server.")
            for m in listing:
                if m.get("id") != self.preset and status_of(m) in BUSY:
                    self.say(f"  [llama.cpp] unloading {m.get('id')} first (one model at a time)")
                    self.transport("POST", self._url("/models/unload"), {"model": m.get("id")},
                                   float(cfg.MODEL_CHECK_TIMEOUT))
                    self._wait(str(m.get("id")), False, float(cfg.MODEL_UNLOAD_TIMEOUT))
                    record["unloaded"].append(m.get("id"))
            mine_entry = next(m for m in listing if m.get("id") == self.preset)
            if status_of(mine_entry) == "loaded":
                record["loaded_already"] = True
                entry = mine_entry
            else:
                before = self.worker_card()               # (1.2.0) the card must be empty before a load
                held_mib = float(before["used_mib"]) - DESKTOP_MIB
                record["card_before_mib"] = round(held_mib, 1)
                if held_mib > EMPTY_SLACK_MIB:
                    raise flagged("MODEL_SWITCH", f"Before loading {self.preset} the card already holds {held_mib:.0f} "
                                  f"MiB above the desktop share ({before['used_mib']:.0f} of {before['total_mib']:.0f} "
                                  "MiB used) with no model loaded: something else holds it (a hand test, a crashed "
                                  "process). Look at nvidia-smi on Pinky.")
                self.say(f"  [llama.cpp] loading {self.preset} ({self.model}) on {host} ...")
                if status_of(mine_entry) != "loading":
                    self.transport("POST", self._url("/models/load"), {"model": self.preset},
                                   float(cfg.MODEL_CHECK_TIMEOUT))
                entry = self._wait(self.preset, True, float(cfg.MODEL_LOAD_TIMEOUT))
            now = self.models()
            busy = [str(m.get("id")) for m in now if status_of(m) in BUSY]
            if busy != [self.preset]:
                raise PlannerError("MODEL_SWITCH", f"After loading {self.preset} the llama.cpp server holds "
                                                   f"{', '.join(busy) or 'nothing'}; exactly one model must be loaded.")
            after = self.worker_card()                    # (1.2.0) the card after the load, from nvidia-smi
            mib = round(float(after["used_mib"]) - DESKTOP_MIB, 1)
            record["card_mib"] = mib
            if mib <= EMPTY_SLACK_MIB:
                raise flagged("MODEL_SWITCH", f"{self.preset} put only {mib:.0f} MiB on the graphics card (above the "
                              "desktop share): it is not on the card (the processor's memory, or a driver problem). "
                              "Stopped.")
            stamp = model.stamp_for(service) if model else ""
            record["card_stamp"] = stamp
            expected = model.expected_mib(service) if model else None
            record["card_expected_mib"] = expected
            if expected is not None and mib < CARD_SHARE * expected:
                raise flagged("MODEL_SWITCH", f"{self.preset} put {mib:.0f} MiB on the graphics card, below 80 % of "
                              f"its own figure ({expected:.0f} MiB, floor {CARD_SHARE * expected:.0f}): it landed "
                              "mostly outside the card. Stopped.")
            if expected is None:
                why = ("never measured" if not model or model.card_mib is None
                       else "measured with other load settings or another router service file")
                record["warning"] = (f"the card figure of {self.preset} is unknown ({why}): this load put {mib:.0f} MiB "
                                     f"on the card. Put  \"card_mib\": {mib:.0f}, \"card_stamp\": \"{stamp}\"  in its "
                                     "model entry (data\\model_profiles.json)")
                self.say(f"  [llama.cpp] WARNING: {record['warning']}")
            record["seconds"] = round(self.clock() - started, 1)
            self.say(f"  [llama.cpp] {self.preset} is the one model loaded"
                     + (" (it was already loaded)" if record["loaded_already"] else f" ({record['seconds']:.0f} s)")
                     + f"; {mib:.0f} MiB on the card"
                     + (f" (its own figure {expected:.0f} MiB)" if expected is not None else ""))
            return record
        except PlannerError as e:
            record["error"] = f"{e.kind}: {e.message}"
            record["seconds"] = round(self.clock() - started, 1)
            if e.kind not in SWITCH_STOP_KINDS:          # e.g. an odd answer: still a failed switch, never "go on"
                raise PlannerError("MODEL_SWITCH", f"the switch to {self.preset} failed ({e.kind}): {e.message}")
            raise
        finally:
            self.last_switch = record
            self._log(record)

    # ---- logging --------------------------------------------------------------------------------------------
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
    def body(self, system: str, prompt: str, json_mode: bool, form: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """The request exactly as sent (the checks read it)."""
        p = self.profile
        body: Dict[str, Any] = {
            "model": self.preset,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": p.reply_cap,
            "temperature": p.temperature,
        }
        for key in ("top_p", "top_k", "min_p"):
            if getattr(p, key) is not None:
                body[key] = getattr(p, key)
        if self.think:
            body["reasoning_budget_tokens"] = int(p.think_budget)
            if p.think_budget_message:
                body["reasoning_budget_message"] = p.think_budget_message
            if p.effort:
                body["reasoning_effort"] = p.effort
        else:
            body["reasoning_effort"] = "none"
        for key, value in self.options.items():         # the seed, and trial-only extras (presence_penalty)
            if value is not None:
                body[key] = int(value) if key == "seed" else value
        if form:
            from engine.schemas import for_ollama
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": str(form.get("title") or "answer")[:60],
                                                       "schema": for_ollama(form)}}
        elif json_mode:
            body["response_format"] = {"type": "json_object"}
        return body

    def generate(self, system: str, prompt: str, purpose: str = "", json_mode: bool = True,
                 temperature: Optional[float] = None, max_tokens: Optional[int] = None,
                 form: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Returns {text, thinking, finish_reason, prompt_tokens, output_tokens, seconds, tries, model} like the
        Ollama door. temperature and max_tokens are accepted (same calls) but the profile's settings are used; the
        values asked for are written into the log."""
        alarm = prompt_size.check_prompt(system, prompt, purpose)
        if alarm.message and form:
            self.say(f"  [llama.cpp] {alarm.message}")
        estimate = int((len(system) + len(prompt)) / self.chars_per_token)
        cap = self.profile.reply_cap
        if estimate + cap > self.num_ctx:
            raise PlannerError("PROMPT_TOO_LARGE", f"{purpose or 'request'}: about {estimate} tokens of prompt + "
                                                   f"{cap} for the reply (thinking included) do not fit the "
                                                   f"{self.num_ctx}-token window. Nothing was sent.")
        if self.switch is not None:
            switch, self.switch = self.switch, None
            switch()
        host = self.find()
        self.check_worker_idle()
        body = self.body(system, prompt, json_mode, form)
        self.calls_sent += 1
        sent_at = datetime.datetime.now().isoformat(timespec="seconds")
        think_label = (f"on (cap {self.profile.think_budget})" if self.think else "off")
        self.say(f"  [llama.cpp] {self.preset} on {host}: {purpose or 'request'} (thinking {think_label}, "
                 f"up to {self.timeout:.0f} s) ...")
        started = self.clock()
        answer: Dict[str, Any] = {}
        error: Optional[PlannerError] = None
        try:
            answer = self.transport("POST", self._url("/v1/chat/completions"), body, self.timeout)
        except PlannerError as e:
            error = e
        except Exception as e:
            error = PlannerError("NETWORK", f"{type(e).__name__}: {e}")
        secs = round(self.clock() - started, 2)
        choices = answer.get("choices") if isinstance(answer.get("choices"), list) else []
        choice = choices[0] if choices and isinstance(choices[0], dict) else {}
        message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
        text = str(message.get("content") or "")
        thinking = str(message.get("reasoning_content") or "")
        finish = str(choice.get("finish_reason") or "")
        usage = answer.get("usage") if isinstance(answer.get("usage"), dict) else {}
        p_tok = int(usage.get("prompt_tokens") or 0)
        o_tok = int(usage.get("completion_tokens") or 0)
        timings = answer.get("timings") if isinstance(answer.get("timings"), dict) else {}
        if error is None and answer and not message:
            error = PlannerError("BAD_ANSWER", "The llama.cpp server's answer has no 'message' part.")
        if error is None and finish == "length":
            error = PlannerError("TRUNCATED", f"The reply hit the {cap}-token limit and is cut off (thinking "
                                              f"{len(thinking)} characters, answer {len(text)}).")
        if error is None and p_tok + o_tok >= self.num_ctx:
            error = PlannerError("CONTEXT_FULL", f"Prompt ({p_tok}) + reply ({o_tok}) tokens filled the {self.num_ctx}"
                                                 "-token window.")
        if error is None and not text.strip():
            error = PlannerError("EMPTY", f"The answer was empty (finish reason {finish or 'unknown'}; thinking "
                                          f"{len(thinking)} characters).")
        self._log({"time": sent_at, "door": DOOR_NAME, "purpose": purpose, "model": self.model, "preset": self.preset,
                   "host": host, "try": 1, "seconds": secs, "system": system, "prompt": prompt, "thinking": thinking,
                   "reply": text, "finish_reason": finish, "prompt_tokens": p_tok, "output_tokens": o_tok,
                   "num_ctx": self.num_ctx, "reply_cap": cap, "think": self.think,
                   "think_budget": self.profile.think_budget if self.think else None,
                   "sent": {k: v for k, v in body.items() if k not in ("messages", "response_format")},
                   "timings": timings, "prompt_alarm": alarm.level, "form": (form or {}).get("title", ""),
                   "practice": False, "asked_temperature": temperature, "asked_max_tokens": max_tokens,
                   "profile": self.profile.name, "profile_settings": self.profile.settings(),
                   "error": f"{error.kind}: {error.message}" if error else ""})
        if error is not None:
            self.say(f"  [llama.cpp] {self.preset}: {error.kind} after {secs:.0f} s")
            raise error
        speed = timings.get("predicted_per_second")
        self.say(f"  [llama.cpp] {self.preset}: answered in {secs:.0f} s ({p_tok} prompt tokens, {o_tok} reply "
                 f"tokens with the thinking, thinking {len(thinking)} characters"
                 + (f", {float(speed):.1f} tokens/s" if isinstance(speed, (int, float)) else "") + ")")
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
# status and ping (by hand)
# ======================================================================================

def describe_engines(transport=None, hosts=None, say=print) -> int:
    """What both engines hold now. Asks only."""
    t = transport or TRANSPORT
    for host in tuple(hosts or cfg.PINKY_HOSTS):
        try:
            ps = t("GET", f"http://{host}:{cfg.OLLAMA_PORT}/api/ps", None, float(cfg.MODEL_CHECK_TIMEOUT))
            held = [str(m.get("name") or m.get("model")) for m in (ps.get("models") or []) if isinstance(m, dict)]
            say(f"Ollama at {host}: {', '.join(held) if held else 'nothing loaded'}")
        except PlannerError as e:
            if not getattr(e, "refused", False):
                say(f"Ollama at {host}: no answer ({e.kind})")
                continue
            say(f"Ollama at {host}: not running")              # (1.1.0) set aside; llama.cpp is still asked
        try:
            listing = t("GET", f"http://{host}:{port()}/models", None, float(cfg.MODEL_CHECK_TIMEOUT))
        except PlannerError as e:
            say(f"llama.cpp at {host}:{port()}: no answer ({e.kind})")
            return 1
        for m in listing.get("data") or []:
            if isinstance(m, dict):
                say(f"llama.cpp preset {m.get('id')}: {status_of(m) or '?'}")
        try:                                                    # (1.2.0) the card, from Pinky's worker
            card = t("GET", f"http://{host}:{cfg.PINKY_PORT}/card", None, float(cfg.MODEL_CHECK_TIMEOUT) + 20.0)
            say(f"the card (Pinky's worker, nvidia-smi): {card.get('used_mib')} of {card.get('total_mib')} MiB used "
                f"(the desktop's share is about {DESKTOP_MIB} MiB)")
        except PlannerError as e:
            say(f"the card: Pinky's worker did not answer GET /card ({e.kind})")
        return 0
    return 1


def ping(profile_name: str) -> int:
    import model_profiles as MP
    try:
        profile = cfg.MODEL_PROFILES.profile(profile_name)
    except MP.ProfileError as e:
        print(f"PING FAILED  {e}")
        return 1
    if not profile.is_llamacpp:
        print(f"PING FAILED  '{profile.name}' is a {profile.provider} profile; this door is for llamacpp profiles.")
        return 1
    print(f"llamacpp_client {CLIENT_VERSION} ping   {profile.one_line()}")
    log = cfg.TOOLS_DIR / "llamacpp_ping_log.jsonl"
    try:
        client = LlamaCppClient(profile, log_path=log)
        client.switch = None
        client.load()
        t0 = time.monotonic()
        data = client.generate_json("You answer with one JSON object and nothing else.",
                                    'Reply with exactly this JSON: {"reply": "pong"}', purpose="ping")
        print(f"  reply {json.dumps(data)}  ({time.monotonic() - t0:.1f} s)")
        if not (isinstance(data, dict) and data.get("reply") == "pong"):
            print("  WARNING: the reply is valid JSON but not the expected content.")
        print(f"  full log (with the thinking text): {log}")
        print("\nPING PASSED")
        return 0
    except PlannerError as e:
        print(f"\nPING FAILED  [{e.kind}] {e.message}")
        return 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        sys.exit(describe_engines())
    if len(sys.argv) > 2 and sys.argv[1] == "ping":
        import run_log
        sys.exit(run_log.run("llamacpp_client", lambda: ping(sys.argv[2])))
    print(__doc__)
    sys.exit(2)

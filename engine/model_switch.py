r"""engine/model_switch.py - the MODEL-SWITCH STEP: make Ollama on Pinky hold exactly the model a profile asks for.

VERSION 1.0.1  (new in CR 53: backlog A3 "model-switch step"; 1.0.1 independent review: wait for the unload)

Why
  The one-loaded-model rule (rules.md): never two LLMs loaded on Pinky. Before this step the orchestrator only
  checked the coder and let Ollama swap models on its own. Now, at the start of a run and on every model change, the
  orchestrator does the switch itself, in fixed steps, and writes down what happened:

    1. ASK     which models Ollama holds (/api/ps).
    2. UNLOAD  every model that is not the one wanted - and the wanted one too when it was loaded with another
               window size (num_ctx), because then the next request would reload it anyway (keep_alive 0).
    3. CHECK   that nothing is left loaded. Ollama frees a model a moment after it answers the unload, so the
               step asks again once a second, up to MODEL_UNLOAD_TIMEOUT. Still there = STOP (two models would be
               loaded).
    4. LOAD    the wanted model with the profile's window size (keep_alive -1 = stays loaded), and time it.
    5. CHECK   that exactly ONE model is loaded and it is the wanted one. Anything else = STOP.
    6. CHECK   how much of it is on the graphics card. 0% = the known after-boot fault: STOP (from CR 45).

  The answer is a SwitchResult: ok or not, one line for the screen, and a record (what was loaded before, what was
  unloaded, the load time, the share on the card) for the run's log and the database.
  A cloud (gemini) profile needs no switch: the answer is ok at once.

  Ollama's /api/ps shows a loaded model's window size as 'context_length' (newer Ollama). When it does not show it,
  the step cannot tell the window size and keeps the loaded model (the next request reloads it if needed).

  python switch_model.py <profile> runs this step by hand.

CHANGELOG
---------
1.0.1  2026-12-04  independent review (before CR 53 was applied): step 3 waits for the unload to finish (asks
                   'ollama ps' once a second, up to unload_timeout) instead of asking once. Real Ollama answers
                   keep_alive 0 at once and frees the model a moment later, so a single question could see the old
                   model still listed and STOP a switch that was going fine. The old-worker stop message also
                   says where the Pinky steps are and that the stop is expected until then.
1.0.0  2026-12-04  new (CR 53).
"""

import json
import time
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Sequence

SWITCH_VERSION = "1.0.1"


def http_json(method: str, url: str, body: Optional[Dict[str, Any]], timeout: float) -> Dict[str, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data is not None else {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        answer = json.loads(resp.read().decode("utf-8", errors="replace"))
    return answer if isinstance(answer, dict) else {}


def _names_of(entry: Dict[str, Any]) -> set:
    return {str(entry.get("name") or ""), str(entry.get("model") or "")} - {""}


def same_model(entry: Dict[str, Any], model: str) -> bool:
    """Ollama may add ':latest' to a name without a tag."""
    wanted = {model, model if ":" in model else model + ":latest"}
    return bool(_names_of(entry) & wanted)


def entry_name(entry: Dict[str, Any]) -> str:
    return str(entry.get("name") or entry.get("model") or "?")


class SwitchResult:
    def __init__(self, ok: bool, message: str, record: Dict[str, Any]):
        self.ok = ok
        self.message = message
        self.record = record

    def __iter__(self):            # so  ok, message = switch_model(...)  also works
        yield self.ok
        yield self.message


def switch_model(profile, hosts: Sequence[str], ollama_port: int, ask_timeout: float, load_timeout: float,
                 unload_timeout: float, say: Callable[[str], None] = print,
                 transport: Callable[..., Dict[str, Any]] = http_json,
                 sleep: Callable[[float], None] = time.sleep) -> SwitchResult:
    """Make Ollama on Pinky hold exactly this profile's model, at its window size. Never raises for Ollama trouble."""
    record: Dict[str, Any] = {"profile": profile.name, "provider": profile.provider, "model": profile.model,
                              "num_ctx": profile.num_ctx, "loaded_before": [], "unloaded": [], "loaded": False,
                              "load_seconds": 0.0, "gpu_share": None, "host": "", "switch_version": SWITCH_VERSION}

    def stop(reason: str) -> SwitchResult:
        record["stopped"] = reason
        return SwitchResult(False, reason, record)

    if not profile.is_local:
        return SwitchResult(True, f"{profile.name}: {profile.model} is a cloud model; no switch on Pinky is needed.",
                            record)

    # 1. ASK -------------------------------------------------------------------------------------------------
    host, ps, problems = None, None, []
    for h in hosts:
        try:
            ps = transport("GET", f"http://{h}:{ollama_port}/api/ps", None, ask_timeout)
            host = h
            break
        except Exception as e:
            problems.append(f"{h}: {type(e).__name__}: {e}")
    if host is None:
        return stop("Ollama on Pinky did not answer on any address, so the model could not be switched:\n    "
                    + "\n    ".join(problems))
    record["host"] = host
    base = f"http://{host}:{ollama_port}"

    def loaded_now() -> List[Dict[str, Any]]:
        answer = transport("GET", base + "/api/ps", None, ask_timeout)
        return [m for m in (answer.get("models") or []) if isinstance(m, dict)]

    before = [m for m in (ps.get("models") or []) if isinstance(m, dict)]
    record["loaded_before"] = [{"model": entry_name(m), "context_length": m.get("context_length")} for m in before]

    # 2. UNLOAD what does not fit ----------------------------------------------------------------------------
    keep = None
    for m in before:
        ctx = m.get("context_length")
        if keep is None and same_model(m, profile.model) and (ctx is None or int(ctx) == int(profile.num_ctx)):
            keep = m
    to_unload = [m for m in before if m is not keep]
    for m in to_unload:
        name = entry_name(m)
        why = ("the same model with another window size "
               f"({m.get('context_length')} instead of {profile.num_ctx})" if same_model(m, profile.model)
               else "another model")
        say(f"Model switch: unloading {name} ({why}) ...")
        try:
            transport("POST", base + "/api/generate", {"model": name, "keep_alive": 0}, unload_timeout)
        except Exception as e:
            return stop(f"Ollama on Pinky could not unload {name}: {type(e).__name__}: {e}")
        record["unloaded"].append(name)

    # 3. CHECK nothing else is left ---------------------------------------------------------------------------
    # (1.0.1, review) Ollama answers an unload at once and frees the model a moment later, so 'ollama ps' can
    # still list it for a second or two: ask again once a second until it is gone, at most unload_timeout seconds.
    if to_unload:
        deadline = time.monotonic() + max(1.0, float(unload_timeout))
        while True:
            try:
                left = [m for m in loaded_now() if not (keep is not None and same_model(m, profile.model))]
            except Exception as e:
                return stop(f"Ollama on Pinky did not answer after the unload: {type(e).__name__}: {e}")
            if not left or time.monotonic() >= deadline:
                break
            sleep(1.0)
        if left:
            return stop("After the unload Ollama still holds " + ", ".join(entry_name(m) for m in left)
                        + f" (waited {unload_timeout:.0f} s). Two models must never be loaded: nothing was loaded. "
                        "Look at 'ollama ps' on Pinky.")

    # 4. LOAD ------------------------------------------------------------------------------------------------
    if keep is None:
        say(f"Model switch: loading {profile.model} for profile {profile.name} (window {profile.num_ctx}). "
            "This can take a minute or more ...")
        started = time.monotonic()
        try:
            transport("POST", base + "/api/generate",
                      {"model": profile.model, "keep_alive": -1, "options": {"num_ctx": profile.num_ctx}},
                      load_timeout)
        except Exception as e:
            return stop(f"Ollama on Pinky could not load {profile.model}: {type(e).__name__}: {e}")
        record["loaded"] = True
        record["load_seconds"] = round(time.monotonic() - started, 1)

    # 5. CHECK exactly one, the right one -------------------------------------------------------------------
    try:
        now = loaded_now()
    except Exception as e:
        return stop(f"Ollama on Pinky did not answer after the load: {type(e).__name__}: {e}")
    if len(now) > 1:
        return stop("Ollama now holds MORE THAN ONE model (" + ", ".join(entry_name(m) for m in now)
                    + "). The one-loaded-model rule is broken: the run stops. Look at 'ollama ps' on Pinky.")
    if not now or not same_model(now[0], profile.model):
        return stop(f"Ollama was asked to load {profile.model}, but it is not listed as loaded"
                    + (f" (it holds {entry_name(now[0])})." if now else "."))
    entry = now[0]

    # 6. CHECK the graphics card ----------------------------------------------------------------------------
    size = int(entry.get("size") or 0)
    vram = int(entry.get("size_vram") or 0)
    share = (100.0 * vram / size) if size else 0.0
    record["gpu_share"] = round(share, 1)
    line = (f"{profile.name} = {profile.model}, window {profile.num_ctx}: Ollama reports {size / 1e9:.1f} GB, "
            f"{share:.0f}% on the graphics card")
    if record["loaded"]:
        line += f"; loaded in {record['load_seconds']:.0f} s"
    else:
        line += "; it was already loaded"
    if record["unloaded"]:
        line += f"; unloaded first: {', '.join(record['unloaded'])}"
    if vram <= 0:
        return stop(line + " - NOTHING is on the graphics card (all on the CPU). This is the known after-boot "
                    "fault: restart the Ollama service on Pinky, then run again.")
    return SwitchResult(True, line + ".", record)


def log_switch(record: Dict[str, Any], ok: bool, message: str, where: str, folder) -> None:
    """Append one line to <folder>\\model_switch_log.jsonl (the data folder's tools\\). Never fails the caller."""
    try:
        import datetime
        from pathlib import Path
        path = Path(folder) / "model_switch_log.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(record, ok=ok, message=message, where=where,
                                    time=datetime.datetime.now().isoformat(timespec="seconds")),
                               ensure_ascii=False) + "\n")
    except Exception:
        pass


def check_worker(hosts: Sequence[str], worker_port: int, timeout: float,
                 transport: Callable[..., Dict[str, Any]] = http_json):
    """Before a run: does Pinky's worker take the model settings from the conductor (worker R1.5.0, CR 53)?
    An older worker would quietly use its own model and settings. Returns (ok, line). A worker that does not
    answer is left to the run's own search for Pinky (ok, with a note)."""
    for h in hosts:
        try:
            health = transport("GET", f"http://{h}:{worker_port}/health", None, timeout)
        except Exception:
            continue
        version = str(health.get("worker_version") or "?")
        if health.get("model_settings_from_conductor") is True:
            approved = health.get("approved_models")
            extra = f"; approved models: {', '.join(approved)}" if isinstance(approved, list) else ""
            return True, f"Pinky's worker {version} takes the model settings from the conductor{extra}."
        return False, (f"Pinky's worker is version {version}, which does not take the model settings from the "
                       "conductor: it would quietly use its own model and settings. Install the CR 53 worker files "
                       "on Pinky first (pinky_worker.py, pinky_engine.py, pinky_settings.py, approved_models.json; "
                       "the steps are in pinky_commands_cr53.txt). Until then this stop is expected and harmless.")
    return True, "Pinky's worker did not answer yet (the run looks for it next)."

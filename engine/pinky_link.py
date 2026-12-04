r"""engine/pinky_link.py - part of the run engine (run_engine.py): finding Pinky (LAN, then Tailscale) and sending it one try.

VERSION 1.2.0  (practice mode, CR 55; 1.1.0 model check before a run, CR 45; 1.0.0 2026-11-28: split out of run_engine.py 1.6.0 word for word)

CHANGELOG
---------
1.2.0  2026-12-04  PRACTICE MODE (CR 55; roadmap.md section 39.11): when conductor_config.PRACTICE_SCRIPT is set (the
                   Windows variable ORCHESTRATOR_PRACTICE), find_pinky() answers "practice", post_attempt() answers
                   from the practice script (engine/practice_link.py) and check_coder_model() passes without asking
                   Ollama. Nothing is sent to Pinky. With practice mode off (the normal case) nothing changed.
1.1.0  2026-12-03  NEW check_coder_model() (CR 45, the user's request): before a run, ask Ollama on Pinky which model
                   is loaded (/api/ps); load the coder model with the worker's own settings if it is not; then read
                   how much of it Ollama reports on the graphics card (size_vram of size). 0% on the card = the
                   known after-boot fault (all on the CPU): the run must stop. Nothing else changed.
1.0.0  2026-11-28  split out of run_engine.py 1.6.0 word for word; no behaviour change.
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
from engine import practice_link

def _get_json(url: str, timeout: float) -> Dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))

def find_pinky(hosts, port: int, timeout: float) -> Tuple[Optional[str], str]:
    """Try each address in order. Returns (host, "") or (None, reason)."""
    if practice_link.is_on():                                              # (1.2.0) practice mode: no Pinky
        return practice_link.HOST, ""
    reasons = []
    for host in hosts:
        try:
            data = _get_json(f"http://{host}:{port}/health", timeout)
        except Exception as e:
            reasons.append(f"{host}: {type(e).__name__}: {e}")
            continue
        if data.get("busy"):
            return None, (f"Pinky answered at {host} but is busy with another attempt. Wait until it has "
                          "finished (at most 5 minutes) and run again.")
        return host, ""
    return None, "Pinky's worker did not answer on any address:\n    " + "\n    ".join(reasons)

def post_attempt(host: str, port: int, payload: Dict[str, Any], timeout: float) -> Dict[str, Any]:
    """Send one try. Network trouble becomes an INFRA_ERROR answer (never an exception, except Ctrl+C)."""
    if practice_link.is_on():                                              # (1.2.0) practice mode: the script answers
        return practice_link.worker_answer(payload)
    req = urllib.request.Request(
        f"http://{host}:{port}/run_task",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
    except KeyboardInterrupt:
        raise
    except Exception as e:
        return {"status": "INFRA_ERROR", "error_kind": "NETWORK",
                "message": f"No usable answer from Pinky at {host}:{port}: {type(e).__name__}: {e}"}
    if not isinstance(body, dict) or body.get("status") not in ("SUCCESS", "FAILED", "INFRA_ERROR"):
        return {"status": "INFRA_ERROR", "error_kind": "BAD_ANSWER",
                "message": "Pinky's answer was not in the expected form."}
    return body


# ------------------------------------------------------------------ (1.1.0) the model check before a run (CR 45)
def _post_json(url: str, body: Dict[str, Any], timeout: float) -> Dict[str, Any]:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _loaded_entry(ps: Dict[str, Any], model: str) -> Optional[Dict[str, Any]]:
    """The /api/ps entry of this model, or None. Ollama may add ':latest' to a name without a tag."""
    wanted = {model, model if ":" in model else model + ":latest"}
    for m in ps.get("models") or []:
        if m.get("name") in wanted or m.get("model") in wanted:
            return m
    return None


def check_coder_model(hosts, ollama_port: int, model: str, num_ctx: int,
                      ask_timeout: float, load_timeout: float, say: Callable[[str], None] = print) -> Tuple[bool, str]:
    """Before a run: is the coder model loaded, and is any of it on the graphics card?
    Returns (True, info line) or (False, the reason to stop). Only 0% on the card stops the run (the user's rule,
    2026-12-03): a big model such as Qwen 3.6 never fits the 12 GB card whole, so a partial share is normal."""
    if practice_link.is_on():                                              # (1.2.0) practice mode: no Ollama
        return True, f"{model}: PRACTICE MODE - no real model checked (script {practice_link.script_path().name})."
    host, ps, problems = None, None, []
    for h in hosts:
        try:
            ps = _get_json(f"http://{h}:{ollama_port}/api/ps", ask_timeout)
            host = h
            break
        except Exception as e:
            problems.append(f"{h}: {type(e).__name__}: {e}")
    if host is None:
        return False, ("Ollama on Pinky did not answer on any address, so the model could not be checked:\n    "
                       + "\n    ".join(problems))
    entry = _loaded_entry(ps, model)
    if entry is None:
        say(f"Model check: {model} is not loaded; asking Ollama on Pinky to load it (context {num_ctx}). "
            "This can take a minute or more ...")
        started = time.time()
        try:
            _post_json(f"http://{host}:{ollama_port}/api/generate",
                       {"model": model, "keep_alive": -1, "options": {"num_ctx": num_ctx}}, load_timeout)
            entry = _loaded_entry(_get_json(f"http://{host}:{ollama_port}/api/ps", ask_timeout), model)
        except Exception as e:
            return False, f"Ollama on Pinky could not load {model}: {type(e).__name__}: {e}"
        if entry is None:
            return False, f"Ollama on Pinky was asked to load {model}, but it is still not listed as loaded."
        say(f"Model check: {model} loaded in {time.time() - started:.0f} s.")
    size = int(entry.get("size") or 0)
    vram = int(entry.get("size_vram") or 0)
    share = (100.0 * vram / size) if size else 0.0
    line = f"{model}: Ollama reports {size / 1e9:.1f} GB, {share:.0f}% on the graphics card"
    if vram <= 0:
        return False, (line + " - NOTHING is on the graphics card (all on the CPU). This is the known after-boot "
                       "fault: restart the Ollama service on Pinky, then run again.")
    return True, line + "."

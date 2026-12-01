r"""engine/pinky_link.py - part of the run engine (run_engine.py): finding Pinky (LAN, then Tailscale) and sending it one try.

VERSION 1.0.0  (2026-11-28: split out of run_engine.py 1.6.0 word for word; no behaviour change)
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

def _get_json(url: str, timeout: float) -> Dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))

def find_pinky(hosts, port: int, timeout: float) -> Tuple[Optional[str], str]:
    """Try each address in order. Returns (host, "") or (None, reason)."""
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

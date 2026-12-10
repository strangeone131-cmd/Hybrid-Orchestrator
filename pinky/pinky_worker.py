"""pinky_worker.py - Pinky Edge Worker (Party 4): the web front door.

VERSION R1.4.0   (rebuild line; GET /card for the llama.cpp door, CR 113; R1.3.0 model settings from the conductor, CR 53)
Location: /mnt/DA2E70C32E709A69/ubuntu_host_data/services/pinky_worker/pinky_worker.py
Needs next to it: pinky_settings.py and pinky_engine.py. Needs only Flask (already installed).

What it does: waits for the conductor on the ZenBook, runs ONE attempt per request
(write a class with the local LLM, build it in a fresh folder) and answers. It is stateless:
it never counts retries and never decides what happens next.

Endpoints
  GET  /health            quick (no network calls). /health?deep=1 also checks Ollama and dotnet.
  GET  /card              (R1.4.0) the graphics card's memory from nvidia-smi (used_mib, total_mib) and the SHA-256 of
                          the llama.cpp router's preset file (llama_cpp/llama_presets.ini beside services/) and of its
                          service file (/etc/systemd/system/llama-router.service). Read only; answers in a few
                          seconds, also while an attempt runs. The conductor's llama.cpp door asks it before and after
                          every load (the user, 2026-12-09: the worker is the manager of Pinky's side).
  POST /run_task          one attempt. Request and answer are described in pinky_engine.py and the plan.
  GET/POST /registry, /execute_tool, /sync_tools
                          answer HTTP 501 "not implemented yet" (tool work comes later; the old
                          version returned an empty list / fake success here).
Every attempt answers HTTP 200 with a status of SUCCESS, FAILED or INFRA_ERROR.

CHANGELOG
---------
R1.4.0  2026-12-09
  * NEW GET /card (CR 113; roadmap 40 step 1, backlog A31): nvidia-smi's memory used and total, and the SHA-256 of
    the router's preset file and service file (empty text when a file is missing; "error" when nvidia-smi fails).
    Nothing else changed: /health, /run_task and the coding attempts are as before.
R1.3.0  2026-12-04
  * /health says "model_settings_from_conductor": true and lists the approved models ("approved_models"), so the
    conductor (run_engine 1.9.0) can refuse to run with an older worker that would quietly use its own model.
    "model" and "num_ctx" are now Pinky's FALLBACK settings (used only when a request names no model).
  * The log line of each attempt names the model and profile used (pinky_engine R1.5.0, CR 53).
R1.2.0-m8  2026-11-26
  * Logs the window kind of each attempt (ui_framework, e.g. winforms = build only). The window support itself
    lives in pinky_engine.py and pinky_settings.py; this front door is otherwise unchanged.
R1.1.0-m3  2026-11-24
  * Logs the test time and the pass/fail test counts of each attempt. The web front door itself is
    unchanged: the new test stage lives in pinky_engine.py and is reached through the same /run_task.
R1.0.0-m2  2026-11-24
  * Rewritten from the v24 file that was running. Gone: the stub /run_tests and /run_task that
    always said SUCCESS, the hard-coded "tools_count": 26, the shared staging folder.
  * Everything is serial. One attempt at a time: a second request while one is running gets
    INFRA_ERROR / WORKER_BUSY. The ONLY thing that answers during an attempt is the quick /health
    (the health monitor); /health?deep=1 is skipped while an attempt runs.
  * /health reports the real worker version, model, window size and whether a job is running.
"""

import sys
import time
import hashlib
import threading
import traceback
import subprocess
from pathlib import Path

from flask import Flask, jsonify, request

import pinky_settings as S
import pinky_engine as E

app = Flask(__name__)
_STARTED = time.time()
_RUN_LOCK = threading.Lock()
WORKER_FILE_VERSION = "R1.4.0"
# (R1.4.0) the llama.cpp router's files: the worker lives in ubuntu_host_data/services/pinky_worker/, the router in
# ubuntu_host_data/llama_cpp/ (CR 95, CR 106)
LLAMA_PRESETS = Path(__file__).resolve().parent.parent.parent / "llama_cpp" / "llama_presets.ini"
ROUTER_SERVICE = Path("/etc/systemd/system/llama-router.service")


def _log(message: str) -> None:
    print(f"[PINKY {time.strftime('%H:%M:%S')}] {message}", flush=True)


@app.route("/health", methods=["GET"])
def health():
    data = {
        "status": "HEALTHY",
        "service": "pinky_worker",
        "worker_version": E.WORKER_VERSION,
        "settings_version": S.SETTINGS_VERSION,
        "model": S.MODEL_NAME,
        "num_ctx": S.NUM_CTX,
        "model_settings_from_conductor": True,          # (R1.3.0) the request's model and settings are used
        "busy": _RUN_LOCK.locked(),
        "uptime_seconds": int(time.time() - _STARTED),
        "attempts_root": str(S.ATTEMPTS_ROOT),
    }
    try:
        data["approved_models"] = E.approved_models()
    except E.EngineError as e:
        data["approved_models_error"] = e.message
    if request.args.get("deep") == "1":
        if _RUN_LOCK.locked():
            # Everything is serial: the deep check starts a dotnet process and calls Ollama, so it
            # never runs while an attempt is in progress. The quick /health above is the only
            # thing that may answer during an attempt.
            data["deep_skipped"] = "An attempt is running; the deep check only runs when Pinky is idle."
        else:
            deep = E.deep_health()
            data.update(deep)
            if not (deep.get("ollama_ok") and deep.get("model_present") and deep.get("dotnet_version")):
                data["status"] = "DEGRADED"
    return jsonify(data), 200


@app.route("/run_task", methods=["POST"])
def run_task():
    body = request.get_json(silent=True)
    attempt_id = str(body.get("attempt_id", "")) if isinstance(body, dict) else ""
    if not isinstance(body, dict):
        return jsonify(E.infra_response(attempt_id, "BAD_REQUEST", "The request body must be a JSON object.")), 200

    if not _RUN_LOCK.acquire(blocking=False):
        return jsonify(E.infra_response(attempt_id, "WORKER_BUSY", "Pinky is already working on another attempt.")), 200
    try:
        ui = str(body.get("ui_framework") or "").strip()
        _log(f"attempt {attempt_id!r}: start (class {body.get('class_name')!r}, "
             f"round {body.get('round_no', 1)}, try {body.get('try_no', 1)}"
             f"{', ' + ui + ' build only' if ui else ''}; model {body.get('model') or S.MODEL_NAME}"
             f"{', profile ' + str(body.get('profile')) if body.get('profile') else ''})")
        result = E.run_attempt(body)
        t = result["timings_ms"]
        _log(f"attempt {attempt_id!r}: {result['status']} "
             f"{result['error_kind'] or ''} (generation {t['generation']} ms, build {t['build']} ms, "
             f"test {t['test']} ms; tests passed {result['tests_passed']}, failed {result['tests_failed']})")
        return jsonify(result), 200
    except Exception as e:  # run_attempt should never raise; this is the belt and braces
        _log("UNEXPECTED ERROR: " + "".join(traceback.format_exception_only(type(e), e)).strip())
        return jsonify(E.infra_response(attempt_id, "INTERNAL_ERROR", f"Unexpected worker error: {e}")), 200
    finally:
        _RUN_LOCK.release()


def _sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


@app.route("/card", methods=["GET"])
def card():
    """(R1.4.0) The card's memory (nvidia-smi) and the router's two files' SHA-256. Read only."""
    data = {"worker_file_version": WORKER_FILE_VERSION,
            "presets_sha256": _sha256(LLAMA_PRESETS), "presets_file": str(LLAMA_PRESETS),
            "service_sha256": _sha256(ROUTER_SERVICE), "service_file": str(ROUTER_SERVICE)}
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=15)
        first = out.stdout.strip().splitlines()[0]
        used, total = (int(x.strip()) for x in first.split(","))
        data.update(used_mib=used, total_mib=total)
    except Exception as e:
        data["error"] = f"nvidia-smi: {type(e).__name__}: {e}"
    return jsonify(data), 200


def _not_implemented(name: str):
    return jsonify({
        "status": "NOT_IMPLEMENTED",
        "message": f"{name} is not available yet; tool support comes in a later milestone.",
    }), 501


@app.route("/registry", methods=["GET", "POST"])
def registry():
    return _not_implemented("/registry")


@app.route("/execute_tool", methods=["POST"])
def execute_tool():
    return _not_implemented("/execute_tool")


@app.route("/sync_tools", methods=["POST"])
def sync_tools():
    return _not_implemented("/sync_tools")


def startup_report() -> None:
    _log(f"pinky_worker {E.WORKER_VERSION} starting (settings {S.SETTINGS_VERSION})")
    try:
        S.ATTEMPTS_ROOT.mkdir(parents=True, exist_ok=True)
        probe = S.ATTEMPTS_ROOT / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        _log(f"attempt folders: {S.ATTEMPTS_ROOT} (writable)")
    except Exception as e:
        _log(f"WARNING: cannot write to {S.ATTEMPTS_ROOT}: {e}")
    deep = E.deep_health()
    _log(f"ollama reachable: {deep.get('ollama_ok')}, model '{S.MODEL_NAME}' present: {deep.get('model_present')}, "
         f"dotnet: {deep.get('dotnet_version') or deep.get('dotnet_error', 'not found')}")
    _log(f"listening on {S.BIND_HOST}:{S.PORT}")


if __name__ == "__main__":
    startup_report()
    app.run(host=S.BIND_HOST, port=S.PORT, threaded=True)

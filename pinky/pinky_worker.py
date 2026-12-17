"""pinky_worker.py - Pinky Edge Worker (Party 4): the web front door.

VERSION R1.5.0   (rebuild line; the app door for other applications, CR 142; R1.4.0 GET /card, CR 113)
Location: /mnt/DA2E70C32E709A69/ubuntu_host_data/services/pinky_worker/pinky_worker.py
Needs next to it: pinky_settings.py and pinky_engine.py. Needs only Flask (already installed).
(R1.5.0) Reads apps.json next to it, if present: the list of applications the app door may run.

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
  GET  /apps              (R1.5.0) the registered applications and their actions' time limits (no paths, no keys).
  POST /apps/<name>       (R1.5.0) the APP DOOR: runs that application's own job script once. The worker is the one
                          service between the network and the model for every application of the user (Pathfinder
                          first). The app list is data (apps.json, read on every request), so adding an application
                          needs no code change and no restart. The job-script contract: ONE JSON object on stdin,
                          ONE JSON object on stdout, exit 0, progress on stderr only. The input is the caller's body
                          plus "key" (the X-App-Key header, may be empty); the app checks its own key - the worker
                          never stores, reads or logs a key. The reply is the script's JSON unchanged (HTTP 401 when
                          its status is BAD_KEY, else 200). Unknown app: HTTP 404 UNKNOWN_APP. App actions take the
                          same one-at-a-time lock as /run_task without waiting (WORKER_BUSY), except the app's
                          "no_lock_actions". A time-out or a reply that is not a JSON object: INFRA_ERROR with
                          error_kind APP_TIMEOUT or APP_BAD_REPLY.
  GET/POST /registry, /execute_tool, /sync_tools
                          answer HTTP 501 "not implemented yet" (tool work comes later; the old
                          version returned an empty list / fake success here).
Every attempt answers HTTP 200 with a status of SUCCESS, FAILED or INFRA_ERROR.

CHANGELOG
---------
R1.5.0  2026-12-14
  * NEW app door (CR 142; the user, 2026-12-14: one service on Pinky manages all access to the model, for every
    application; Pathfinder is the first): GET /apps and POST /apps/<name>, driven by apps.json beside this file.
    Standard library only (subprocess, json). One log line per app request (app, action, status, seconds, and the
    first 120 characters of a "question"); never the key. stderr of a failed job (first 2,000 characters) is logged.
  * /health adds "app_door": true and "apps" (the registered names).
  * Nothing else changed: /health's other fields, /card, /run_task and the coding attempts are as before.
  * Operating rule (the user): an application and an Orchestrator run never use Pinky at the same time.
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
import json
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
WORKER_FILE_VERSION = "R1.5.0"
# (R1.4.0) the llama.cpp router's files: the worker lives in ubuntu_host_data/services/pinky_worker/, the router in
# ubuntu_host_data/llama_cpp/ (CR 95, CR 106)
LLAMA_PRESETS = Path(__file__).resolve().parent.parent.parent / "llama_cpp" / "llama_presets.ini"
ROUTER_SERVICE = Path("/etc/systemd/system/llama-router.service")
# (R1.5.0) the app door's list of applications: data, beside this file (its master is data\pinky_setup\apps.json)
APPS_FILE = Path(__file__).resolve().parent / "apps.json"
APP_STDERR_LOG_CHARS = 2000
APP_QUESTION_LOG_CHARS = 120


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
        "app_door": True,                               # (R1.5.0)
    }
    try:
        data["apps"] = sorted(_load_apps())
    except AppListError as e:
        data["apps_error"] = str(e)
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


# ---------------------------------------------------------------------------------------------------------------
# (R1.5.0) THE APP DOOR
# ---------------------------------------------------------------------------------------------------------------

class AppListError(Exception):
    """apps.json cannot be read or an entry is incomplete."""


def _load_apps() -> dict:
    """The app list, read fresh on every call. No file = no applications registered."""
    if not APPS_FILE.is_file():
        return {}
    try:
        raw = json.loads(APPS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise AppListError(f"{APPS_FILE.name} cannot be read as JSON: {e}")
    if not isinstance(raw, dict):
        raise AppListError(f"{APPS_FILE.name} must hold one JSON object (app name -> settings).")
    apps = {}
    for name, entry in raw.items():
        if not isinstance(entry, dict):
            raise AppListError(f"{APPS_FILE.name}: the entry '{name}' must be an object.")
        for field in ("root", "python", "script"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise AppListError(f"{APPS_FILE.name}: the entry '{name}' needs a text field '{field}'.")
        times = entry.get("timeout_seconds")
        if (not isinstance(times, dict) or not isinstance(times.get("default"), (int, float))
                or not all(isinstance(v, (int, float)) and v > 0 for v in times.values())):
            raise AppListError(f"{APPS_FILE.name}: the entry '{name}' needs \"timeout_seconds\" with a "
                               "\"default\" and positive numbers.")
        free = entry.get("no_lock_actions", [])
        if not isinstance(free, list) or not all(isinstance(a, str) for a in free):
            raise AppListError(f"{APPS_FILE.name}: in the entry '{name}', \"no_lock_actions\" must be a list of "
                               "action names.")
        apps[name] = {"root": entry["root"].strip(), "python": entry["python"].strip(),
                      "script": entry["script"].strip(), "timeout_seconds": dict(times), "no_lock_actions": list(free)}
    return apps


def _app_infra(kind: str, message: str) -> dict:
    return {"status": "INFRA_ERROR", "error_kind": kind, "message": message}


@app.route("/apps", methods=["GET"])
def apps_list():
    """(R1.5.0) The registered applications and their actions' time limits. No paths, no keys."""
    try:
        apps = _load_apps()
    except AppListError as e:
        return jsonify(_app_infra("APP_LIST_ERROR", str(e))), 200
    return jsonify({"status": "OK",
                    "apps": {n: {"timeout_seconds": a["timeout_seconds"], "no_lock_actions": a["no_lock_actions"]}
                             for n, a in sorted(apps.items())}}), 200


def _run_job(name: str, entry: dict, job: dict, action: str):
    """Run the app's job script once. Returns (reply dict, stderr text). Never raises."""
    root = Path(entry["root"])
    python = root / entry["python"]
    script = root / entry["script"]
    for what, path in (("folder", root), ("python", python), ("job script", script)):
        if not path.exists():
            return _app_infra("APP_SETUP_ERROR", f"The {what} of app '{name}' does not exist on Pinky."), ""
    times = entry["timeout_seconds"]
    limit = float(times.get(action, times["default"]))
    try:
        done = subprocess.run([str(python), str(script)], cwd=str(root), input=json.dumps(job),
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limit)
    except subprocess.TimeoutExpired as e:
        err = e.stderr if isinstance(e.stderr, str) else (e.stderr or b"").decode("utf-8", "replace")
        return _app_infra("APP_TIMEOUT", f"App '{name}' action '{action}' did not answer within {limit:.0f} s; "
                                         "it was stopped."), err
    except OSError as e:
        return _app_infra("APP_SETUP_ERROR", f"App '{name}' could not be started: {type(e).__name__}: {e}"), ""
    try:
        reply = json.loads(done.stdout.strip())
    except ValueError:
        reply = None
    if not isinstance(reply, dict) or not isinstance(reply.get("status"), str):
        return _app_infra("APP_BAD_REPLY", f"App '{name}' action '{action}' did not answer with one JSON object "
                                           f"holding a status (exit code {done.returncode})."), done.stderr
    return reply, (done.stderr if done.returncode != 0 else "")


@app.route("/apps/<name>", methods=["POST"])
def apps_run(name: str):
    """(R1.5.0) The app door: one request = one run of the app's job script."""
    started = time.time()
    try:
        apps = _load_apps()
    except AppListError as e:
        _log(f"app {name!r}: INFRA_ERROR APP_LIST_ERROR")
        return jsonify(_app_infra("APP_LIST_ERROR", str(e))), 200
    if name not in apps:
        _log(f"app {name[:40]!r}: UNKNOWN_APP")
        return jsonify({"status": "UNKNOWN_APP", "message": f"No application '{name}' is registered on Pinky."}), 404
    entry = apps[name]
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        _log(f"app {name!r}: BAD_REQUEST (the body is not a JSON object)")
        return jsonify({"status": "BAD_REQUEST", "message": "The request body must be a JSON object."}), 400
    action = str(body.get("action") or "")
    job = dict(body)
    job["key"] = request.headers.get("X-App-Key", "")      # passed on, never stored or logged
    locked = action not in entry["no_lock_actions"]
    if locked and not _RUN_LOCK.acquire(blocking=False):
        reply, err = {"status": "WORKER_BUSY", "message": "Pinky is busy with another job."}, ""
    else:
        try:
            reply, err = _run_job(name, entry, job, action)
        except Exception as e:                              # belt and braces: _run_job should never raise
            reply, err = _app_infra("INTERNAL_ERROR", f"Unexpected worker error: {type(e).__name__}"), ""
        finally:
            if locked:
                _RUN_LOCK.release()
    question = body.get("question")
    line = (f"app {name!r} action {action!r}: {reply.get('status')}"
            + (f" {reply.get('error_kind')}" if reply.get("error_kind") else "")
            + f" ({time.time() - started:.1f} s)")
    if question is not None:
        line += f"; question {str(question)[:APP_QUESTION_LOG_CHARS]!r}"
    _log(line)
    if err and reply.get("status") == "INFRA_ERROR":
        _log(f"app {name!r} stderr (first {APP_STDERR_LOG_CHARS} characters): {err[:APP_STDERR_LOG_CHARS]}")
    return jsonify(reply), (401 if reply.get("status") == "BAD_KEY" else 200)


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
    try:
        names = sorted(_load_apps())
        _log(f"app door: {', '.join(names) if names else 'no applications registered'} ({APPS_FILE.name})")
    except AppListError as e:
        _log(f"WARNING: app door: {e}")
    _log(f"listening on {S.BIND_HOST}:{S.PORT}")


if __name__ == "__main__":
    startup_report()
    app.run(host=S.BIND_HOST, port=S.PORT, threaded=True)

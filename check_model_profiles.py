r"""check_model_profiles.py - self-check of the MODEL PROFILES and the MODEL-SWITCH STEP (CR 53).

VERSION 1.0.3  (text only, CR 63: two check names; 1.0.2 see below; new in CR 53: backlog A2 + A3; 1.0.1 independent review: 3 more checks; 1.0.2 CR 55: expects conductor_config 2.12.0; an expected [STOP] is no longer printed)

Runs on any computer in a temporary workspace. No Pinky, no Gemini, no API key: Ollama and Pinky's worker are small
stand-ins on 127.0.0.1, and a made-up profile list is used (so the checks do not depend on the models you choose).
Your real database, projects and profile list are NOT changed; your real list is only READ and checked (part 1).

Usage (from C:\AI\Orchestrator\code):
    python check_model_profiles.py          expect:  ALL nn CHECKS PASSED

What is checked
  1. your list data\model_profiles.json is in order (skipped if it does not exist yet)
  2. the list's checks: every wrong form gives a plain message (wrong provider, reply >= window, unknown setting,
     unknown role, a chain for a one-profile role, a missing role, two Gemini profiles of one model that disagree)
  3. --use ROLE=PROFILE: parsing and its checks
  4. conductor_config fills its older names from the list (no model is typed in the settings file any more)
  5. the model-switch step against a stand-in Ollama: nothing loaded, the same loaded, another loaded, the same
     model at another window, an unload that takes a moment, an unload that never finishes, two left after the
     load, the unload fails, 0% on the card, Ollama silent, cloud
  6. the worker check before a run: an older worker (stop) and a CR 53 worker (go on)
  7. Pinky's engine (pinky_engine R1.5.0, run here without Ollama): the approved list, the options' checks, the
     request's settings reach Ollama, the temperature rise, the old way without 'model'
  8. the run engine sends the profile with every try and records it with the try (stand-in Pinky)
  9. the local planner door uses its profile (window, thinking, temperature) and runs the switch once;
     ingest --planner local --model NAME switches to NAME

CHANGELOG
---------
1.0.3  2026-12-04  text only (CR 63, backlog A13): two check names said "a model that cannot think" for think null; they
                   now say "think null (not sent)". What is checked does not change (still 83).
1.0.2  2026-12-04  CR 55 (tree groundwork, after CR 53): expects conductor_config 2.12.0. The user's rule (2026-12-04):
                   an EXPECTED refusal is not an error and must not show red or yellow; only real failures do. Part
                   8's run_engine refusal printed its [STOP] line on screen (red); it is now caught and checked (the
                   check also asks for the [STOP] and the reason). Still 83 checks.
1.0.1  2026-12-04  independent review (before CR 53 was applied): 3 more checks (83): the stand-in Ollama can keep
                   an unloaded model listed for a moment, as real Ollama does; the switch waits for it, and stops
                   if it never goes; ingest --planner local --model NAME switches to NAME.
1.0.0  2026-12-04  new (CR 53).
"""

import os
import sys
import json
import shutil
import tempfile
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="mpcheck_"))
REAL_LIST = HERE.parent / "data" / "model_profiles.json"

TEST_LIST = {
    "format": "orchestrator model profiles 1",
    "profiles": {
        "code-a": {"provider": "ollama", "model": "coder-a:7b", "label": "Coder A", "num_ctx": 16384,
                   "num_predict": 2048, "think": False, "temperature": 0.1, "temperature_step": 0.1,
                   "temperature_max": 0.3, "timeout": 120},
        "code-b": {"provider": "ollama", "model": "coder-b:14b", "num_ctx": 8192, "num_predict": 1024,
                   "think": None, "temperature": 0.2, "timeout": 100},
        "plan-a": {"provider": "ollama", "model": "coder-a:7b", "num_ctx": 32768, "num_predict": 8192,
                   "think": True, "temperature": 0.6, "top_p": 0.9, "top_k": 30, "timeout": 600},
        "cloud-1": {"provider": "gemini", "model": "cloud-model-1", "timeout": 90, "spacing": 12.0},
        "cloud-2": {"provider": "gemini", "model": "cloud-model-2", "timeout": 60, "spacing": 4.5},
        "cloud-2-advice": {"provider": "gemini", "model": "cloud-model-2", "timeout": 60, "spacing": 4.5,
                           "temperature": 0.3, "max_tokens": 1000},
    },
    "roles": {"coder": "code-a", "local_planner": "plan-a", "planner": ["cloud-1", "cloud-2"],
              "reviewer": "cloud-2", "advisor": "cloud-2-advice"},
}
(TMP / "test_profiles.json").write_text(json.dumps(TEST_LIST), encoding="utf-8")
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP / "data")
os.environ["ORCHESTRATOR_MODEL_PROFILES"] = str(TMP / "test_profiles.json")   # BEFORE the conductor files load
sys.path.insert(0, str(HERE))

import conductor_config as cfg                           # noqa: E402
import model_profiles as MP                              # noqa: E402
from engine import model_switch as SW                    # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


def problem(data) -> str:
    """The plain message parse() gives, or '' when it accepts the data."""
    try:
        MP.parse(data, Path("test.json"))
        return ""
    except MP.ProfileError as e:
        return str(e)


def variant(change) -> dict:
    data = json.loads(json.dumps(TEST_LIST))
    change(data)
    return data


# ------------------------------------------------------------------ stand-in Ollama (/api/ps, /api/generate)
class Oll:
    loaded = []           # the /api/ps list
    on_load = None        # what a load leaves loaded (a list), None = just the wanted model
    calls = []
    fail_unload = False
    vram_share = 1.0
    linger = 0            # (1.0.1) an unloaded model stays listed for this many more /api/ps questions (real Ollama
    lingering = []        # frees it a moment after answering); [entry, questions left]


def ps_entry(name, ctx=None, size=10_000_000_000, share=1.0):
    e = {"name": name, "model": name, "size": size, "size_vram": int(size * share)}
    if ctx is not None:
        e["context_length"] = ctx
    return e


class OllamaHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        shown = list(Oll.loaded) + [e for e, left in Oll.lingering if left > 0]
        Oll.lingering = [[e, left - 1] for e, left in Oll.lingering if left > 1]
        self._send({"models": shown})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Oll.calls.append(body)
        if body.get("keep_alive") == 0:
            if Oll.fail_unload:
                self._send({"error": "cannot unload"}, 500)
                return
            gone = [m for m in Oll.loaded if m["name"] == body["model"]]
            Oll.loaded = [m for m in Oll.loaded if m["name"] != body["model"]]
            if Oll.linger:
                Oll.lingering += [[m, Oll.linger] for m in gone]
        else:
            ctx = (body.get("options") or {}).get("num_ctx")
            Oll.loaded = (list(Oll.on_load) if Oll.on_load is not None
                          else [ps_entry(body["model"], ctx, share=Oll.vram_share)])
        self._send({"done": True})


def start(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def quiet(fn, *a, **k):
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = fn(*a, **k)
    return result, buf.getvalue()


def main() -> int:
    print(f"Temporary workspace: {TMP}\n")

    # =============================================================== 1. your list
    print("1. Your profile list (data\\model_profiles.json)")
    if REAL_LIST.is_file():
        try:
            real = MP.load(REAL_LIST)
            check("your list is in order", True)
            check("your list: every required role has a profile",
                  all(real.roles.get(r) for r, (_, _, req) in MP.ROLES.items() if req))
        except MP.ProfileError as e:
            check("your list is in order", False, str(e))
    else:
        print(f"  (skipped: {REAL_LIST} does not exist yet)")

    # =============================================================== 2. the list's checks
    print("\n2. The list's checks")
    check("the test list is accepted", problem(TEST_LIST) == "", problem(TEST_LIST))
    cases = [
        ("a provider that does not exist", lambda d: d["profiles"]["code-a"].update(provider="openai"), "provider"),
        ("reply size not below the window", lambda d: d["profiles"]["code-a"].update(num_predict=16384),
         "must be smaller"),
        ("think must be true/false/null", lambda d: d["profiles"]["code-a"].update(think="yes"), "'think'"),
        ("an unknown setting (a typing error)", lambda d: d["profiles"]["code-a"].update(num_ctxx=1), "unknown setting"),
        ("a Gemini setting on an ollama profile", lambda d: d["profiles"]["code-a"].update(spacing=5), "unknown setting"),
        ("Gemini spacing below 4.0 s", lambda d: d["profiles"]["cloud-1"].update(spacing=2), "between 4.0"),
        ("a missing window", lambda d: d["profiles"]["code-b"].pop("num_ctx"), "'num_ctx' is missing"),
        ("an unknown role", lambda d: d["roles"].update(painter="code-a"), "unknown role"),
        ("a role naming a missing profile", lambda d: d["roles"].update(coder="nope"), "not in 'profiles'"),
        ("a chain for the coder", lambda d: d["roles"].update(coder=["code-a", "code-b"]), "ONE profile"),
        ("a cloud profile as coder", lambda d: d["roles"].update(coder="cloud-1"), "needs an ollama profile"),
        ("a local profile as planner", lambda d: d["roles"].update(planner=["code-a"]), "needs a gemini profile"),
        ("a required role missing", lambda d: d["roles"].pop("advisor"), "no default for: advisor"),
        ("two profiles of one Gemini model that disagree",
         lambda d: d["profiles"]["cloud-2-advice"].update(spacing=9.0), "give them the same values"),
        ("a wrong format line", lambda d: d.update(format="x"), "'format'"),
    ]
    for label, change, words in cases:
        msg = problem(variant(change))
        check(f"refused: {label}", words in msg, msg or "(accepted)")
    msg = ""
    try:
        MP.load(TMP / "missing.json")
    except MP.ProfileError as e:
        msg = str(e)
    check("a missing list: plain message naming the data folder", "missing" in msg and "data folder" in msg, msg)

    # =============================================================== 3. --use
    print("\n3. --use ROLE=PROFILE")
    cat = cfg.MODEL_PROFILES
    ov = MP.parse_use(["coder=code-b", "planner=cloud-2,cloud-1"])
    check("--use is read (one profile, and a chain)", ov == {"coder": ["code-b"], "planner": ["cloud-2", "cloud-1"]}, ov)
    check("--use wins over the list's default", cat.one("coder", ov).name == "code-b" and cat.one("coder").name == "code-a")
    check("the chain is used in the order given", [p.name for p in cat.chain("planner", ov)] == ["cloud-2", "cloud-1"])
    for bad, words in [(["coder"], "ROLE=PROFILE"), (["cook=code-a"], "no role"),
                       (["coder=a", "coder=b"], "twice")]:
        try:
            MP.parse_use(bad)
            msg = ""
        except MP.ProfileError as e:
            msg = str(e)
        check(f"--use {' '.join(bad)} refused", words in msg, msg)
    for ovr, allowed, words in [({"coder": ["nope"]}, ("coder",), "no profile 'nope'"),
                                ({"coder": ["cloud-1"]}, ("coder",), "needs an ollama"),
                                ({"planner": ["cloud-1"]}, ("coder", "advisor"), "does not use the role")]:
        try:
            MP.check_use(cat, ovr, allowed)
            msg = ""
        except MP.ProfileError as e:
            msg = str(e)
        check(f"--use {ovr} refused for roles {allowed}", words in msg, msg)

    # =============================================================== 4. settings file
    print("\n4. conductor_config takes the models from the list")
    check("version 2.12.0 and the list it read", cfg.CONFIG_VERSION == "2.12.0"
          and cfg.MODEL_PROFILES_PATH == (TMP / "test_profiles.json").resolve(), str(cfg.MODEL_PROFILES_PATH))
    check("coder model and window from the coder profile", (cfg.CODER_MODEL, cfg.CODER_NUM_CTX) == ("coder-a:7b", 16384))
    check("local planner settings from its profile",
          (cfg.LOCAL_PLANNER_MODEL, cfg.LOCAL_PLANNER_NUM_CTX, cfg.LOCAL_PLANNER_THINK, cfg.LOCAL_PLANNER_NUM_PREDICT,
           cfg.LOCAL_PLANNER_TEMPERATURE, cfg.LOCAL_PLANNER_TOP_P, cfg.LOCAL_PLANNER_TOP_K, cfg.LOCAL_PLANNER_TIMEOUT)
          == ("coder-a:7b", 32768, True, 8192, 0.6, 0.9, 30, 600.0))
    check("Gemini planning chain, review chain and advice model from their roles",
          cfg.GEMINI_PLANNER_MODELS == ("cloud-model-1", "cloud-model-2")
          and cfg.GEMINI_REVIEW_MODELS == ("cloud-model-2",) and cfg.GEMINI_CLOUD_MODEL == "cloud-model-2")
    check("Gemini time limits and spacing per model from the profiles",
          cfg.GEMINI_PLANNER_TIMEOUTS == {"cloud-model-1": 90.0, "cloud-model-2": 60.0}
          and cfg.GEMINI_MODEL_SPACING == {"cloud-model-1": 12.0, "cloud-model-2": 4.5})
    code = (HERE / "conductor_config.py").read_text(encoding="utf-8")
    settings_part = code[code.index("# 3. AI MODELS"):code.index("# 4. RETRY RULE")]
    check("the settings file names no model any more (section 3)",
          not any(w in settings_part for w in ('"qwen', '"gemini-', '"gemma', '"pinky-coder')))

    # =============================================================== 5. the switch step
    print("\n5. The model-switch step (stand-in Ollama)")
    oll, oport = start(OllamaHandler)
    coder = cat.profile("code-a")

    def sw(profile=coder, port=None, unload=5):
        Oll.calls = []
        return SW.switch_model(profile, ["127.0.0.1"], port or oport, 2, 5, unload, say=lambda s: None)

    Oll.loaded, Oll.on_load, Oll.fail_unload, Oll.vram_share = [], None, False, 1.0
    r = sw()
    check("nothing loaded: one load with keep_alive -1 and the profile's window; timed; ok",
          r.ok and len(Oll.calls) == 1 and Oll.calls[0] == {"model": "coder-a:7b", "keep_alive": -1,
                                                            "options": {"num_ctx": 16384}}
          and r.record["loaded"] and isinstance(r.record["load_seconds"], float), (r.message, Oll.calls))
    Oll.loaded = [ps_entry("coder-a:7b", 16384, share=0.46)]
    r = sw()
    check("the same model at the same window: nothing unloaded, nothing loaded; ok (46% on the card)",
          r.ok and Oll.calls == [] and "46%" in r.message and "already loaded" in r.message, r.message)
    Oll.loaded = [ps_entry("coder-a:7b")]
    r = sw()
    check("the same model, window not reported by Ollama: kept as it is", r.ok and Oll.calls == [], r.message)
    Oll.loaded = [ps_entry("other:13b", 8192)]
    r = sw()
    check("another model loaded: unloaded FIRST (keep_alive 0), then ours loaded",
          r.ok and [c.get("keep_alive") for c in Oll.calls] == [0, -1] and Oll.calls[0]["model"] == "other:13b"
          and r.record["unloaded"] == ["other:13b"] and "unloaded first: other:13b" in r.message, (r.message, Oll.calls))
    Oll.loaded = [ps_entry("coder-a:7b", 32768)]
    r = sw()
    check("the same model at ANOTHER window: unloaded and loaded again at the profile's window",
          r.ok and [c.get("keep_alive") for c in Oll.calls] == [0, -1]
          and Oll.calls[1]["options"]["num_ctx"] == 16384, (r.message, Oll.calls))
    Oll.loaded, Oll.linger, Oll.lingering = [ps_entry("other:13b", 8192)], 2, []
    r = sw()
    check("(1.0.1) the unloaded model is still listed for a moment: the step waits for it to go, then loads ours",
          r.ok and [c.get("keep_alive") for c in Oll.calls] == [0, -1] and r.record["unloaded"] == ["other:13b"],
          (r.message, Oll.calls))
    Oll.loaded, Oll.linger, Oll.lingering = [ps_entry("other:13b", 8192)], 1000, []
    r = sw(unload=2)
    check("(1.0.1) the unloaded model never goes: STOP after the wait, and nothing is loaded",
          not r.ok and "still holds other:13b" in r.message and [c.get("keep_alive") for c in Oll.calls] == [0],
          (r.message, Oll.calls))
    Oll.linger, Oll.lingering = 0, []
    Oll.loaded, Oll.on_load = [], [ps_entry("coder-a:7b", 16384), ps_entry("other:13b", 8192)]
    r = sw()
    check("two models loaded after the load: STOP (one-loaded-model rule)",
          not r.ok and "MORE THAN ONE" in r.message, r.message)
    Oll.loaded, Oll.on_load = [], [ps_entry("other:13b", 8192)]
    r = sw()
    check("the load does not bring our model: STOP", not r.ok and "not listed as loaded" in r.message, r.message)
    Oll.loaded, Oll.on_load, Oll.fail_unload = [ps_entry("other:13b", 8192)], None, True
    r = sw()
    check("the unload fails: STOP, and nothing is loaded",
          not r.ok and "could not unload" in r.message and all(c.get("keep_alive") == 0 for c in Oll.calls), r.message)
    Oll.loaded, Oll.fail_unload, Oll.vram_share = [], False, 0.0
    r = sw()
    check("0% on the graphics card: STOP with the after-boot advice",
          not r.ok and "NOTHING is on the graphics card" in r.message and "restart" in r.message, r.message)
    Oll.vram_share = 1.0
    dead, dport = start(OllamaHandler)
    dead.shutdown()
    dead.server_close()
    r = sw(port=dport)
    check("Ollama not answering: STOP", not r.ok and "did not answer" in r.message, r.message)
    r = sw(cat.profile("cloud-1"))
    check("a cloud profile: ok at once, Ollama not asked", r.ok and Oll.calls == [] and "cloud" in r.message)
    Oll.loaded = []
    ok, msg = sw()
    check("the answer also unpacks as (ok, message)", ok is True and isinstance(msg, str))
    SW.log_switch(r.record, r.ok, r.message, "check", TMP / "tools")
    line = json.loads((TMP / "tools" / "model_switch_log.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    check("the switch log gets one JSON line with the profile", line.get("profile") == "cloud-1" and "time" in line)

    # =============================================================== 6. worker check
    print("\n6. The worker check before a run")

    class Worker:
        health = {}

    class WorkerHandler(OllamaHandler):
        def do_GET(self):
            self._send(Worker.health)

    wsrv, wport = start(WorkerHandler)
    Worker.health = {"status": "HEALTHY", "worker_version": "R1.4.0-moe"}
    ok, msg = SW.check_worker(["127.0.0.1"], wport, 2)
    check("an older worker (would use its own model): STOP, naming the files to install",
          not ok and "R1.4.0-moe" in msg and "pinky_engine.py" in msg, msg)
    Worker.health = {"status": "HEALTHY", "worker_version": "R1.5.0", "model_settings_from_conductor": True,
                     "approved_models": ["coder-a:7b"]}
    ok, msg = SW.check_worker(["127.0.0.1"], wport, 2)
    check("a CR 53 worker: go on, showing its approved models", ok and "coder-a:7b" in msg, msg)
    ok, msg = SW.check_worker(["127.0.0.1"], dport, 1)
    check("no worker answering: left to the run's own search (go on)", ok and "did not answer" in msg, msg)

    # =============================================================== 7. Pinky's engine
    print("\n7. Pinky's engine R1.5.0 (no Ollama, no dotnet)")
    sys.path.insert(0, str(HERE / "pinky"))
    import pinky_settings as PS          # noqa: E402
    import pinky_engine as PE            # noqa: E402
    PS.APPROVED_MODELS_FILE = TMP / "approved_models.json"
    check("worker R1.5.0, settings R1.5.0", PE.WORKER_VERSION == "R1.5.0" and PS.SETTINGS_VERSION == "R1.5.0")
    base = {"attempt_id": "t1", "class_name": "Greeter", "filename": "Greeter.cs",
            "system_text": "You write C#.", "user_text": "Write the class Greeter."}
    profile_fields = coder.pinky_fields()

    def refusal(req) -> str:
        try:
            PE.validate_request(req)
            return ""
        except PE.EngineError as e:
            return f"{e.kind}: {e.message}"

    check("no approved list on Pinky: only its own model is allowed",
          PE.approved_models() == [PS.MODEL_NAME] and "approved list" in refusal(dict(base, **profile_fields)))
    PS.APPROVED_MODELS_FILE.write_text(json.dumps({"approved_models": ["coder-a:7b", "gemma"]}), encoding="utf-8")
    check("an approved model is accepted", refusal(dict(base, **profile_fields)) == "")
    check("'gemma' on the list also approves gemma:latest",
          refusal(dict(base, model="gemma:latest", options={"num_ctx": 8192})) == "")
    msg = refusal(dict(base, model="secret-model:70b"))
    check("a model NOT on the list: BAD_REQUEST, nothing loaded", msg.startswith("BAD_REQUEST") and "Nothing was loaded"
          in msg, msg)
    check("with code_override (no model call) the list is not needed",
          refusal(dict(base, model="secret-model:70b", code_override="class A {}")) == "")
    for opts, words in [({"num_ctx": 100}, "num_ctx"), ({"num_ctx": 8192, "num_predict": 8192}, "num_predict"),
                        ({"temperature": 5}, "temperature"), ({"colour": 1}, "unknown option"),
                        ({"top_k": 1.5}, "whole number")]:
        msg = refusal(dict(base, model="coder-a:7b", options=opts))
        check(f"option check: {opts} refused", words in msg, msg)
    PS.APPROVED_MODELS_FILE.write_text("not json", encoding="utf-8")
    msg = refusal(dict(base, **profile_fields))
    check("a broken approved list: SETTINGS_ERROR (machinery, not counted)", msg.startswith("SETTINGS_ERROR"), msg)
    PS.APPROVED_MODELS_FILE.write_text(json.dumps({"approved_models": ["coder-a:7b"]}), encoding="utf-8")

    sent = []

    def fake_ollama(system, prompt, temperature, timeout, think=None, llm=None):
        sent.append({"temperature": temperature, "timeout": timeout, "think": think, "llm": llm})
        return {"response": "```csharp\npublic class Greeter {}\n```", "prompt_eval_count": 50, "eval_count": 20,
                "done_reason": "stop"}

    real_call = PE.call_ollama
    PE.call_ollama = fake_ollama
    try:
        req = PE.validate_request(dict(base, round_no=2, try_no=2, **profile_fields))
        resp = PE._base_response("t1")
        code = PE._generate(req, resp)
        s = sent[-1]
        check("the request's model, window and reply size are used and reported",
              code and s["llm"]["model"] == "coder-a:7b" and s["llm"]["num_ctx"] == 16384
              and resp["model_name"] == "coder-a:7b" and resp["num_ctx"] == 16384 and resp["num_predict"] == 2048
              and resp["profile"] == "code-a", (s, {k: resp[k] for k in ("model_name", "num_ctx", "profile")}))
        check("temperature rise from the profile: 0.1 + 0.1 x 2 earlier tries, capped at 0.3", s["temperature"] == 0.3,
              s["temperature"])
        check("thinking exactly as the profile says (off)", s["think"] is False)
        check("the reply time limit never above Pinky's own ceiling", s["timeout"] == min(120.0, PS.OLLAMA_TIMEOUT))
        PS.APPROVED_MODELS_FILE.write_text(json.dumps({"approved_models": ["coder-b:14b"]}), encoding="utf-8")
        req = PE.validate_request(dict(base, **cat.profile("code-b").pinky_fields()))
        PE._generate(req, PE._base_response("t2"))
        check("think null (not sent): the field is not sent", sent[-1]["think"] is None)
        req = PE.validate_request(dict(base))
        resp = PE._base_response("t3")
        PE._generate(req, resp)
        s = sent[-1]
        check("an older conductor (no 'model'): Pinky's own settings, as before",
              s["llm"]["model"] == PS.MODEL_NAME and s["llm"]["num_ctx"] == PS.NUM_CTX and s["think"] == PS.THINK
              and s["temperature"] == PS.TEMPERATURE_BASE and resp["profile"] == "")
        big = dict(base, user_text="x" * 30000, **cat.profile("code-b").pinky_fields())
        try:
            PE._generate(PE.validate_request(big), PE._base_response("t4"))
            msg = ""
        except PE.EngineError as e:
            msg = e.message
        check("the prompt-size check uses the request's window (8192)", "8192-token window" in msg, msg)
    finally:
        PE.call_ollama = real_call
    captured = {}

    class FakeHTTP:
        def __init__(self, body):
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"response": "", "done": True}).encode()

    real_open = PE.urllib.request.urlopen

    def fake_open(request, timeout=0):
        captured.update(json.loads(request.data.decode()), _timeout=timeout)
        return FakeHTTP(None)

    PE.urllib.request.urlopen = fake_open
    try:
        PE.call_ollama("s", "p", 0.6, 99, True, {"model": "m:1", "num_ctx": 4096, "num_predict": 512, "top_p": 0.9,
                                                  "top_k": 30})
    finally:
        PE.urllib.request.urlopen = real_open
    check("Ollama's request carries model, window, reply size, top_p, top_k, think and the time limit",
          captured.get("model") == "m:1" and captured["options"] == {"num_ctx": 4096, "num_predict": 512,
                                                                      "temperature": 0.6, "top_p": 0.9, "top_k": 30}
          and captured.get("think") is True and captured.get("_timeout") == 99, captured)

    # =============================================================== 8. run engine
    print("\n8. The run engine sends and records the profile (stand-in Pinky)")
    from database_manager import DatabaseManager
    import run_engine as RE
    import add_test_step as AT

    class Pinky:
        received = []

    class PinkyHandler(OllamaHandler):
        def do_GET(self):
            self._send({"status": "HEALTHY", "busy": False, "worker_version": "FAKE"})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            Pinky.received.append(body)
            self._send({"attempt_id": body.get("attempt_id"), "status": "SUCCESS", "error_kind": "", "message": "ok",
                        "feedback_text": "", "stage_reached": "TEST", "build_output": "", "test_output": "",
                        "tests_run": True, "tests_passed": 5, "tests_failed": 0,
                        "code": "namespace HelloApp;\npublic class Greeter\n{\n    public string Greet(string? n) => \"x\";\n}\n",
                        "timings_ms": {"generation": 1, "build": 1, "test": 1}, "model_name": body.get("model"),
                        "worker_version": "FAKE"})

    def windows_ok(unit_type, filename, code, context_files, test_code="", test_filename="", label=""):
        return {"status": "PASSED", "stage": "WINDOWS_TEST", "kind": "", "message": "stand-in", "feedback": "",
                "build_output": "", "test_output": "", "run_output": "", "run_exit_code": None, "tests_passed": 0,
                "tests_failed": 0, "ms": 1}

    psrv, pport = start(PinkyHandler)
    db = DatabaseManager()
    pid = db.create_project("mp_run", str(cfg.PROJECTS_DIR / "mp_run"))
    (sid,) = db.enqueue_pipeline_steps(pid, [AT.greeter_step()])
    eng = RE.RunEngine(db, hosts=["127.0.0.1"], port=pport, advisor=RE.ManualAdvisor(cfg.TOOLS_DIR),
                       verifier=windows_ok, probe_timeout=2, attempt_timeout=10, coder_profile=cat.profile("code-b"))
    quiet(eng.run_project, pid)
    req = Pinky.received[0] if Pinky.received else {}
    check("the try carries the chosen profile (code-b), its model and settings",
          req.get("profile") == "code-b" and req.get("model") == "coder-b:14b" and req.get("think") is None
          and req.get("options", {}).get("num_ctx") == 8192 and req.get("options", {}).get("timeout") == 100,
          {k: req.get(k) for k in ("profile", "model", "think", "options")})
    att = db.get_attempts(sid)
    settings = json.loads(att[0].get("model_settings_json") or "{}") if att else {}
    check("the try's row records the profile and its settings",
          att and att[0].get("model_profile") == "code-b" and settings.get("num_ctx") == 8192
          and settings.get("model") == "coder-b:14b", att[0].get("model_profile") if att else None)
    eng2 = RE.RunEngine(db, hosts=["127.0.0.1"], port=pport)
    check("no profile given: the coder role's default from the list", eng2.coder_profile.name == "code-a")
    req_text = RE.build_advice_request({"step_id": 1, "step_name": "x", "work_order_json": "{}"}, 1, [], "", "", [],
                                       coder_label="Coder B")
    check("the advice request names the coder from its profile (not a fixed model name)",
          "(Coder B)" in req_text and "Qwen 2.5" not in req_text)
    adv = RE.GeminiAdvisor(client=object(), profile=cat.profile("cloud-2-advice"))
    check("the advisor's temperature and reply size come from its profile", (adv.temperature, adv.max_tokens) == (0.3, 1000))
    code, said = quiet(RE.main, ["run_engine.py", "--project", "mp_run", "--use", "coder=cloud-1", "--status"])
    # (1.0.2) the refusal is EXPECTED here: it is caught and checked, not printed (an expected [STOP] would show red)
    check("run_engine --use coder=<a cloud profile>: refused before anything is sent (exit 2), with a plain [STOP]",
          code == 2 and "[STOP]" in said and "needs an ollama profile" in said, (code, said[-300:]))

    # =============================================================== 9. local planner door
    print("\n9. The local planner door")
    import local_planner_client as LP
    bodies, switched = [], []

    def transport(method, url, body, timeout):
        if url.endswith("/api/tags"):
            return {"models": [{"name": "coder-a:7b"}]}
        if url.endswith("/health"):
            return {"busy": False}
        bodies.append(body)
        return {"message": {"content": '{"a": 1}', "thinking": ""}, "done_reason": "stop", "prompt_eval_count": 10,
                "eval_count": 5}

    c = LP.LocalPlannerClient(hosts=["127.0.0.1"], transport=transport, say=lambda s: None,
                              switch=lambda: switched.append(1))
    c.generate_json("s", "p")
    c.generate_json("s", "p")
    b = bodies[0]
    check("default profile plan-a: window, reply size, thinking, temperature, top_p, top_k",
          b["model"] == "coder-a:7b" and b["think"] is True and b["options"] == {"num_ctx": 32768, "num_predict": 8192,
                                                                                 "temperature": 0.6, "top_p": 0.9,
                                                                                 "top_k": 30}, b)
    check("the model-switch step runs once, before the first call", switched == [1])
    bodies.clear()
    c2 = LP.LocalPlannerClient(hosts=["127.0.0.1"], transport=transport, say=lambda s: None,
                               profile=cat.profile("code-b"), model="coder-a:7b")
    c2.generate_json("s", "p")
    check("another profile; think null (not sent): no 'think' field sent", "think" not in bodies[0]
          and bodies[0]["options"]["num_ctx"] == 8192 and c2.model == "coder-a:7b", bodies[0])
    try:
        LP.LocalPlannerClient(profile=cat.profile("cloud-1"))
        msg = ""
    except LP.PlannerError as e:
        msg = e.kind
    check("a cloud profile for the local door: refused", msg == "BAD_PROFILE", msg)
    import ingest as IN
    plan = cat.profile("plan-a")
    other = IN.local_switch_profile(plan, "other:13b")
    check("(1.0.1) ingest --planner local --model NAME: the switch loads NAME with the profile's window",
          other.model == "other:13b" and other.num_ctx == plan.num_ctx and plan.model == "coder-a:7b"
          and IN.local_switch_profile(plan, "") is plan and IN.local_switch_profile(plan, plan.model) is plan,
          (other.model, plan.model))

    for srv in (oll, wsrv, psrv):
        srv.shutdown()
    failed = [r for r in RESULTS if not r[1]]
    print()
    if failed:
        print(f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED:")
        for name, _, detail in failed:
            print(f"  - {name}  {detail}")
        return 1
    print(f"ALL {len(RESULTS)} CHECKS PASSED")
    return 0


if __name__ == "__main__":
    import run_log
    try:
        code = run_log.run("check_model_profiles", main)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(code)

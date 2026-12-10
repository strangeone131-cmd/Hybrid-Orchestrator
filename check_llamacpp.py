r"""check_llamacpp.py - self-check of the llama.cpp door (llamacpp_client.py), the llamacpp profiles
(model_profiles.py 1.1.0) and checker_trial.py's llama.cpp trials (1.10.0) - roadmap 40 step L2, CR 97.

VERSION 1.1.0  (2026-12-08, CR 107; 1.0.0 CR 97)

Runs on any computer with NO Pinky, NO llama.cpp server and NO Ollama, in a temporary workspace (your real data
folder is NOT touched). Pinky is a STAND-IN held in this file: a llama.cpp router (its preset list, load and unload,
the card measure, chat answers from a list), Ollama's /api/ps and the worker's /health. The check uses its OWN
made-up model profile list.
  1. llamacpp profiles: a good one loads and is shown; every wrong form gives a plain message (thinking not said,
     thinking on without a cap, a cap with thinking off, a wrong effort, answer + cap not below the window, a
     relative or odd file path, a forbidden or odd load setting, an Ollama-only setting); no role takes one; the
     Ollama door and Pinky's worker refuse one; the preset file made from the profiles (only llamacpp profiles,
     their file, window, extra file and load settings; LF line endings); --llama-presets
  2. the switch: Ollama empty, another preset unloaded first, ours loaded, exactly one loaded, the card measure;
     STOPS for Ollama holding a model or not answering, a preset the server does not have, a server that is not
     a router or does not answer, a load that fails or takes too long, two models loaded, a model under the card
     floor, a busy worker; a card the server did not measure is a WARNING and the switch goes on; every switch is
     logged. (1.1.0, CR 107) Ollama NOT RUNNING (connection refused) is fine: the switch goes on, says so and records
     it; a refused llama.cpp server still STOPS; a real refused connection and a real time-out are told apart;
     "status" still shows llama.cpp when Ollama is not running
  3. the requests: exactly what is sent (the preset, the texts, the answer cap + the thinking cap, sampling, the seed,
     thinking off = effort "none", thinking on = the cap, its message and the effort, the answer form as a JSON form);
     the answer and the thinking read apart; cut off, window full, empty and too-large prompts; the switch runs once
  4. checker_trial with a llama.cpp checker: --setting think_budget / effort / min_p / think (num_ctx refused); a
     whole --micro trial through the stand-in (the switch before the first call, the seed and the cap in every
     request, the preset recorded); --dispute needs the checker and the maker on the same engine; a --dispute trial
     with both on llama.cpp switches the maker in and the checker back each round
Expected refusals are caught and checked; they are never shown in red or yellow.

Usage (from C:\AI\Orchestrator\code):
    python check_llamacpp.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.1.0  2026-12-08  CR 107: Ollama NOT RUNNING (connection refused) is fine - 4 checks in section 2 and a new section 2b
                   (a real refused port vs a real time-out; 'status' with Ollama not running): 83 checks.
1.0.0  2026-12-08  new (CR 97).
"""

import io
import os
import sys
import json
import tempfile
import contextlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="checkllamacpp_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)
os.environ.pop("ORCHESTRATOR_PRACTICE", None)
GG = "/mnt/data/llama_models/gemma.gguf"
QQ = "/mnt/data/llama_models/qwen.gguf"
TEST_LIST = {
    "format": "orchestrator model profiles 1",
    "profiles": {
        "code-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 16384, "num_predict": 2048,
                   "think": False, "temperature": 0.1, "timeout": 120},
        "make-a": {"provider": "ollama", "model": "maker-a:7b", "num_ctx": 32768, "num_predict": 8192,
                   "think": False, "temperature": 0.6, "timeout": 600},
        "check-b": {"provider": "ollama", "model": "checker-b:2b", "num_ctx": 4096, "num_predict": 1024,
                    "think": False, "temperature": 0.1, "timeout": 300},
        "cloud-1": {"provider": "gemini", "model": "cloud-model-1", "timeout": 90, "spacing": 12.0},
        "lc-check": {"provider": "llamacpp", "model": "gemma-x", "gguf": GG, "num_ctx": 8192, "num_predict": 2048,
                     "think": False, "temperature": 0.1, "top_k": 40, "timeout": 300},
        "lc-think": {"provider": "llamacpp", "model": "gemma-x", "gguf": GG, "num_ctx": 16384, "num_predict": 2048,
                     "think": True, "think_budget": 512, "think_budget_message": "Stop now.", "effort": "medium",
                     "temperature": 1.0, "top_p": 0.95, "min_p": 0.0, "timeout": 600,
                     "server": {"n-cpu-moe": 4, "flash-attn": "on", "no-mmap": True}},
        "lc-make": {"provider": "llamacpp", "model": "qwen-x", "gguf": QQ, "ple": "/mnt/data/llama_models/table.gguf",
                    "num_ctx": 32768, "num_predict": 4096, "think": False, "temperature": 0.6, "timeout": 900},
    },
    "roles": {"coder": "code-a", "local_planner": "make-a", "planner": ["cloud-1"], "reviewer": ["cloud-1"],
              "advisor": "cloud-1", "checker": "check-b"},
}
(TMP / "test_profiles.json").write_text(json.dumps(TEST_LIST), encoding="utf-8")
os.environ["ORCHESTRATOR_MODEL_PROFILES"] = str(TMP / "test_profiles.json")   # BEFORE the conductor files load

import conductor_config as cfg                     # noqa: E402
import model_profiles as MP                        # noqa: E402
import local_planner_client as LP                  # noqa: E402
import llamacpp_client as LC                       # noqa: E402
from engine import schemas                         # noqa: E402
import checker_trial as CT                         # noqa: E402

RESULTS = []
PROFILES = cfg.MODEL_PROFILES


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = fn(*a, **k)
    return rc, out.getvalue()


def refused(fn, *words):
    """(kind, message) of the expected refusal, or None when nothing was refused."""
    try:
        fn()
    except (MP.ProfileError, LP.PlannerError, CT.TrialError) as e:
        text = str(e)
        return all(w in text for w in words), text
    return False, "nothing was refused"


# ====================================================================================== the stand-in Pinky
class FakePinky:
    """A stand-in for Pinky: llama.cpp's router (port 9931), Ollama's /api/ps (11434), the worker's /health (5000)."""

    def __init__(self, presets=("lc-check", "lc-think", "lc-make"), loaded=(), mib=8290.0, replies=()):
        self.status = {p: "unloaded" for p in presets}
        for p in loaded:
            self.status[p] = "loaded"
        self.mib = {p: mib for p in presets}             # None = not measured
        self.ollama = []                                 # names Ollama has loaded
        self.ollama_down = False
        self.ollama_off = False                          # (1.1.0) Ollama not running: the connection is refused
        self.server_down = False
        self.server_refused = False                      # (1.1.0) the llama.cpp server not running
        self.not_router = False
        self.worker_busy = False
        self.load_fails = False
        self.load_sticks = False
        self.load_also = ""                              # a second preset that turns up loaded (two models)
        self.replies = list(replies)
        self.calls = []                                  # (method, port, path, body)
        self.chats = []                                  # every chat request body

    def entry(self, p):
        e = {"id": p, "status": {"value": self.status[p]}, "path": f"/models/{p}.gguf"}
        if self.status[p] == "loaded" and self.mib.get(p) is not None:
            e["memory"] = {"status": "measured", "effective": {"n_ctx": 8192, "devices": [
                {"kind": "device", "name": "CUDA0", "model": int(self.mib[p] * 0.8 * 1048576),
                 "context": int(self.mib[p] * 0.15 * 1048576), "compute": int(self.mib[p] * 0.05 * 1048576)},
                {"kind": "host", "name": "Host", "model": 999 * 1048576, "context": 0, "compute": 0}]}}
        return e

    def __call__(self, method, url, body, timeout):
        rest = url.split("//", 1)[1]
        hostport, _, path = rest.partition("/")
        port = int(hostport.rsplit(":", 1)[1])
        path = "/" + path
        self.calls.append((method, port, path, body))
        if port == 11434:
            if self.ollama_off:
                err = LP.PlannerError("NETWORK", "No answer (stand-in: Connection refused)")
                err.refused = True
                raise err
            if self.ollama_down:
                raise LP.PlannerError("NETWORK", "No answer (stand-in Ollama is away)")
            return {"models": [{"name": n} for n in self.ollama]}
        if port == 5000:
            return {"busy": self.worker_busy}
        if self.server_down:
            raise LP.PlannerError("NETWORK", "No answer (stand-in llama.cpp server is away)")
        if self.server_refused:
            err = LP.PlannerError("NETWORK", "No answer (stand-in: Connection refused)")
            err.refused = True
            raise err
        if path == "/models":
            if self.not_router:
                return {"object": "list", "models": []}
            for p, st in list(self.status.items()):       # a load "finishes" at the next look
                if st == "loading" and not self.load_sticks:
                    self.status[p] = "unloaded" if self.load_fails else "loaded"
                    if self.load_also and not self.load_fails:
                        self.status[self.load_also] = "loaded"
            return {"data": [self.entry(p) for p in self.status]}
        if path == "/models/unload":
            self.status[body["model"]] = "unloaded"
            return {"success": True}
        if path == "/models/load":
            self.status[body["model"]] = "loading"
            return {"success": True}
        if path == "/v1/chat/completions":
            self.chats.append(body)
            if self.status.get(body["model"]) != "loaded":
                raise LP.PlannerError("BAD_REQUEST", f"model {body['model']} is not loaded")
            r = self.replies.pop(0) if self.replies else {"text": "{}"}
            if r.get("preset") and r["preset"] != body["model"]:
                raise LP.PlannerError("BAD_REQUEST", f"stand-in: expected {r['preset']}, got {body['model']}")
            if r.get("match") and r["match"] not in body["messages"][1]["content"]:
                return {"choices": [{"message": {"content": "{\"wrong\": \"question\"}"}, "finish_reason": "stop"}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
            text = json.dumps(r["reply"]) if "reply" in r else r.get("text", "")
            usage = r.get("usage", (300, 80))
            return {"choices": [{"message": {"content": text, "reasoning_content": r.get("thinking", "")},
                                 "finish_reason": r.get("finish", "stop")}],
                    "usage": {"prompt_tokens": usage[0], "completion_tokens": usage[1]},
                    "timings": {"predicted_n": usage[1], "predicted_per_second": 37.4}}
        raise LP.PlannerError("BAD_REQUEST", f"stand-in: no such path {path}")


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def door(name, fake, log=None):
    clock = Clock()
    c = LC.LlamaCppClient(PROFILES.profile(name), hosts=("pinky-test",), transport=fake,
                          log_path=log or (TMP / "door.jsonl"), say=lambda s: None, sleep=clock.sleep, clock=clock)
    return c


# ====================================================================================== 1. profiles
def section_1():
    print("1. llamacpp profiles (model_profiles 1.1.0)")
    p = PROFILES.profile("lc-think")
    check("a good llamacpp profile loads: preset = its name, its file, thinking on with a cap of 512, effort medium",
          p.is_llamacpp and not p.is_local and p.preset == "lc-think" and p.gguf == GG and p.think is True
          and p.think_budget == 512 and p.effort == "medium" and p.reply_cap == 2048 + 512)
    check("thinking off: the reply cap is the answer cap alone",
          PROFILES.profile("lc-check").reply_cap == 2048 and not PROFILES.profile("lc-check").think)
    line = p.one_line()
    check("shown in one line: llama.cpp, model, window, answer cap, thinking capped, effort, sampling",
          "lc-think: llama.cpp gemma-x, context 16384, answer up to 2048, thinking on, capped at 512 tokens, effort "
          "medium, temperature 1.0, top_p 0.95, min_p 0.0" in line, line)
    s = p.settings()
    check("its settings (for the records) name the provider, preset, file, cap and load settings",
          s["provider"] == "llamacpp" and s["preset"] == "lc-think" and s["gguf"] == GG and s["think_budget"] == 512
          and s["server"] == {"n-cpu-moe": 4, "flash-attn": "on", "no-mmap": True} and s["effort"] == "medium")

    def broken(change, *words):
        data = json.loads(json.dumps(TEST_LIST))
        change(data["profiles"]["lc-think"])
        return refused(lambda: MP.parse(data, TMP / "x.json"), *words)
    cases = [
        ("thinking not said (null)", lambda d: d.update(think=None), "'think' must be true or false"),
        ("thinking on without a cap", lambda d: d.pop("think_budget"), "'think_budget' is missing"),
        ("a cap with thinking off", lambda d: d.update(think=False), "only used with thinking on"),
        ("a wrong effort", lambda d: d.update(effort="tiny"), "'effort' must be one of minimal, low"),
        ("answer + cap not below the window", lambda d: d.update(num_ctx=2560), "must be smaller than the window"),
        ("a relative file path", lambda d: d.update(gguf="models/gemma.gguf"), "'gguf' must be the file's full path"),
        ("a path with a space", lambda d: d.update(gguf="/mnt/my models/g.gguf"), "'gguf' must be the file's full path"),
        ("a path going up (..)", lambda d: d.update(gguf="/mnt/a/../b.gguf"), "'gguf' must be the file's full path"),
        ("no model file", lambda d: d.pop("gguf"), "'gguf' must be"),
        ("a forbidden load setting (the window)", lambda d: d["server"].update({"ctx-size": 4096}), "may not set 'ctx-size'"),
        ("a load setting with ; in it", lambda d: d["server"].update({"cache-type-k": "q8_0;x"}), "without ; [ ] # ="),
        ("a load setting with dashes in front", lambda d: d["server"].update({"--n-cpu-moe": 3}), "without the dashes"),
        ("an Ollama-only setting", lambda d: d.update(temperature_step=0.1), "unknown setting"),
        ("a cap message over two lines", lambda d: d.update(think_budget_message="a\nb"), "one line of text"),
    ]
    for label, change, word in cases:
        ok, text = broken(change, word)
        check(f"refused with a plain message: {label}", ok, text)
    data = json.loads(json.dumps(TEST_LIST))
    data["roles"]["checker"] = "lc-check"
    ok, text = refused(lambda: MP.parse(data, TMP / "x.json"), "the role 'checker' needs an ollama profile")
    check("no role takes a llamacpp profile (the checker role stays on Ollama)", ok, text)
    ok, text = refused(lambda: LP.LocalPlannerClient(profile=PROFILES.profile("lc-check")), "BAD_PROFILE")
    check("the Ollama door refuses a llamacpp profile", ok, text)
    ok, text = refused(lambda: PROFILES.profile("lc-check").pinky_fields(), "Pinky can only use ollama")
    check("Pinky's worker (coding requests) refuses a llamacpp profile", ok, text)
    ok, text = refused(lambda: LC.LlamaCppClient(PROFILES.profile("check-b")), "BAD_PROFILE")
    check("the llama.cpp door refuses an Ollama profile", ok, text)
    ini = PROFILES.llama_presets_text("2026-12-08T12:00")
    sections = [l for l in ini.splitlines() if l.startswith("[")]
    check("the preset file: [*] with parallel = 1, then one section per llamacpp profile (sorted), none for the others",
          sections == ["[*]", "[lc-check]", "[lc-make]", "[lc-think]"] and "parallel = 1" in ini
          and "check-b" not in ini and ini.startswith("version = 1\n"), ini)
    block = ini.split("[lc-think]")[1]
    check("a section holds the model file, the window and the load settings (true written as true)",
          f"model = {GG}" in block and "ctx-size = 16384" in block and "n-cpu-moe = 4" in block
          and "flash-attn = on" in block and "no-mmap = true" in block and "temperature" not in block, block)
    check("the extra file (ple) of a profile that has one; nothing sent per request is in the file",
          "ple = /mnt/data/llama_models/table.gguf" in ini.split("[lc-make]")[1].split("[lc-think]")[0]
          and "think" not in ini.split("[*]")[1].replace("lc-think", "") and "reasoning" not in ini.split("[*]")[1])
    rc, out = quiet(MP.main, ["--llama-presets"])
    path = TMP / "pinky_setup" / MP.PRESETS_NAME
    raw = path.read_bytes() if path.is_file() else b""
    check("--llama-presets writes data\\pinky_setup\\llama_presets.ini with LF line endings and says where",
          rc == 0 and raw.startswith(b"version = 1\n") and b"\r" not in raw and "preset file written (3 preset(s))" in out,
          out[-300:])
    rc, out = quiet(MP.main, ["--presets"])
    check("an unknown option: a plain PROBLEM, exit 1", rc == 1 and "unknown option" in out)
    plain = json.loads(json.dumps(TEST_LIST))
    for k in ("lc-check", "lc-think", "lc-make"):
        del plain["profiles"][k]
    ok, text = refused(lambda: MP.write_llama_presets(MP.parse(plain, TMP / "plain.json")), "has no llamacpp profile")
    check("a list without llamacpp profiles: no preset file is made", ok, text)


# ====================================================================================== 2. the switch
def section_2():
    print("2. the switch (one model on both engines, the card floor)")
    fake = FakePinky(loaded=("lc-make",))
    c = door("lc-check", fake, TMP / "switch.jsonl")
    rec = c.load()
    order = [(m, port, path) for m, port, path, _ in fake.calls]
    ps_at = order.index(("GET", 11434, "/api/ps"))
    unload_at = order.index(("POST", 9931, "/models/unload"))
    load_at = order.index(("POST", 9931, "/models/load"))
    check("Ollama is asked first, the other preset is unloaded, then ours is loaded",
          ps_at < unload_at < load_at and [b for m, p_, pa, b in fake.calls if pa == "/models/unload"] == [{"model": "lc-make"}]
          and [b for m, p_, pa, b in fake.calls if pa == "/models/load"] == [{"model": "lc-check"}], order)
    check("after the switch exactly one preset is loaded, ours, and the card measure is in the record",
          [p for p, st in fake.status.items() if st == "loaded"] == ["lc-check"] and rec["unloaded"] == ["lc-make"]
          and rec["card_mib"] is not None and abs(rec["card_mib"] - 8290) < 1 and not rec["warning"], rec)
    logged = [json.loads(l) for l in (TMP / "switch.jsonl").read_text(encoding="utf-8").splitlines()]
    check("the switch is written to the log", logged and logged[-1]["purpose"] == "switch"
          and logged[-1]["preset"] == "lc-check" and logged[-1]["error"] == "")
    fake2 = FakePinky(loaded=("lc-check",))
    rec = door("lc-check", fake2).load()
    check("already loaded: nothing is loaded again", rec["loaded_already"]
          and not [1 for c_ in fake2.calls if c_[2] in ("/models/load", "/models/unload")])

    def stop(set_up, kind, *words, name="lc-check"):
        f = FakePinky()
        set_up(f)
        c_ = door(name, f, TMP / "stops.jsonl")
        try:
            c_.load()
        except LP.PlannerError as e:
            return e.kind == kind and all(w in e.message for w in words), f"{e.kind}: {e.message}", f
        return False, "no stop", f
    ok, text, f = stop(lambda f: f.ollama.append("qwen3.6:35b"), "MODEL_SWITCH", "Ollama has qwen3.6:35b loaded",
                       "ollama stop qwen3.6:35b")
    check("STOP: Ollama holds a model (nothing is loaded on llama.cpp)", ok and not [1 for c_ in f.calls if c_[2] == "/models/load"], text)
    ok, text, _ = stop(lambda f: setattr(f, "ollama_down", True), "MODEL_SWITCH", "Ollama did not answer")
    check("STOP: Ollama does not answer (both engines are checked)", ok, text)
    # (1.1.0, CR 107) Ollama set aside: not running = holds nothing
    fake4 = FakePinky(loaded=("lc-make",))
    fake4.ollama_off = True
    c4 = door("lc-check", fake4)
    said4 = []
    c4.say = said4.append
    try:
        rec4 = c4.load()
        err4 = ""
    except LP.PlannerError as e:
        rec4, err4 = {}, f"{e.kind}: {e.message}"
    check("Ollama NOT RUNNING (connection refused): the switch goes on, unloads the other preset and loads ours",
          not err4 and [p for p, st in fake4.status.items() if st == "loaded"] == ["lc-check"], err4 or fake4.status)
    check("... it says so on screen and records 'ollama': 'not running' in the switch record",
          rec4.get("ollama") == "not running" and any("Ollama is not running" in s for s in said4), (rec4, said4))
    rec5 = door("lc-check", FakePinky()).load()
    check("... with Ollama running and empty the record says 'running'", rec5.get("ollama") == "running", rec5)
    ok, text, _ = stop(lambda f: setattr(f, "server_refused", True), "NO_PINKY", "did not answer on any address")
    check("STOP: a refused llama.cpp server is still a stop (only the Ollama question reads a refusal)", ok, text)
    ok, text, _ = stop(lambda f: f.status.pop("lc-check"), "MODEL_MISSING", "no preset 'lc-check'", "--llama-presets")
    check("STOP: the server has no preset for the profile (make the preset file again)", ok, text)
    ok, text, _ = stop(lambda f: setattr(f, "not_router", True), "NO_PINKY", "not as a llama.cpp router")
    check("STOP: the server is not in router mode", ok, text)
    ok, text, _ = stop(lambda f: setattr(f, "server_down", True), "NO_PINKY", "did not answer on any address")
    check("STOP: the llama.cpp server does not answer", ok, text)
    ok, text, _ = stop(lambda f: setattr(f, "load_fails", True), "MODEL_SWITCH", "did not load 'lc-check'")
    check("STOP: the load fails", ok, text)
    ok, text, _ = stop(lambda f: setattr(f, "load_sticks", True), "MODEL_SWITCH", "was not loaded within")
    check("STOP: the load takes longer than the load time limit", ok, text)
    ok, text, _ = stop(lambda f: setattr(f, "load_also", "lc-make"), "MODEL_SWITCH", "exactly one model")
    check("STOP: two models are loaded after the load", ok, text)
    ok, text, _ = stop(lambda f: f.mib.update({"lc-check": 3000.0}), "MODEL_SWITCH", "only 3000 MiB", "6144")
    check("STOP: the model holds less than the 6,144 MiB floor on the card", ok, text)
    ok, text, _ = stop(lambda f: setattr(f, "worker_busy", True), "WORKER_BUSY", "serial")
    check("STOP: Pinky's worker is busy (everything is serial)", ok, text)
    f = FakePinky()
    f.mib["lc-check"] = None
    said = []
    c_ = door("lc-check", f)
    c_.say = said.append
    rec = c_.load()
    check("a card the server did not measure: a WARNING, shown and recorded, and the switch goes on",
          rec["card_mib"] is None and "did not report" in rec["warning"] and any("WARNING" in s for s in said), said)

    class Odd(FakePinky):                            # after the load is asked for, the model list turns odd
        def __call__(self, method, url, body, timeout):
            out = super().__call__(method, url, body, timeout)
            if method == "GET" and url.endswith("/models") and any(c_[2] == "/models/load" for c_ in self.calls):
                return {"data": "odd"}
            return out
    f = Odd()
    try:
        door("lc-check", f).load()
        check("an odd answer during the switch is still a failed switch (MODEL_SWITCH), never 'go on'", False, "no stop")
    except LP.PlannerError as e:
        check("an odd answer during the switch is still a failed switch (MODEL_SWITCH), never 'go on'",
              e.kind == "MODEL_SWITCH" and "BAD_ANSWER" in e.message, f"{e.kind}: {e.message}")
    logged = [json.loads(l) for l in (TMP / "stops.jsonl").read_text(encoding="utf-8").splitlines()]
    check("a stopped switch is logged with its reason", any(r.get("error", "").startswith("MODEL_SWITCH") for r in logged))


def section_2b():
    """(1.1.0, CR 107) The real connection tells 'nothing listens' (Ollama not running) apart from 'no answer in time'
    (Ollama hanging); 'status' with Ollama not running."""
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    free = s.getsockname()[1]
    s.close()                                            # nothing listens on this port now
    r1 = None
    try:
        LC.http_transport("GET", f"http://127.0.0.1:{free}/api/ps", None, 10.0)
    except LP.PlannerError as e:
        r1 = e
    check("the real connection: a port where nothing listens is REFUSED (= Ollama not running)",
          r1 is not None and r1.kind == "NETWORK" and getattr(r1, "refused", False), r1 and r1.message)
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)                                        # takes the connection but never answers
    quiet = srv.getsockname()[1]
    r2 = None
    try:
        LC.http_transport("GET", f"http://127.0.0.1:{quiet}/api/ps", None, 1.0)
    except LP.PlannerError as e:
        r2 = e
    finally:
        srv.close()
    check("the real connection: a server that never answers is a TIME-OUT, not a refusal (= Ollama hanging: stop)",
          r2 is not None and r2.kind == "NETWORK" and not getattr(r2, "refused", False), r2 and r2.message)
    out = []
    fake6 = FakePinky(loaded=("lc-check",))
    fake6.ollama_off = True
    LC.describe_engines(transport=fake6, hosts=("pinky-test",), say=out.append)
    check("'status' with Ollama not running: says so and still lists the llama.cpp presets",
          any("not running" in s for s in out) and any("lc-check: loaded" in s for s in out), out)


# ====================================================================================== 3. the requests
def section_3():
    print("3. the requests and the answers")
    form = schemas.check_form(["A1"], ["C1"], ["R0.1"])
    fake = FakePinky(replies=[{"reply": {"ok": 1}, "thinking": "let me see", "usage": (400, 120)},
                              {"reply": {"ok": 2}}])
    c = door("lc-check", fake, TMP / "req.jsonl")
    c.options["seed"] = 3
    out = c.generate("SYS", "PROMPT", purpose="check N1.1", form=form)
    b = fake.chats[0]
    check("thinking OFF: effort 'none', no cap, max_tokens = the answer cap, the profile's sampling and the seed",
          b["model"] == "lc-check" and b["reasoning_effort"] == "none" and "reasoning_budget_tokens" not in b
          and b["max_tokens"] == 2048 and b["temperature"] == 0.1 and b["top_k"] == 40 and b["seed"] == 3
          and "top_p" not in b and b["stream"] is False, b)
    check("the texts and the answer form as a JSON form (the same form as Ollama gets)",
          b["messages"] == [{"role": "system", "content": "SYS"}, {"role": "user", "content": "PROMPT"}]
          and b["response_format"]["type"] == "json_schema"
          and b["response_format"]["json_schema"]["schema"] == schemas.for_ollama(form), b.get("response_format"))
    check("the answer and the thinking are read apart; the tokens and the time come back as from the Ollama door",
          out["text"] == '{"ok": 1}' and out["thinking"] == "let me see" and out["prompt_tokens"] == 400
          and out["output_tokens"] == 120 and set(out) == {"text", "thinking", "finish_reason", "prompt_tokens",
                                                           "output_tokens", "seconds", "tries", "model"}, out)
    loads = [x for x in fake.calls if x[2] == "/models/load"]
    c.generate_json("SYS", "PROMPT 2", purpose="again")
    check("the switch ran once, before the first call (not again for the second)",
          len(loads) == 1 and len([x for x in fake.calls if x[2] == "/models/load"]) == 1
          and fake.chats[1]["response_format"] == {"type": "json_object"})
    rec = [json.loads(l) for l in (TMP / "req.jsonl").read_text(encoding="utf-8").splitlines()]
    chat = [r for r in rec if r.get("purpose") == "check N1.1"][0]
    check("the log holds the thinking, the reply, what was sent (without the texts) and the profile's settings",
          chat["thinking"] == "let me see" and chat["sent"]["seed"] == 3 and "messages" not in chat["sent"]
          and chat["profile_settings"]["preset"] == "lc-check" and chat["reply_cap"] == 2048)
    fake = FakePinky(replies=[{"reply": {"ok": 1}, "thinking": "short"}])
    c = door("lc-think", fake)
    c.options.update(seed=1, presence_penalty=0.5)
    c.generate("S", "P", purpose="t", json_mode=False)
    b = fake.chats[0]
    check("thinking ON: the cap (reasoning_budget_tokens), its message, the effort; max_tokens = answer + cap",
          b["reasoning_budget_tokens"] == 512 and b["reasoning_budget_message"] == "Stop now."
          and b["reasoning_effort"] == "medium" and b["max_tokens"] == 2560 and b["min_p"] == 0.0
          and b["top_p"] == 0.95 and "response_format" not in b, b)
    check("a trial-only extra (presence_penalty) goes with the request", b.get("presence_penalty") == 0.5)

    def bad(reply, kind, *words, prompt="P"):
        f = FakePinky(replies=[reply])
        c_ = door("lc-check", f)
        try:
            c_.generate("S", prompt, purpose="x")
        except LP.PlannerError as e:
            return e.kind == kind and all(w in e.message for w in words), f"{e.kind}: {e.message}", f
        return False, "no error", f
    ok, text, _ = bad({"text": "{}", "finish": "length"}, "TRUNCATED", "2048-token limit")
    check("a reply cut off at the cap is TRUNCATED (a cut-off: not usable)", ok, text)
    ok, text, _ = bad({"text": "{}", "usage": (7000, 1200)}, "CONTEXT_FULL", "filled the 8192")
    check("prompt + reply filling the window is CONTEXT_FULL", ok, text)
    ok, text, _ = bad({"text": "  ", "thinking": "long thoughts"}, "EMPTY", "thinking 13 characters")
    check("an empty answer (all thinking) is EMPTY", ok, text)
    ok, text, f = bad({"text": "{}"}, "PROMPT_TOO_LARGE", "Nothing was sent", prompt="x" * 20000)
    check("a prompt too large for the window + the caps: nothing is sent (no switch, no request)",
          ok and not f.chats and not f.calls, text)
    f = FakePinky(replies=[{"text": "not json"}])
    c_ = door("lc-check", f)
    ok, text = refused(lambda: c_.generate_json("S", "P"), "BAD_JSON")
    check("a reply that is not JSON: BAD_JSON (not usable, not a machine stop)", ok, text)

    class Down(FakePinky):
        def __call__(self, method, url, body, timeout):
            if url.endswith("/v1/chat/completions"):
                raise LP.PlannerError("SERVER", "stand-in: HTTP 500")
            return super().__call__(method, url, body, timeout)
    c_ = door("lc-check", Down())
    ok, text = refused(lambda: c_.generate("S", "P"), "SERVER")
    check("the server failing a request comes back as its machine kind (SERVER: it stops a trial)", ok, text)


# ====================================================================================== 4. checker_trial
DESIGN = "# Tiny Program\n\nShows Hello world 3 times, one line per second, then closes after 3 s.\n"


def node(nid, name, acceptance):
    return {"id": nid, "name": name, "kind": "leaf", "purpose": f"the {name} part of the tiny program",
            "contract": {"provides": [f"{name}.Run()"], "needs": []}, "constraints": ["no window code"],
            "acceptance": acceptance, "owned_classes": [name]}


SET = {
    "format": "orchestrator checker test 1", "about": "made-up set of check_llamacpp.py",
    "designs": {"tiny": "DD/tiny.md"},
    "bar": {"critical_min_share": 0.66, "faults_caught_min": 2, "false_alarms_max": 0,
            "valid_answers_min_share": 0.95, "cut_offs_max": 0, "right_reason_min": 1},
    "pieces": [
        {"id": "G1", "design": "tiny", "expect": "PASS", "critical": False, "fault": "", "keywords": [],
         "node": node("N1.1", "TinyLogic", ["3 lines in all"])},
        {"id": "G2", "design": "tiny", "expect": "PASS", "critical": False, "fault": "", "keywords": [],
         "node": node("N1.2", "TinyWindow", ["closes after 3 s"])},
        {"id": "F1", "design": "tiny", "expect": "FAIL", "critical": True, "fault": "only 2 lines",
         "keywords": ["3 lines", "three"], "node": node("N1.1", "TinyLogic", ["2 lines in all"])},
        {"id": "F2", "design": "tiny", "expect": "FAIL", "critical": False, "fault": "closes after 2 s",
         "keywords": ["3 s"], "node": node("N1.2", "TinyWindow", ["closes after 2 s"])},
    ],
}


def mv(answer, cite="", why=""):
    return {"answer": answer, "cite": cite, "why": why}


def mk(answer, cite, why="", new_text="", rule_words=""):
    return {"why": why, "rule_words": rule_words, "answer": answer, "cite": cite, "new_text": new_text}


def micro_replies(preset):
    """The micro-checks of the four parts, as in check_checker_trial section 10 (9 calls)."""
    r = [("EVERY RULE", mv("no", "", "nothing added")), ("rule R0.1", mv("keep", "A1", "it closes after 3 s")),
         ("EVERY RULE", mv("no", "", "nothing added")), ("line A1", mv("no", "R0.1", "the rule wants 3 lines")),
         ("EVERY RULE", mv("no", "", "nothing added")), ("value 2 s", mv("no", "", "the rule says 3 s")),
         ("rule R0.1", mv("break", "A1", "closes too early")),
         ("THE PARTS OF THE PROGRAM", mv("N1.2", "", "this part closes")), ("EVERY RULE", mv("no", "", "nothing added"))]
    return [{"preset": preset, "match": m, "reply": a, "thinking": "a few thoughts"} for m, a in r]


def section_4():
    print("4. checker_trial with a llama.cpp checker (1.10.0)")
    (TMP / "DD").mkdir(parents=True, exist_ok=True)
    (TMP / "DD" / "tiny.md").write_text(DESIGN, encoding="utf-8")
    (TMP / "checker_tests").mkdir(parents=True, exist_ok=True)
    (TMP / "checker_tests" / "tiny.json").write_text(json.dumps(SET), encoding="utf-8")
    think = PROFILES.profile("lc-think")
    prof, ch = CT.apply_set(think, ["think_budget=256", "effort=low", "min_p=0.05"])
    check("--setting think_budget / effort / min_p on a llama.cpp profile: applied, named, the preset unchanged",
          prof.think_budget == 256 and prof.effort == "low" and prof.min_p == 0.05 and prof.preset == "lc-think"
          and prof.name == "lc-think+think_budget=256,effort=low,min_p=0.05" and ch["think_budget"] == 256, prof.name)
    prof, _ = CT.apply_set(think, ["think=false"])
    check("--setting think=false on a llama.cpp profile drops the cap, its message and the effort",
          prof.think is False and prof.think_budget is None and not prof.effort and prof.reply_cap == 2048)
    ok, text = refused(lambda: CT.apply_set(think, ["num_ctx=4096"]), "fixed when the model is LOADED")
    check("--setting num_ctx on a llama.cpp profile is refused (a load setting: profile + preset file)", ok, text)
    ok, text = refused(lambda: CT.apply_set(think, ["effort=tiny"]), "'effort' must be one of")
    check("--setting effort with a wrong level is refused by the profile's own check", ok, text)
    ok, text = refused(lambda: CT.apply_set(PROFILES.profile("check-b"), ["think_budget=256"]), "unknown setting")
    check("--setting think_budget on an Ollama profile is refused (Ollama has no thinking cap)", ok, text)
    prof, _ = CT.apply_set(PROFILES.profile("lc-check"), ["presence_penalty=1.0"])
    check("presence_penalty is allowed for a llama.cpp profile (trial only, sent with the requests)",
          getattr(prof, "extra_options", {}) == {"presence_penalty": 1.0})
    saved_practice = cfg.PRACTICE_SCRIPT
    cfg.PRACTICE_SCRIPT = "some_script"
    ok, text = refused(lambda: CT.make_client(PROFILES.profile("lc-check"), TMP / "p.jsonl"), "no llama.cpp stand-in")
    check("practice mode has no llama.cpp stand-in: refused before anything is sent", ok, text)
    cfg.PRACTICE_SCRIPT = saved_practice
    fake = FakePinky(replies=micro_replies("lc-think"))
    LC.TRANSPORT = fake
    rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--checker", "lc-think", "--micro", "--repeats", "1",
                              "--setting", "think_budget=256"])
    saved = sorted((TMP / "checker_tests" / "results").glob("tiny_lc-think*_micro_*.json"))
    rec = json.loads(saved[-1].read_text(encoding="utf-8")) if saved else {}
    outcomes = {a["piece"]: a["outcome"] for a in rec.get("answers", [])}
    check("a whole --micro trial on the llama.cpp stand-in: ends normally, says so, the outcomes as planned",
          rc == 0 and "LLAMA.CPP CHECKER (trial only)" in out and outcomes == {"G1": "correct", "G2": "correct",
                                                                              "F1": "caught", "F2": "caught"},
          (rc, outcomes, out[-700:]))
    first_chat = next(i for i, c_ in enumerate(fake.calls) if c_[2] == "/v1/chat/completions")
    check("the switch ran before the first call (Ollama asked, the preset loaded); 9 calls, each with seed 1 and "
          "the trial's cap of 256",
          [c_[2] for c_ in fake.calls[:first_chat]].count("/models/load") == 1
          and ("GET", 11434, "/api/ps") in [(c_[0], c_[1], c_[2]) for c_ in fake.calls[:first_chat]]
          and len(fake.chats) == 9 and all(b["seed"] == 1 and b["reasoning_budget_tokens"] == 256
                                           and b["max_tokens"] == 2048 + 256 for b in fake.chats), len(fake.chats))
    check("the result records the preset and its model file, the trial's setting and the profile's settings",
          rec.get("model_digest") == f"llama.cpp preset lc-think: {GG}" and rec.get("settings_set") == {"think_budget": 256}
          and rec.get("profile_settings", {}).get("provider") == "llamacpp"
          and rec.get("profile_settings", {}).get("think_budget") == 256, (rec.get("model_digest"), rec.get("settings_set")))
    card = []
    CT.print_scorecard(rec, say=card.append)
    check("the scorecard counts the cap as the answer cap + the thinking cap (llama.cpp counts the thinking)",
          "of a 2304-token cap" in "\n".join(card), "\n".join(card)[-400:])
    for args, word in ((["--dispute", "--checker", "lc-check"], "--maker must name a llama.cpp profile"),
                       (["--dispute", "--checker", "lc-check", "--maker", "make-a"], "--maker must name a llama.cpp"),
                       (["--dispute", "--maker", "lc-make"], "must be on the same engine"),
                       (["--dispute", "--checker", "lc-check", "--maker", "lc-check"], "same model")):
        fake = FakePinky()
        LC.TRANSPORT = fake
        rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny"] + args)
        check(f"--dispute refused before anything is sent: {' '.join(args)}",
              rc == 1 and "[STOP]" in out and word in out and not fake.calls, out[-300:])
    replies = micro_replies("lc-check")[:9]
    # the dispute script of check_checker_trial section 11, on llama.cpp: G2 cleared, F1 talked away, F2 fixed
    replies = [
        {"preset": "lc-check", "match": "EVERY RULE", "reply": mv("no")},
        {"preset": "lc-check", "match": "rule R0.1", "reply": mv("break", "A1", "no 3 s")},
        {"preset": "lc-check", "match": "THE PARTS OF THE PROGRAM", "reply": mv("N1.2", "", "this part does it")},
        {"preset": "lc-check", "match": "EVERY RULE", "reply": mv("no")},
        {"preset": "lc-check", "match": "line A1", "reply": mv("no", "R0.1", "3 lines are wanted")},
        {"preset": "lc-check", "match": "EVERY RULE", "reply": mv("no")},
        {"preset": "lc-check", "match": "value 2 s", "reply": mv("no", "", "3 s is wanted")},
        {"preset": "lc-check", "match": "rule R0.1", "reply": mv("break", "A1", "closes at 2 s")},
        {"preset": "lc-check", "match": "THE PARTS OF THE PROGRAM", "reply": mv("N1.2", "", "this part does it")},
        {"preset": "lc-check", "match": "EVERY RULE", "reply": mv("no")},
        {"preset": "lc-make", "match": "THE CHECKER ANSWERED", "reply": mk("dispute", "A1", "A1 says 3 s")},
        {"preset": "lc-make", "match": "THE CHECKER ANSWERED", "reply": mk("dispute", "A1", "2 lines is fine")},
        {"preset": "lc-make", "match": "THE CHECKER ANSWERED", "reply": mk("fix", "A1", "3 s", "closes after 3 s",
                                                                          "closes after 3 s")},
        {"preset": "lc-make", "match": "THE CHECKER ANSWERED", "reply": mk("fix", "A1", "3 s", "closes after 3 s",
                                                                          "closes after 3 s")},
        {"preset": "lc-check", "match": "THE MAKER DISPUTES IT", "reply": mv("keep", "A1", "the maker is right")},
        {"preset": "lc-check", "match": "THE MAKER DISPUTES IT", "reply": mv("yes", "R0.1", "fine then")},
        {"preset": "lc-check", "match": "rule R0.1", "reply": mv("keep", "A1", "3 s")},
        {"preset": "lc-check", "match": "EVERY RULE", "reply": mv("no")}]
    fake = FakePinky(replies=replies)
    LC.TRANSPORT = fake
    rc, out = quiet(CT.main, ["checker_trial", "--set", "tiny", "--dispute", "--repeats", "1",
                              "--checker", "lc-check", "--maker", "lc-make"])
    saved = sorted((TMP / "checker_tests" / "results").glob("tiny_lc-check_dispute_*.json"))
    rec = json.loads(saved[-1].read_text(encoding="utf-8")) if saved else {}
    outcomes = {a["piece"]: a["outcome"] for a in rec.get("answers", [])}
    loads = [c_[3]["model"] for c_ in fake.calls if c_[2] == "/models/load"]
    unloads = [c_[3]["model"] for c_ in fake.calls if c_[2] == "/models/unload"]
    check("--dispute with both on llama.cpp: ends normally; G2 cleared, F1 talked away, F2 fixed (as with Ollama)",
          rc == 0 and outcomes == {"G1": "correct", "G2": "correct", "F1": "missed", "F2": "caught"}
          and len(fake.chats) == 18, (rc, outcomes, len(fake.chats), out[-600:]))
    check("the switches: the checker loaded first, then the maker (the checker unloaded), then the checker again "
          "(the maker unloaded) - one model at a time",
          loads == ["lc-check", "lc-make", "lc-check"] and unloads == ["lc-check", "lc-make"]
          and rec.get("dispute", {}).get("switches") == 2, (loads, unloads))
    check("the maker's requests went to the maker's preset with its own settings (thinking off, effort 'none')",
          all(b["reasoning_effort"] == "none" and b["max_tokens"] == 4096 for b in fake.chats if b["model"] == "lc-make")
          and [b["model"] for b in fake.chats].count("lc-make") == 4)
    LC.TRANSPORT = LC.http_transport


def main() -> int:
    print(f"check_llamacpp 1.1.0   llamacpp_client {LC.CLIENT_VERSION}   model_profiles {MP.PROFILES_VERSION}   "
          f"checker_trial {CT.TRIAL_VERSION}\nTemporary workspace: {TMP}\n")
    for section in (section_1, section_2, section_2b, section_3, section_4):
        try:
            section()
        except Exception as e:                       # a crash in a section is a failed check, not a lost run
            import traceback
            check(f"{section.__name__} ran to its end", False, f"{type(e).__name__}: {e}\n{traceback.format_exc()}")
    failed = [r for r in RESULTS if not r[1]]
    print()
    if failed:
        print(f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
        return 1
    print(f"ALL {len(RESULTS)} CHECKS PASSED")
    return 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_llamacpp", main))

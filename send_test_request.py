"""send_test_request.py - hand-made requests to Pinky (milestone 2). Runs on the ZenBook.

VERSION 1.3.3  (harness -> orchestrator, CR 48; 1.3.2 help text: no Pinky address, CR 38; 1.3.1 help text for the new folder layout, CR 22; milestone 9)

Uses only what Python already includes (nothing to install). Settings (Pinky addresses, port,
timeouts) come from conductor_config.py. Every run also saves the full answer as a JSON file in
the 'tools' folder of your workspace, so it can be read later without copying text around.

Usage (from C:\\AI\\Orchestrator\\code):
    python send_test_request.py health        is Pinky's worker up? (add  --deep  to also check Ollama + dotnet)
    python send_test_request.py greeter       asks Pinky to write a small class (Greeter) and build it
    python send_test_request.py entry         asks for the entry point: print "Hello world" 10 times, 1 s apart
    python send_test_request.py duplicate     deliberately conflicting request: the build SHOULD fail,
                                              proving that failures come back as FAILED

Milestone 3 modes (they send the Greeter test cases through test_generator.py and also run xUnit tests on Pinky):
    python send_test_request.py testgood      known-GOOD Greeter supplied by us (no AI): all 5 tests must pass
    python send_test_request.py testbad       known-BROKEN Greeter supplied by us: tests must FAIL (TESTS_FAILED)
    python send_test_request.py testcompile   Greeter missing the Greet method: the tests must FAIL to compile
    python send_test_request.py testllm       the real thing: Pinky's AI writes Greeter, then it is built and tested
Milestone 8 modes (window programs; need pinky_engine R1.2.0-m8 and, once, warm_window_pack.py on Pinky; no AI):
    python send_test_request.py window        a hand-written WINDOW class (the one from windows_verify.py
                                              preflight-window) sent with ui_framework "winforms": Pinky must build it
                                              as net8.0-windows (build only) and answer SUCCESS
    python send_test_request.py windowentry   the same program's entry point (WinExe, Application.Run): SUCCESS
Optional:  --host ADDRESS   use one address only (default: the addresses in data\\private_settings.json, LAN first,
                            then Tailscale)

CHANGELOG
---------
1.3.3  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\\AI\\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.3.2  2026-12-01  text only (CR 38): the --host help text example (a real Pinky address) is now "--host ADDRESS" - Pinky's
                   addresses are private data (data\\private_settings.json, conductor_config 2.9.0) and never appear
                   in the code. No change in what the program does.
1.3.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\\AI\\Harness\\code + C:\\AI\\Harness\\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.3.0  2026-11-28  milestone 9: every request carries the model's complete instructions ('system_text', 'user_text'),
                   written by the conductor's language pack (work_order.add_model_texts). Pinky R1.3.0-m9 has no
                   instructions of its own and refuses a request without them. The modes are unchanged.
1.2.0  2026-11-26  milestone 8: modes window and windowentry (code supplied by this script, ui_framework "winforms");
                   the answer also shows the target framework Pinky used. Result files are now named by milestone:
                   m2_ (health, greeter, entry, duplicate), m3_ (test modes; were wrongly m2_), m8_ (window modes).
                   Every run is also written to the logs folder (run_log.py).
1.1.0  2026-11-24  milestone 3: modes testgood, testbad, testcompile, testllm; shows test counts.
1.0.0  2026-11-24  new.
"""

import sys
import json
import time
import urllib.request
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import conductor_config as cfg
import test_generator as TG
import windows_verify as WV
import work_order as WO


def get_json(url: str, timeout: float):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def find_pinky(forced_host=None):
    hosts = [forced_host] if forced_host else list(cfg.PINKY_HOSTS)
    for host in hosts:
        url = f"http://{host}:{cfg.PINKY_PORT}/health"
        try:
            data = get_json(url, cfg.HEARTBEAT_PING_TIMEOUT)
            print(f"Pinky answered at {host}:{cfg.PINKY_PORT}")
            return host, data
        except Exception as e:
            print(f"  no answer from {host} ({type(e).__name__}: {e})")
    return None, None


def post_task(host: str, payload: dict) -> dict:
    req = urllib.request.Request(
        f"http://{host}:{cfg.PINKY_PORT}/run_task",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=cfg.LONG_READ_SOCKET_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


GREETER_PROMPT = """Write the class Greeter.

Public members (exactly these):
  public string Greet(string name)

Behaviour:
  - If name is null, empty or only spaces, return "Hello, stranger!"
  - Otherwise return "Hello, " + the name with leading and trailing spaces removed + "!"
Example: Greet("Ann") returns "Hello, Ann!"; Greet("  Bob ") returns "Hello, Bob!"; Greet(null) returns "Hello, stranger!"
Do not read from or write to the console."""

ENTRY_PROMPT = """Write the program's entry point class Program.

It must contain exactly one method: public static void Main(string[] args)

Behaviour:
  - Print the text Hello world on its own line, 10 times.
  - Wait 1 second (1000 milliseconds) after each line, using System.Threading.Thread.Sleep.
  - Then end normally. Do not wait for a key press."""

DUPLICATE_PROMPT = GREETER_PROMPT

GOOD_GREETER = """namespace Demo;

public class Greeter
{
    public string Greet(string name)
    {
        if (string.IsNullOrWhiteSpace(name)) return "Hello, stranger!";
        return "Hello, " + name.Trim() + "!";
    }
}
"""

# Deliberately broken: does not trim, and treats null/empty/spaces wrongly.
BAD_GREETER = """namespace Demo;

public class Greeter
{
    public string Greet(string name)
    {
        return "Hello, " + name + "!";
    }
}
"""

# Deliberately wrong shape: the method is called Welcome, so the tests cannot compile against it.
WRONG_SHAPE_GREETER = """namespace Demo;

public class Greeter
{
    public string Welcome(string name) => "Hello, " + name + "!";
}
"""


def build_payload(mode: str) -> dict:
    stamp = time.strftime("%H%M%S")
    if mode == "greeter":
        return {"attempt_id": f"m2-greeter-{stamp}", "language": "csharp", "unit_type": "CLASS",
                "class_name": "Greeter", "namespace": "Demo", "filename": "Greeter.cs",
                "prompt": GREETER_PROMPT, "round_no": 1, "try_no": 1}
    if mode == "entry":
        return {"attempt_id": f"m2-entry-{stamp}", "language": "csharp", "unit_type": "ENTRY_POINT",
                "class_name": "Program", "namespace": "HelloWorld", "filename": "Program.cs",
                "prompt": ENTRY_PROMPT, "round_no": 1, "try_no": 1}
    if mode == "duplicate":
        existing = "namespace Demo;\npublic class Greeter\n{\n    public string Greet(string name) => \"already here\";\n}\n"
        return {"attempt_id": f"m2-duplicate-{stamp}", "language": "csharp", "unit_type": "CLASS",
                "class_name": "Greeter", "namespace": "Demo", "filename": "Greeter.cs",
                "prompt": DUPLICATE_PROMPT,
                "context_files": [{"filename": "Existing/GreeterOld.cs", "code": existing}],
                "dependency_signatures": "(none)", "round_no": 1, "try_no": 1}
    if mode in ("testgood", "testbad", "testcompile", "testllm"):
        test_code = TG.generate_test_file("Greeter", "Demo", TG.GREETER_TEST_CASES)
        payload = {"attempt_id": f"m3-{mode}-{stamp}", "language": "csharp", "unit_type": "CLASS",
                   "class_name": "Greeter", "namespace": "Demo", "filename": "Greeter.cs",
                   "prompt": GREETER_PROMPT, "test_code": test_code, "test_filename": "GreeterTests.cs",
                   "round_no": 1, "try_no": 1}
        override = {"testgood": GOOD_GREETER, "testbad": BAD_GREETER, "testcompile": WRONG_SHAPE_GREETER}.get(mode)
        if override:
            payload["code_override"] = override
        return payload
    if mode in ("window", "windowentry"):
        window = WV.WIN_WINDOW.replace("INTERVAL_MS", "1000")
        logic = {"filename": "LineLogic.cs", "code": WV.WIN_LOGIC}
        if mode == "window":
            return {"attempt_id": f"m8-window-{stamp}", "language": "csharp", "unit_type": "CLASS",
                    "class_name": "LineWindow", "namespace": "PreflightWin", "filename": "LineWindow.cs",
                    "prompt": "(code supplied by send_test_request.py)", "code_override": window,
                    "context_files": [logic], "ui_framework": "winforms", "round_no": 1, "try_no": 1}
        return {"attempt_id": f"m8-windowentry-{stamp}", "language": "csharp", "unit_type": "ENTRY_POINT",
                "class_name": "Program", "namespace": "PreflightWin", "filename": "Program.cs",
                "prompt": "(code supplied by send_test_request.py)", "code_override": WV.WIN_PROGRAM,
                "context_files": [logic, {"filename": "LineWindow.cs", "code": window}],
                "ui_framework": "winforms", "round_no": 1, "try_no": 1}
    raise SystemExit(f"Unknown mode '{mode}'.")


MODES = ("health", "greeter", "entry", "duplicate", "testgood", "testbad", "testcompile", "testllm",
         "window", "windowentry")


def result_prefix(mode: str) -> str:
    return "m8" if mode.startswith("window") else ("m3" if mode.startswith("test") else "m2")


def show(result: dict) -> None:
    t = result.get("timings_ms", {})
    print("\n" + "=" * 64)
    print(f" status        : {result.get('status')}")
    print(f" stage reached : {result.get('stage_reached') or '-'}")
    if result.get("error_kind"):
        print(f" kind          : {result['error_kind']}")
    print(f" message       : {result.get('message')}")
    print(f" worker        : {result.get('worker_version')}   model: {result.get('model_name')}")
    if result.get("ui_framework") or result.get("target_framework_used"):
        print(f" built as      : {result.get('target_framework_used') or '-'}   window kind: {result.get('ui_framework') or '-'}")
    print(f" times (ms)    : generation {t.get('generation')}, build {t.get('build')}")
    if result.get("tests_run"):
        print(f" tests         : passed {result.get('tests_passed')}, failed {result.get('tests_failed')}  "
              f"(test time {t.get('test')} ms)")
    if result.get("generation_skipped"):
        print(" note          : no AI was used; the code was supplied by this script")
    print(f" tokens        : prompt {result.get('prompt_tokens')}, reply {result.get('output_tokens')} "
          f"(window {result.get('num_ctx')}, temperature {result.get('temperature')})")
    if result.get("context_warning"):
        print(f" WARNING       : {result['context_warning']}")
    if result.get("feedback_text"):
        print("\n--- what would be fed back to the next attempt ---")
        print(result["feedback_text"])
    code = result.get("code") or ""
    if code:
        lines = code.splitlines()
        print(f"\n--- code written by Pinky ({len(lines)} lines; first 40 shown) ---")
        print("\n".join(lines[:40]))
    print("=" * 64)


def main(argv) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    forced = None
    if "--host" in argv:
        i = argv.index("--host")
        forced = argv[i + 1] if i + 1 < len(argv) else None
        args = [a for a in args if a != forced]
    mode = args[0] if args else "health"
    if mode not in MODES:
        print(__doc__)
        return 2

    host, health = find_pinky(forced)
    if host is None:
        print("\nPinky's worker did not answer on any address. Is the pinky-worker service running?")
        return 1

    cfg.TOOLS_DIR.mkdir(parents=True, exist_ok=True)

    if mode == "health":
        if "--deep" in argv:
            health = get_json(f"http://{host}:{cfg.PINKY_PORT}/health?deep=1", 60)
        print(json.dumps(health, indent=2))
        (cfg.TOOLS_DIR / "m2_health_result.json").write_text(json.dumps(health, indent=2), encoding="utf-8")
        return 0

    payload = WO.add_model_texts(build_payload(mode))   # the complete model texts (Pinky R1.3.0-m9 needs them)
    print(f"\nSending '{mode}' request (attempt id {payload['attempt_id']}). "
          f"Pinky may take up to {int(cfg.LONG_READ_SOCKET_TIMEOUT)} s...")
    if mode.startswith("test"):
        print("(The very first test run downloads the xUnit packages on Pinky unless warm_test_packages.py was run.)")
    started = time.time()
    try:
        result = post_task(host, payload)
    except Exception as e:
        print(f"\nThe request failed before Pinky could answer: {type(e).__name__}: {e}")
        return 1
    print(f"Answer received after {time.time() - started:.1f} s.")
    show(result)

    out = cfg.TOOLS_DIR / f"{result_prefix(mode)}_{mode}_result.json"
    out.write_text(json.dumps({"request": payload, "response": result}, indent=2), encoding="utf-8")
    print(f"Full answer saved to: {out}")
    return 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("send_test_request", lambda: main(sys.argv)))

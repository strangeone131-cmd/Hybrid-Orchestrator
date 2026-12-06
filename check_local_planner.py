r"""check_local_planner.py - self-check of local_planner_client.py and the two doors of ingest.py (CR 17).

VERSION 1.0.11  (CR 92: expects thinking OFF for qwen36-plan-64k; 1.0.10 CR 63: expects local_planner_client 1.2.1; 1.0.9 CR 55: expects conductor_config 2.12.0, local_planner_client 1.2.0; 1.0.8 model profiles, CR 53; 1.0.7 model texts harness -> orchestrator, CR 50; 1.0.6 internal names harness -> orchestrator, CR 49; 1.0.5 harness -> orchestrator, CR 48; 1.0.4 CR 45: expects conductor_config 2.10.0; 1.0.3 CR 38: expects conductor_config 2.9.0; 1.0.2 CR 22: expects local_planner_client 1.0.1; 1.0.1 new folder layout, CR 21)

Runs on any computer in a temporary workspace. No Pinky, no Gemini, no API key: the local planner gets a scripted
stand-in Ollama (and, for the network part, a tiny web server on this computer at 127.0.0.1 only), Gemini gets the
stand-in of check_milestone6.py (its sample outline, forms and reviews are re-used, so both checks test the same
plan). Your real database and projects are NOT touched.

The real proof on the ZenBook, after this check:
    python local_planner_client.py ping                                  (needs Pinky's Ollama with the model)
    python ingest.py DD\hello_window.md --project hw_local --planner local  (needs Pinky and Gemini)

Usage (from C:\AI\Orchestrator\code):
    python check_local_planner.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.0.11 2026-12-06  CR 92 (backlog A25): the profile qwen36-plan-64k has thinking OFF since CR 84 (the user's rule:
                   Qwen 3.6 35B never thinks), so the request check now expects "think": false. Before this, that one
                   check failed (1 of 51) although nothing in the program was wrong. The name of the next check says
                   "planning settings" (it said "thinking settings"); what it checks is unchanged.
1.0.10 2026-12-04  CR 63: expects local_planner_client 1.2.1 (a text-only change). Nothing else changed.
1.0.9  2026-12-04  CR 55 (tree redesign groundwork, after CR 53): expects conductor_config 2.12.0 and
                   local_planner_client 1.2.0. Nothing else changed (the new parts have their own check,
                   check_tree_groundwork.py).
1.0.8  2026-12-04  CR 53 (model profiles): expects conductor_config 2.11.0, local_planner_client 1.1.0 and ingest 1.6.1 (1.6.1: review fix before CR 53 was applied).
                   The model settings it checks now come from data\model_profiles.json (same values as before).
1.0.7  2026-12-03  CR 50 (rename harness -> orchestrator, texts the models read):
                   expects ingest 1.5.3.
                   No change in what the program does; the models read one word differently.
1.0.6  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   expects conductor_config 2.10.2.
                   No change in what the program does.
1.0.5  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.4  2026-12-03  CR 45: the settings check expects conductor_config 2.10.0 (the model check before a run). Nothing
                   else changed.
1.0.3  2026-12-01  CR 38: the settings check expects conductor_config 2.9.0 (Pinky's addresses now come from
                   data\private_settings.json). The two addresses are still taken from the settings and used only as
                   names for the stand-in Pinky (nothing connects to them). Nothing else changed.
1.0.2  2026-11-29  CR 22: the version check expects local_planner_client 1.0.1 (its help text was updated to the new
                   folder layout). Nothing else changed.
1.0.1  2026-11-29  the NEW FOLDER LAYOUT (CR 21; roadmap.md section 34): C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. The real hello_window.md is read from the data
                   folder beside the code folder (data\DD); the version checks expect conductor_config 2.8.0 and
                   ingest 1.5.1. Nothing else changed.
1.0.0  2026-11-29  new (CR 17).
"""

import io
import sys
import copy
import json
import shutil
import sqlite3
import threading
import contextlib
import http.server
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_milestone6 as M6                      # noqa: E402  (sets the temporary workspace first)
import conductor_config as cfg                     # noqa: E402
from database_manager import DatabaseManager       # noqa: E402
import local_planner_client as LP                  # noqa: E402
import ingest as IN                                # noqa: E402

TMP = M6.TMP
RESULTS = []
LAN, TAIL = cfg.PINKY_HOSTS[0], cfg.PINKY_HOSTS[1]
MODEL = cfg.LOCAL_PLANNER_MODEL


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


# ------------------------------------------------------------------ a stand-in Ollama + worker
class FakePinky:
    """transport(method, url, body, timeout). replies: list of chat answers in order; each item is
    a dict/list (-> JSON reply text), a str (raw reply text), a dict with key 'RAW' (the whole Ollama answer),
    or an LP.PlannerError (raised)."""

    def __init__(self, replies=(), down=(), models=(MODEL,), busy=False, worker_down=False):
        self.replies = list(replies)
        self.down = set(down)
        self.models = list(models)
        self.busy = busy
        self.worker_down = worker_down
        self.calls = []                                   # (method, url, body, timeout)

    def __call__(self, method, url, body, timeout):
        self.calls.append((method, url, copy.deepcopy(body), timeout))
        host = url.split("//")[1].split(":")[0]
        if host in self.down:
            raise LP.PlannerError("NETWORK", f"No answer from {url}: refused")
        if url.endswith("/api/tags"):
            return {"models": [{"name": m, "model": m} for m in self.models]}
        if url.endswith("/health"):
            if self.worker_down:
                raise LP.PlannerError("NETWORK", "worker down")
            return {"status": "HEALTHY", "busy": self.busy}
        if url.endswith("/api/chat"):
            item = self.replies.pop(0) if self.replies else LP.PlannerError("EMPTY", "script ran out")
            if isinstance(item, LP.PlannerError):
                raise item
            if isinstance(item, dict) and "RAW" in item:
                return item["RAW"]
            text = item if isinstance(item, str) else json.dumps(item)
            return {"message": {"role": "assistant", "content": text, "thinking": "I think about the plan."},
                    "done": True, "done_reason": "stop", "prompt_eval_count": 900, "eval_count": 300}
        raise LP.PlannerError("BAD_REQUEST", f"unknown url {url}")

    def chats(self):
        return [c for c in self.calls if c[1].endswith("/api/chat")]


def local(replies=(), log_path=None, **kw):
    fake = FakePinky(replies, **kw)
    return LP.LocalPlannerClient(transport=fake, log_path=log_path, say=lambda s: None), fake


def raises(fn, kind):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            fn()
    except LP.PlannerError as e:
        return e.kind == kind, f"{e.kind}: {e.message}"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
    return False, "no error"


# ------------------------------------------------------------------ a tiny real web server (127.0.0.1 only)
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, text):
        data = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/tags":
            self._send(200, json.dumps({"models": [{"name": MODEL}]}))
        elif self.path == "/notjson":
            self._send(200, "hello")
        else:
            self._send(404, "{}")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/chat":
            self._send(200, json.dumps({"message": {"content": json.dumps({"echo": body["model"]})},
                                        "done_reason": "stop", "prompt_eval_count": 5, "eval_count": 3}))
        elif self.path == "/boom":
            self._send(500, '{"error": "out of memory"}')
        elif self.path == "/slow":
            import time
            time.sleep(1.5)
            self._send(200, "{}")
        else:
            self._send(400, '{"error": "bad"}')


def main() -> int:
    print(f"Temporary workspace: {TMP}\n")

    # =============================================================== 1. finding Pinky
    print("1. finding Ollama on Pinky (LAN first, then Tailscale) and the serial rule")
    c, f = local([{"a": 1}])
    check("LAN answers: LAN is used", c.find() == LAN and f.calls[0][1] == f"http://{LAN}:{cfg.OLLAMA_PORT}/api/tags")
    c, f = local([{"a": 1}], down={LAN})
    check("LAN down, Tailscale answers: Tailscale is used", c.find() == TAIL)
    c, f = local([{"a": 1}], down={LAN, TAIL})
    ok, d = raises(lambda: c.generate_json("s", "p"), "NO_PINKY")
    check("no address answers: NO_PINKY, nothing sent to the model", ok and not f.chats(), d)
    c, f = local([{"a": 1}], models=("gemma:12b",))
    ok, d = raises(lambda: c.generate_json("s", "p"), "MODEL_MISSING")
    check("Ollama answers without the model: MODEL_MISSING, names what it has", ok and "gemma:12b" in d and
          not f.chats(), d)
    c, f = local([{"a": 1}], busy=True)
    ok, d = raises(lambda: c.generate_json("s", "p"), "WORKER_BUSY")
    check("worker busy with a coding attempt: WORKER_BUSY, nothing sent (serial rule)", ok and not f.chats(), d)
    said = []
    fake = FakePinky([{"a": 1}], worker_down=True)
    c = LP.LocalPlannerClient(transport=fake, say=said.append)
    check("worker does not answer: planning goes on, and the screen says why",
          c.generate_json("s", "p") == {"a": 1} and any("did not answer" in s for s in said), said)
    c, f = local([{"a": 1}, {"b": 2}])
    c.generate_json("s", "p")
    c.generate_json("s", "p")
    check("the address is found once; the worker is asked before EVERY call",
          sum(1 for x in f.calls if x[1].endswith("/api/tags")) == 1
          and sum(1 for x in f.calls if x[1].endswith("/health")) == 2
          and f.calls[1][1] == f"http://{LAN}:{cfg.PINKY_PORT}/health")

    # =============================================================== 2. the request
    print("2. what is sent (complete text, planner settings)")
    log = TMP / "lp_log.jsonl"
    c, f = local([{"reply": "pong"}], log_path=log)
    data = c.generate_json("SYSTEM TEXT", "USER TEXT", purpose="outline", temperature=0.0, max_tokens=999)
    method, url, body, timeout = f.chats()[0]
    check("POST to Ollama's /api/chat on port 11434", method == "POST" and url == f"http://{LAN}:11434/api/chat")
    check("the complete system and user text, nothing added",
          body["messages"] == [{"role": "system", "content": "SYSTEM TEXT"}, {"role": "user", "content": "USER TEXT"}])
    check("model qwen3.6:35b, no streaming, JSON reply", body["model"] == "qwen3.6:35b" and body["stream"] is False
          and body["format"] == "json")
    check("thinking OFF (CR 84: Qwen 3.6 never thinks), context 65536, reply up to 16384 tokens",
          body["think"] is False and body["options"]["num_ctx"] == 65536 and body["options"]["num_predict"] == 16384,
          body)
    check("Qwen's planning settings: temperature 0.6, top_p 0.95, top_k 20 (not the 0 ingest asks for)",
          body["options"]["temperature"] == 0.6 and body["options"]["top_p"] == 0.95 and body["options"]["top_k"] == 20)
    check("time limit 900 s per call", timeout == 900.0)
    check("no keep_alive sent (Pinky's own setting keeps the model loaded)", "keep_alive" not in body)
    check("reply read as JSON", data == {"reply": "pong"})
    rec = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    check("log: door, model, host, thinking text, reply, tokens", rec["door"] == "local" and rec["model"] == MODEL
          and rec["host"] == LAN and rec["thinking"] == "I think about the plan." and json.loads(rec["reply"]) ==
          {"reply": "pong"} and rec["prompt_tokens"] == 900 and rec["output_tokens"] == 300 and rec["error"] == "")
    check("log: the temperature asked for (0.0) and the one used (0.6) are both written",
          rec["asked_temperature"] == 0.0 and rec["options_used"]["temperature"] == 0.6 and rec["asked_max_tokens"] == 999)
    check("same calls as GeminiClient: model, models, fallbacks (always empty), calls_sent, door",
          c.model == MODEL and c.models == [MODEL] and c.fallbacks == [] and c.calls_sent == 1 and c.door == "local")
    c, f = local([{"a": 1}])
    c2 = LP.LocalPlannerClient(model="other:7b", transport=FakePinky([{"a": 1}], models=("other:7b",)),
                               say=lambda s: None)
    check("--model names another Ollama model", c2.model == "other:7b" and c2.generate_json("s", "p") == {"a": 1})
    c, f = local(["```json\n{\"a\": 1}\n```"])
    check("a reply wrapped in ``` fences is still read", c.generate_json("s", "p") == {"a": 1})

    # =============================================================== 3. failures
    print("3. failures stop with a plain reason (no retry, no switch to Gemini)")
    c, f = local(["not json at all"])
    ok, d = raises(lambda: c.generate_json("s", "p"), "BAD_JSON")
    check("reply not JSON: BAD_JSON", ok, d)
    c, f = local([{"RAW": {"message": {"content": "{\"a\":", "thinking": "x" * 50}, "done_reason": "length",
                           "prompt_eval_count": 100, "eval_count": 16384}}])
    ok, d = raises(lambda: c.generate_json("s", "p"), "TRUNCATED")
    check("reply hit the reply limit: TRUNCATED", ok, d)
    c, f = local([{"RAW": {"message": {"content": "", "thinking": "long thoughts"}, "done_reason": "stop",
                           "prompt_eval_count": 100, "eval_count": 50}}])
    ok, d = raises(lambda: c.generate_json("s", "p"), "EMPTY")
    check("only thinking, no reply: EMPTY (says how much it thought)", ok and "thinking 13 characters" in d, d)
    c, f = local([{"RAW": {"message": {"content": "{}"}, "done_reason": "stop",
                           "prompt_eval_count": 60000, "eval_count": 5536}}])
    ok, d = raises(lambda: c.generate_json("s", "p"), "CONTEXT_FULL")
    check("prompt + reply filled the 65536 window: CONTEXT_FULL", ok, d)
    c, f = local([{"RAW": {"done": True}}])
    ok, d = raises(lambda: c.generate_json("s", "p"), "BAD_ANSWER")
    check("answer without a message part: BAD_ANSWER", ok, d)
    c, f = local([{"a": 1}])
    ok, d = raises(lambda: c.generate_json("s", "x" * 160000), "PROMPT_TOO_LARGE")
    check("prompt too large for the window: PROMPT_TOO_LARGE, nothing sent, Pinky not even asked",
          ok and not f.calls, d)
    log2 = TMP / "lp_log2.jsonl"
    c, f = local([LP.PlannerError("NETWORK", "No answer within 900 s")], log_path=log2)
    ok, d = raises(lambda: c.generate_json("s", "p"), "NETWORK")
    rec = json.loads(log2.read_text(encoding="utf-8").splitlines()[0])
    check("no answer in time: NETWORK, sent ONCE (no retry), the failure is logged",
          ok and len(f.chats()) == 1 and rec["error"].startswith("NETWORK"), d)

    # =============================================================== 4. the real web part (127.0.0.1 only)
    print("4. the real web connection (a tiny server on this computer, 127.0.0.1 only)")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    try:
        check("GET reads a JSON answer", LP.http_transport("GET", base + "/api/tags", None, 5)["models"][0]["name"] == MODEL)
        check("POST sends JSON and reads the answer",
              LP.http_transport("POST", base + "/api/chat", {"model": "m1"}, 5)["message"]["content"] == '{"echo": "m1"}')
        ok, d = raises(lambda: LP.http_transport("POST", base + "/boom", {}, 5), "SERVER")
        check("HTTP 500 from Ollama: SERVER (with Ollama's own text)", ok and "out of memory" in d, d)
        ok, d = raises(lambda: LP.http_transport("POST", base + "/nothing", {}, 5), "BAD_REQUEST")
        check("HTTP 400: BAD_REQUEST", ok, d)
        ok, d = raises(lambda: LP.http_transport("GET", base + "/notjson", None, 5), "BAD_ANSWER")
        check("answer that is not JSON: BAD_ANSWER", ok, d)
        ok, d = raises(lambda: LP.http_transport("POST", base + "/slow", {}, 0.5), "NETWORK")
        check("no answer within the time limit: NETWORK 'No answer within'", ok and "within" in d, d)
        c = LP.LocalPlannerClient(hosts=("127.0.0.1",), ollama_port=port, worker_port=port, say=lambda s: None)
        check("the whole door over the real connection (worker /health not there = goes on)",
              c.generate_json("s", "p") == {"echo": MODEL})
    finally:
        srv.shutdown()
        srv.server_close()

    # =============================================================== 5. ingest with two doors
    try:
        print("5. ingest.py with TWO doors: the local planner plans, Gemini reviews")
        doc = TMP / "DD" / "hello_window.md"
        src = HERE.parent / "data" / "DD" / "hello_window.md"        # the real design document (CR 21)
        doc.write_text(src.read_text(encoding="utf-8") if src.exists() else "# Hello Window\nTechnology: winforms\n",
                       encoding="utf-8")
        db = DatabaseManager()
        plan = [M6.OUTLINE, M6.form_for("LineFeed", M6.LINEFEED_TESTS), M6.form_for("HelloForm"), M6.form_for("Program")]
        planner, fake = local(plan)
        grec = []
        reviewer, _ = M6.client_with([M6.OK_REVIEW] * 3, record=grec)
        pid, out = M6.run_quiet(IN.Ingestion(db, planner, ask=M6.answers("A"), reviewer=reviewer).run, doc, "hw_local")
        steps = db.get_project_steps(pid) if pid else []
        check("project created with 3 steps in order", [s["class_name"] for s in steps] == ["LineFeed", "HelloForm", "Program"])
        sys_texts = [x[2]["messages"][0]["content"] for x in fake.chats()]
        check("the local planner got the outline + 3 work orders (4 calls) with the SAME instruction texts as Gemini",
              planner.calls_sent == 4 and sys_texts[0] == IN.OUTLINE_SYSTEM
              and all(s.startswith(IN.WORK_ORDER_SYSTEM.split("<<TEST_FORMAT>>")[0]) for s in sys_texts[1:]))
        check("Gemini got ONLY the 3 reviews; the planner never got a review",
              reviewer.calls_sent == 3 and all(r["system"].startswith(IN.REVIEW_SYSTEM) for r in grec)
              and not any(s.startswith(IN.REVIEW_SYSTEM) for s in sys_texts))
        check("the design document reaches the planner (planner seat), the review gets the approved outline",
              "DESIGN DOCUMENT" in fake.chats()[0][2]["messages"][1]["content"] and "BEHAVIOUR TIMELINE" in grec[0]["prompt"])
        wos = [s["work_order"] for s in steps]
        check("work orders record the planner model and the review model",
              all(w.get("_model") == MODEL and w.get("_review_model") == reviewer.model for w in wos), [w.get("_model") for w in wos])
        lines = (cfg.PROJECTS_DIR / "hw_local" / "prompts" / "gemini_log.jsonl").read_text(encoding="utf-8").splitlines()
        doors = [json.loads(x).get("door", "gemini") for x in lines]
        check("one log for both doors: 4 local calls (with thinking) + 3 Gemini calls",
              doors.count("local") == 4 and doors.count("gemini") == 3
              and all(json.loads(x).get("thinking") for x in lines if json.loads(x).get("door") == "local"), doors)
        check("screen names the doors", "asking the local planner for the outline" in out and "planner door: local" in out
              and "Local planner calls: 4" in out and "Gemini review calls: 3" in out, out[-400:])
        with sqlite3.connect(str(cfg.DATABASE_PATH)) as conn:
            row = conn.execute("SELECT payload_json FROM execution_audit_log WHERE action_type = 'INGESTED' AND "
                               "project_id = ? ORDER BY log_id DESC LIMIT 1;", (pid,)).fetchone()
        ev = json.loads(row[0]) if row else {}
        check("database event records the door, both call counts and the review model",
              ev.get("planner_door") == "local" and ev.get("planner_calls") == 4 and ev.get("gemini_calls") == 3
              and ev.get("model") == MODEL and ev.get("review_model") == reviewer.model, ev)

        # review mismatch -> the PLANNER rewrites, Gemini reviews again
        plan = [M6.OUTLINE, M6.form_for("LineFeed", M6.LINEFEED_TESTS), M6.form_for("LineFeed", M6.LINEFEED_TESTS),
                M6.form_for("HelloForm"), M6.form_for("Program")]
        planner, fake = local(plan)
        reviewer, _ = M6.client_with([{"matches": False, "mismatches": ["LineFeed: line 10 is missing"]}] +
                                     [M6.OK_REVIEW] * 3)
        pid, out = M6.run_quiet(IN.Ingestion(db, planner, ask=M6.answers("A"), reviewer=reviewer).run, doc, "hw_local2")
        rewrite = fake.chats()[2][2]["messages"][1]["content"]
        check("Gemini's mismatch goes back to the LOCAL planner for one rewrite; Gemini reviews again",
              pid and planner.calls_sent == 5 and reviewer.calls_sent == 4 and "line 10 is missing" in rewrite
              and "The local planner gets one chance to correct the form." in out, out[-300:])

        # outline rejected with a note -> the note goes to the local planner
        planner, fake = local([M6.OUTLINE, M6.OUTLINE] + plan[1:2] + plan[3:])
        reviewer, _ = M6.client_with([M6.OK_REVIEW] * 3)
        pid, out = M6.run_quiet(IN.Ingestion(db, planner, ask=M6.answers("R", "Close at 10 s", "A"),
                                             reviewer=reviewer).run, doc, "hw_local3")
        check("a rejected outline: your note goes to the local planner",
              pid and "Close at 10 s" in fake.chats()[1][2]["messages"][1]["content"]
              and "Asking the local planner to correct the outline" in out)

        # the planner fails half way -> stop, nothing in the database
        before = len(db.list_projects()) if hasattr(db, "list_projects") else None
        planner, fake = local([M6.OUTLINE, M6.form_for("LineFeed", M6.LINEFEED_TESTS),
                               LP.PlannerError("NETWORK", "No answer within 900 s")])
        reviewer, _ = M6.client_with([M6.OK_REVIEW] * 3)
        err = M6.expect_error(lambda: IN.Ingestion(db, planner, ask=M6.answers("A"), reviewer=reviewer).run(doc, "hw_fail"))
        check("planner fails at the 2nd work order: PlannerError, project NOT in the database, no switch to Gemini",
              isinstance(err, LP.PlannerError) and db.get_project(project_name="hw_fail") is None
              and reviewer.calls_sent == 1, repr(err))
    except Exception as e:                       # a crash is a FAIL, not a traceback
        check("section 5 ran to the end", False, f"{type(e).__name__}: {e}")

    # =============================================================== 6. the command line
    try:
        print("6. the command line (ingest.main) builds the right doors")
        seen = {}

        class FakeIngestion:
            def __init__(self, db, client, ask=input, reviewer=None):
                seen["client"], seen["reviewer"] = client, reviewer

            def run(self, *a, **k):
                if seen.get("fail"):
                    raise LP.PlannerError("NO_PINKY", "Ollama did not answer on any address")
                return 1

        class FakeGemini:
            def __init__(self, model=None, **k):
                self.models = list(model) if not isinstance(model, str) else [model]
                self.model = self.models[0]

        saved = (IN.Ingestion, IN.GeminiClient, IN.DatabaseManager)
        IN.Ingestion, IN.GeminiClient, IN.DatabaseManager = FakeIngestion, FakeGemini, lambda: None
        try:
            rc = IN.main(["ingest.py", str(doc), "--planner", "local"])
            check("--planner local: plans with LocalPlannerClient (qwen3.6:35b), reviews with Gemini's review chain",
                  rc == 0 and isinstance(seen["client"], LP.LocalPlannerClient) and seen["client"].model == MODEL
                  and seen["reviewer"].models == list(cfg.GEMINI_REVIEW_MODELS))
            rc = IN.main(["ingest.py", str(doc), "--planner", "local", "--model", "other:7b"])
            check("--planner local --model other:7b: that Ollama model", seen["client"].model == "other:7b")
            rc = IN.main(["ingest.py", str(doc)])
            check("no --planner: the default door from the settings (gemini), no separate reviewer (as before)",
                  cfg.PLANNER_DOOR == "gemini" and isinstance(seen["client"], FakeGemini) and seen["reviewer"] is None
                  and seen["client"].models == list(cfg.GEMINI_PLANNER_MODELS))
            seen["fail"] = True
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = IN.main(["ingest.py", str(doc), "--planner", "local"])
            check("local planner unusable: exit 1, '[STOP] The local planner could not be used', nothing written",
                  rc == 1 and "[STOP] The local planner could not be used: [NO_PINKY]" in buf.getvalue()
                  and "Nothing was written to the database" in buf.getvalue(), buf.getvalue())
        finally:
            IN.Ingestion, IN.GeminiClient, IN.DatabaseManager = saved
    except Exception as e:                       # a crash is a FAIL, not a traceback
        check("section 6 ran to the end", False, f"{type(e).__name__}: {e}")

    # =============================================================== 7. settings
    print("7. settings (conductor_config 2.12.0)")
    check("settings: door gemini, Ollama port 11434, Gemini review chain = planning chain",
          cfg.CONFIG_VERSION == "2.12.0" and cfg.PLANNER_DOOR == "gemini" and cfg.OLLAMA_PORT == 11434
          and tuple(cfg.GEMINI_REVIEW_MODELS) == tuple(cfg.GEMINI_PLANNER_MODELS))
    check("versions: local_planner_client 1.2.1, ingest 1.6.1", LP.CLIENT_VERSION == "1.2.1" and IN.INGEST_VERSION == "1.6.1")

    failed = [r for r in RESULTS if not r[1]]
    print()
    if failed:
        print(f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
    else:
        print(f"ALL {len(RESULTS)} CHECKS PASSED")
    try:
        shutil.rmtree(TMP)
    except Exception:
        print(f"(could not remove the temporary folder {TMP}; it is safe to delete)")
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_local_planner", main))

r"""check_milestone6.py - self-check of gemini_client.py and ingest.py with a STAND-IN Gemini (milestone 6).

VERSION 1.2.7  (model texts harness -> orchestrator, CR 50; 1.2.6 harness -> orchestrator, CR 48; 1.2.5 new folder layout, CR 21; work orders; milestone 6 delivered 1.1.1)

Runs on any computer in a temporary workspace with a scripted stand-in for Gemini: no API key is used, no Gemini
request is sent, and your real database and projects are NOT touched. The real proof on the ZenBook is:
    python gemini_client.py ping      and then      python ingest.py DD\hello_window.md

Usage (from C:\AI\Orchestrator\code):
    python check_milestone6.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.2.7  2026-12-03  CR 50 (rename harness -> orchestrator, texts the models read):
                   checks ORCHESTRATOR_BRIEFING (ingest 1.5.3).
                   No change in what the program does; the models read one word differently.
1.2.6  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.2.5  2026-11-29  the NEW FOLDER LAYOUT (CR 21; roadmap.md section 34): C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. The real hello_window.md is read from the data
                   folder beside the code folder (data\DD). Nothing else changed.
1.2.4  2026-11-28  ingest 1.3.4: --reuse-work-orders (all kept = no Gemini call; a work order whose review did not
                   match is made again; needs --reuse-outline).
1.2.3  2026-11-28  work_order 1.4.0 (form version 3): the stand-in window form lists its controls (lineLabels[n]).
1.2.2  2026-11-26  ingest 1.2.4 (milestone 8): a winforms program is no longer told "do not run it before milestone 8";
                   the check now expects the normal "Next: python run_engine.py" line.
1.2.1  2026-11-26  conductor_config 2.3.0 / gemini_client 1.3.0: chain 3.6 Flash -> 3.5 Flash Lite; spacing per model
                   (Flash 12 s, Flash Lite 4.5 s) checked send-to-send; switch message without "for the rest of
                   this run"; the 3.6 cut-off moves to Flash Lite.
1.2.0  2026-11-26  work_order 1.1.0 / ingest 1.2.2: the stand-in HelloForm form uses HANDLERS (two: first shown =
                   steps 1-2, each timer tick = steps 3-12) instead of one event per timeline step.
                   gemini_client 1.2.0 / conductor_config 2.2.0 / ingest 1.2.1: chain 3.8 -> 3.6 -> 3.5 Flash with time
                   limits 30 / 120 / 120 s; each model's limit reaches the transport; a call cut off by its limit
                   moves the chain on; the screen line before and after every call; --model override.
                   ingest 1.2.0 (work orders): the stand-in Gemini now answers with filled-in FORMS instead of
                   free-text prompts; the old free-text prompt checks are replaced by the form checks, which have
                   their own file check_work_order.py; the stand-in outline's entry point lists its Main (now
                   required); steps carry the work order; WORK_ORDER_INVALID replaces PROMPT_INVALID.
                   * Logging: every run is also written to logs\<script>_<date_time>.log and logs\run_history.log (run_log.py).
1.1.1  2026-11-24  checks for gemini_client 1.1.0 (model chain) and ingest 1.1.1: tests only call methods, winforms window class needs its constructor,
                   entry point must Application.Run(new <Window>()), testable class needs a value method, no
                   "do not rewrite <itself>", harness briefing sent, planner model and token limit used.
1.1.0  2026-11-24  checks for ingest 1.1.0: behaviour timeline, accumulated notes, approved outline +
                   --reuse-outline, temperatures, spec layout, property accessors, copied instruction text, test
                   coverage of every public method, expected lines = timeline, automatic review and rewrite.
1.0.0  2026-11-24  new.
"""

import os
import sys
import json
import copy
import shutil
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="m6check_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)
sys.path.insert(0, str(HERE))

import conductor_config as cfg                     # noqa: E402
from database_manager import DatabaseManager       # noqa: E402
import gemini_client as GC                         # noqa: E402
import ingest as IN                                # noqa: E402
import work_order as WO                            # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


# ------------------------------------------------------------------ a fake clock, so no real waiting happens
class Clock:
    def __init__(self):
        self.t = 0.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(round(s, 2))
        self.t += s


def scripted(replies, clock=None, reply_seconds=0.0, record=None):
    """A stand-in transport: gives the replies in order. dict/list -> JSON text; str -> raw text;
    GeminiError -> raised; ('RAW', {...}) -> the transport result as given."""
    queue = list(replies)

    def transport(model, system, prompt, temperature, max_tokens, json_mode):
        if record is not None:
            record.append({"system": system, "prompt": prompt, "sent_at": clock.t if clock else 0,
                           "temperature": temperature, "max_tokens": max_tokens})
        if clock:
            clock.t += reply_seconds
        item = queue.pop(0) if queue else GC.GeminiError("EMPTY", "script ran out")
        if isinstance(item, GC.GeminiError):
            raise item
        if isinstance(item, tuple) and item[0] == "RAW":
            return item[1]
        text = item if isinstance(item, str) else json.dumps(item)
        return {"text": text, "finish_reason": "STOP", "blocked_reason": "", "prompt_tokens": 10, "output_tokens": 5}
    return transport


def client_with(replies, reply_seconds=0.0, record=None, log_path=None):
    clock = Clock()
    c = GC.GeminiClient(transport=scripted(replies, clock, reply_seconds, record), sleep=clock.sleep,
                        clock=clock.now, say=lambda s: None, log_path=log_path)
    return c, clock


# ------------------------------------------------------------------ sample Gemini answers for the window project
OUTLINE = {
    "project_name": "Hello Window", "app_kind": "winforms", "namespace": "HelloWindow",
    "summary": "A window shows Hello world ten times, one line per second, then closes.",
    "timeline": ([{"step": 1, "time": "0 s", "what_happens": "window opens, line 1 shown",
                   "console_log": "WINDOW OPENED"},
                  {"step": 2, "time": "0 s", "what_happens": "line 1 shown", "console_log": "LINE 1 shown"}]
                 + [{"step": i + 1, "time": f"{i - 1} s", "what_happens": f"line {i} shown",
                     "console_log": f"LINE {i} shown"} for i in range(2, 11)]
                 + [{"step": 12, "time": "10 s", "what_happens": "window closes", "console_log": "WINDOW CLOSED"}]),
    "classes": [
        {"order": 1, "class_name": "LineFeed", "unit_type": "CLASS", "role": "logic",
         "purpose": "Decides the text of each line and when to stop.", "depends_on": [],
         "public_members": ["public string LineTextFor(int lineNumber)", "public bool IsFinished(int linesShown)",
                            "public int MaxLines { get; }"],
         "testable": True},
        {"order": 2, "class_name": "HelloForm", "unit_type": "CLASS", "role": "window",
         "purpose": "The window; a timer adds lines and closes the form.", "depends_on": ["LineFeed"],
         "public_members": ["public HelloForm()"], "testable": False},
        {"order": 3, "class_name": "Program", "unit_type": "ENTRY_POINT", "role": "entry",
         "purpose": "Starts the window.", "depends_on": ["HelloForm"], "public_members": ["public static void Main()"],
         "testable": False},
    ],
}

def form_for(name, tests=None, marker=""):
    """A filled-in work-order form as the stand-in Gemini returns it."""
    if name == "LineFeed":
        return {"class_name": "LineFeed", "base_type": "",
                "members": [
                    {"signature": "public string LineTextFor(int lineNumber)",
                     "rules": ["Returns \"Hello world\" for lineNumber 1 to 10." + marker],
                     "edge_cases": [{"input": "lineNumber = 1", "result": "\"Hello world\""}]},
                    {"signature": "public bool IsFinished(int linesShown)",
                     "rules": ["Returns true when linesShown >= 10, otherwise false."],
                     "edge_cases": [{"input": "linesShown = 9", "result": "false"},
                                    {"input": "linesShown = 10", "result": "true"}]},
                    {"signature": "public int MaxLines { get; }", "rules": ["Always returns 10."], "edge_cases": []}],
                "private_state": [], "handlers": [], "uses": [], "extra_prohibitions": [], "test_cases": tests or []}
    if name == "HelloForm":
        handlers = [{"trigger": "the form is first shown", "timeline_steps": ["1-2"],
                     "actions": ["Console.WriteLine(\"WINDOW OPENED\"); add a Label with feed.LineTextFor(1); shown = 1; "
                                 "Console.WriteLine(\"LINE 1 shown\"); start the timer."]},
                    {"trigger": "each timer tick", "timeline_steps": ["3-12"],
                     "actions": ["If feed.IsFinished(shown): stop the timer, Console.WriteLine(\"WINDOW CLOSED\"), Close().",
                                 "Otherwise: shown = shown + 1; add a Label with feed.LineTextFor(shown); "
                                 "Console.WriteLine(\"LINE \" + shown + \" shown\")."]}]
        return {"class_name": "HelloForm", "base_type": "System.Windows.Forms.Form",
                "members": [{"signature": "public HelloForm()", "rules": ["Creates feed = new LineFeed()."],
                             "edge_cases": []}],
                "private_state": [{"declaration": "private LineFeed feed", "meaning": "created in the constructor"}],
                "controls": [{"name": "lineLabels[n]", "type": "Label", "position": "x = 10, y = 10 + 25 * n",
                              "size": "AutoSize", "text": ""}],
                "handlers": handlers, "uses": [{"class": "LineFeed", "members": ["LineFeed", "LineTextFor", "IsFinished"]}],
                "extra_prohibitions": [], "test_cases": tests or []}
    if name == "Program":
        return {"class_name": "Program", "base_type": "",
                "members": [{"signature": "public static void Main()",
                             "rules": ["Has the [STAThread] attribute.", "Calls ApplicationConfiguration.Initialize().",
                                       "Runs Application.Run(new HelloForm())."], "edge_cases": []}],
                "private_state": [], "handlers": [], "uses": [{"class": "HelloForm", "members": ["HelloForm"]}],
                "extra_prohibitions": [], "test_cases": tests or []}
    return {"class_name": name, "members": []}


LINEFEED_TESTS = [
    {"name": "first line", "method": "LineTextFor", "args": [1], "expected": "Hello world"},
    {"name": "not finished at 9", "method": "IsFinished", "args": [9], "expected": False},
    {"name": "finished at 10", "method": "IsFinished", "args": [10], "expected": True},
]
OK_REVIEW = {"matches": True, "mismatches": []}
EVENT_LOG = ["WINDOW OPENED"] + [f"LINE {i} shown" for i in range(1, 11)] + ["WINDOW CLOSED"]


def good_script():
    return [OUTLINE, form_for("LineFeed", LINEFEED_TESTS), OK_REVIEW, form_for("HelloForm"), OK_REVIEW,
            form_for("Program"), OK_REVIEW]


def answers(*items):
    seq = list(items)
    return lambda prompt="": seq.pop(0) if seq else "S"


def main() -> int:
    print(f"Temporary workspace: {TMP}\n")

    # =============================================================== gemini_client
    print("1. gemini_client: spacing is measured from SEND to SEND")
    rec = []
    c, clock = client_with([{"a": 1}, {"a": 2}, {"a": 3}], reply_seconds=2.0, record=rec)
    for _ in range(3):
        c.generate_json("s", "p")
    sends = [r["sent_at"] for r in rec]
    check("replies take 2 s: sends at 0, 4.5, 9.0 (waits 2.5 s each)", sends == [0.0, 4.5, 9.0] and
          clock.sleeps == [2.5, 2.5], (sends, clock.sleeps))
    rec = []
    c, clock = client_with([{"a": 1}, {"a": 2}, {"a": 3}], reply_seconds=6.0, record=rec)
    for _ in range(3):
        c.generate_json("s", "p")
    check("replies take 6 s: next call goes at once (sends at 0, 6, 12, no waiting)",
          [r["sent_at"] for r in rec] == [0.0, 6.0, 12.0] and clock.sleeps == [], (rec, clock.sleeps))

    print("2. gemini_client: retries and failure reasons (no fallback)")
    rec = []
    c, clock = client_with([GC.GeminiError("QUOTA", "429"), GC.GeminiError("SERVER", "503"), {"ok": True}],
                           record=rec)
    out = c.generate_json("s", "p")
    check("429 then 503 then OK: 3 sends, waits 15 s then 30 s", out == {"ok": True} and len(rec) == 3
          and clock.sleeps[:1] == [15.0] and 30.0 in clock.sleeps, clock.sleeps)
    check("retry sends are still at least 4.5 s apart",
          all(b["sent_at"] - a["sent_at"] >= 4.5 for a, b in zip(rec, rec[1:])))
    c, clock = client_with([GC.GeminiError("QUOTA", "429")] * 5)
    try:
        c.generate_json("s", "p")
        err = None
    except GC.GeminiError as e:
        err = e
    check("still 429 after 3 retries: QUOTA error after 4 sends", err is not None and err.kind == "QUOTA"
          and c.calls_sent == 4, (err, c.calls_sent))
    for kind in ("MODEL_NOT_FOUND", "AUTH", "BAD_REQUEST"):
        c, _ = client_with([GC.GeminiError(kind, "x"), {"never": "used"}])
        try:
            c.generate_json("s", "p")
            got = None
        except GC.GeminiError as e:
            got = e.kind
        check(f"{kind} is not retried (1 send) and is reported as {kind}", got == kind and c.calls_sent == 1)
    c, _ = client_with([("RAW", {"text": '{"a": 1', "finish_reason": "MAX_TOKENS", "blocked_reason": "",
                                 "prompt_tokens": 1, "output_tokens": 1})])
    try:
        c.generate_json("s", "p")
        got = None
    except GC.GeminiError as e:
        got = e.kind
    check("reply cut off at the size limit: TRUNCATED", got == "TRUNCATED")
    for raw, kind in (("", "EMPTY"), ("this is not json", "BAD_JSON")):
        c, _ = client_with([raw])
        try:
            c.generate_json("s", "p")
            got = None
        except GC.GeminiError as e:
            got = e.kind
        check(f"{'empty' if not raw else 'non-JSON'} reply: {kind}", got == kind, got)
    c, _ = client_with([("RAW", {"text": "", "finish_reason": "STOP", "blocked_reason": "SAFETY",
                                 "prompt_tokens": 1, "output_tokens": 0})])
    try:
        c.generate_json("s", "p")
        got = None
    except GC.GeminiError as e:
        got = e.kind
    check("refused by the safety filter: BLOCKED", got == "BLOCKED")
    c, _ = client_with(['```json\n{"fenced": true}\n```'])
    check("JSON inside a ``` fence is accepted", c.generate_json("s", "p") == {"fenced": True})
    saved_key = os.environ.pop("GEMINI_API_KEY", None)
    try:
        GC.GeminiClient()
        got = None
    except GC.GeminiError as e:
        got = e.kind
    if saved_key is not None:
        os.environ["GEMINI_API_KEY"] = saved_key
    check("no API key: NO_KEY (nothing invented)", got == "NO_KEY", got)
    log = TMP / "gem_log.jsonl"
    c, _ = client_with([{"a": 1}, GC.GeminiError("MODEL_NOT_FOUND", "gone")], log_path=log)
    c.generate_json("SYS", "PROMPT", purpose="test")
    try:
        c.generate_json("SYS", "PROMPT2", purpose="test2")
    except GC.GeminiError:
        pass
    recs = [json.loads(x) for x in log.read_text().splitlines()]
    check("every call is logged (request, reply, error)", len(recs) == 2 and recs[0]["prompt"] == "PROMPT"
          and recs[0]["reply"] == '{"a": 1}' and recs[1]["error"].startswith("MODEL_NOT_FOUND"))

    print("2b. gemini_client: model chain (try the best model, fall back, stay on the fallback)")
    calls = []

    def chain_transport(model, system, prompt, temperature, max_tokens, json_mode):
        calls.append(model)
        if model == "best-model":
            raise GC.GeminiError("SERVER", "503 overloaded")
        return {"text": '{"ok": 1}', "finish_reason": "STOP", "blocked_reason": "", "prompt_tokens": 1,
                "output_tokens": 1}
    clock = Clock()
    c = GC.GeminiClient(model=("best-model", "fallback-model"), transport=chain_transport, sleep=clock.sleep,
                        clock=clock.now, say=lambda s: None)
    c.generate_json("s", "p")
    c.generate_json("s", "p")
    check("first model tried ONCE (no retries), then the fallback answers",
          calls[:2] == ["best-model", "fallback-model"] and 15.0 not in clock.sleeps, (calls, clock.sleeps))
    check("after switching, later calls go straight to the fallback (sticky)", calls == ["best-model", "fallback-model",
                                                                                     "fallback-model"], calls)
    check("the switch and its reason are recorded", c.fallbacks == [("best-model", "fallback-model", "SERVER")]
          and c.model == "fallback-model")
    calls.clear()

    def auth_transport(model, *a):
        calls.append(model)
        raise GC.GeminiError("AUTH", "bad key")
    c = GC.GeminiClient(model=("best-model", "fallback-model"), transport=auth_transport, sleep=Clock().sleep,
                        say=lambda s: None)
    try:
        c.generate_json("s", "p")
        got = None
    except GC.GeminiError as e:
        got = e.kind
    check("a key problem (AUTH) does NOT switch models", got == "AUTH" and calls == ["best-model"], calls)
    calls.clear()

    def all_busy(model, *a):
        calls.append(model)
        raise GC.GeminiError("SERVER", "busy")
    clock = Clock()
    c = GC.GeminiClient(model=("best-model", "fallback-model"), transport=all_busy, sleep=clock.sleep,
                        clock=clock.now, say=lambda s: None)
    try:
        c.generate_json("s", "p")
    except GC.GeminiError:
        pass
    check("the last model in the chain still gets the normal 3 retries",
          calls == ["best-model"] + ["fallback-model"] * 4 and [15.0, 30.0, 60.0] == [x for x in clock.sleeps if x >= 15],
          (calls, clock.sleeps))
    check("settings: planning chain 3.6 Flash -> 3.5 Flash Lite; advice stays on 3.5 Flash Lite",
          tuple(cfg.GEMINI_PLANNER_MODELS) == ("gemini-3.6-flash", "gemini-3.5-flash-lite")
          and cfg.GEMINI_CLOUD_MODEL == "gemini-3.5-flash-lite")
    check("settings: time limits 3.6 Flash 120 s, 3.5 Flash Lite 120 s; spacing Flash 12 s, Flash Lite 4.5 s",
          [GC.timeout_for(m) for m in cfg.GEMINI_PLANNER_MODELS] == [120.0, 120.0]
          and [GC.spacing_for(m) for m in cfg.GEMINI_PLANNER_MODELS] == [12.0, 4.5]
          and GC.spacing_for("unknown-model") == cfg.GEMINI_MIN_SECONDS_BETWEEN_CALLS)
    rec = []
    c, clock = client_with([{"a": 1}, {"a": 2}], reply_seconds=1.0, record=rec)
    c.model = "gemini-3.6-flash"
    c.generate_json("s", "p")
    c.generate_json("s", "p")
    check("3.6 Flash calls are sent 12 s apart (5 per minute), send-to-send",
          [r["sent_at"] for r in rec] == [0.0, 12.0], [r["sent_at"] for r in rec])

    print("2c. gemini_client: each model's time limit reaches the connection; screen lines")
    seen = []

    def timed_transport(model, system, prompt, temperature, max_tokens, json_mode):
        seen.append((model, timed_transport.timeout_s))
        if model == "gemini-3.6-flash":
            raise GC.GeminiError("QUOTA", "Too many requests / quota (HTTP 429): 20 per day used.")
        return {"text": '{"ok": 1}', "finish_reason": "STOP", "blocked_reason": "", "prompt_tokens": 1,
                "output_tokens": 1}
    timed_transport.timeout_s = 0
    lines = []
    clock = Clock()
    c = GC.GeminiClient(model=cfg.GEMINI_PLANNER_MODELS, transport=timed_transport, sleep=clock.sleep,
                        clock=clock.now, say=lines.append)
    c.generate_json("s", "p", purpose="work order X")
    check("3.6 Flash out of quota (429): at once (no waiting) to 3.5 Flash Lite, each with its 120 s limit",
          seen == [("gemini-3.6-flash", 120.0), ("gemini-3.5-flash-lite", 120.0)]
          and c.model == "gemini-3.5-flash-lite" and 15.0 not in clock.sleeps, (seen, clock.sleeps))
    check("screen says which model, what for and the limit, before each call",
          any("gemini-3.6-flash: work order X (up to 120 s)" in x for x in lines)
          and any("gemini-3.5-flash-lite: work order X (up to 120 s)" in x for x in lines), lines)
    check("screen says how it ended: NETWORK after .. s, then answered in .. s",
          any("gemini-3.6-flash: QUOTA after" in x for x in lines)
          and any("gemini-3.5-flash-lite: answered in" in x for x in lines)
          and any("switching to gemini-3.5-flash-lite." in x for x in lines)
          and not any("for the rest of this run" in x for x in lines), lines)
    check("--model override: only that model; no override: the chain from the settings",
          IN.planner_models("gemini-3.5-flash") == ("gemini-3.5-flash",)
          and IN.planner_models("") == tuple(cfg.GEMINI_PLANNER_MODELS))

    # =============================================================== checks by code
    print("3. outline checks")
    check("good outline: no problems", IN.check_outline(OUTLINE) == [], IN.check_outline(OUTLINE))

    def bad(change, expect):
        o = copy.deepcopy(OUTLINE)
        change(o)
        probs = IN.check_outline(o)
        return any(expect in p for p in probs), probs
    cases = [
        ("technology not stated", lambda o: o.update(app_kind="unknown"), "UNKNOWN_TECHNOLOGY"),
        ("unknown technology word", lambda o: o.update(app_kind="wpf"), "not one of"),
        ("two entry points", lambda o: o["classes"][1].update(unit_type="ENTRY_POINT", role="entry"),
         "exactly one ENTRY_POINT"),
        ("entry point not last", lambda o: o["classes"][2].update(order=0), "must come last"),
        ("dependency missing", lambda o: o["classes"][1].update(depends_on=["Ghost"]), "not in the plan"),
        ("dependency later", lambda o: o["classes"][0].update(depends_on=["HelloForm"]), "does not come earlier"),
        ("window class marked testable", lambda o: o["classes"][1].update(testable=True), "cannot be testable"),
        ("invalid class name", lambda o: o["classes"][0].update(class_name="Line Feed"), "not a valid C# name"),
        ("duplicate class name", lambda o: o["classes"][1].update(class_name="linefeed"), "used twice"),
        ("winforms without a window class", lambda o: o["classes"][1].update(role="logic"), "role 'window'"),
        ("console with a window class", lambda o: o.update(app_kind="console"), "no window class"),
        ("no testable class", lambda o: o["classes"][0].update(testable=False), "no class is testable"),
        ("bad namespace", lambda o: o.update(namespace="Hello Window"), "namespace"),
    ]
    for title, change, expect in cases:
        ok, probs = bad(change, expect)
        check(f"outline problem found: {title}", ok, probs)

    print("4. work-order form checks (the detailed list is in check_work_order.py)")
    good = {n: IN.check_class_work_order(WO.assemble(form_for(n, LINEFEED_TESTS if n == "LineFeed" else None),
                                                     IN.WO.outline_class(OUTLINE, n), OUTLINE), OUTLINE)
            for n in ("LineFeed", "HelloForm", "Program")}
    check("stand-in forms for LineFeed, HelloForm, Program: no problems", all(v == [] for v in good.values()), good)
    bad_form = form_for("LineFeed", LINEFEED_TESTS[:2])
    probs = IN.check_class_work_order(WO.assemble(bad_form, OUTLINE["classes"][0], OUTLINE), OUTLINE)
    check("a form with too few tests is refused", any("at least 3" in x for x in probs), probs)
    check("outline: property without accessors is found",
          any("without accessors" in x for x in IN.check_outline(
              {**OUTLINE, "classes": [dict(OUTLINE["classes"][0], public_members=["public int MaxLines"])]
               + OUTLINE["classes"][1:]})))
    check("outline: missing timeline is found", any("timeline" in x for x in IN.check_outline(
        {k: v for k, v in OUTLINE.items() if k != "timeline"})))

    print("4b. outline checks added in ingest 1.1.1 and 1.2.0")
    o = copy.deepcopy(OUTLINE)
    o["classes"][1]["public_members"] = ["public void ShowWindow()"]
    check("outline: winforms window class without its constructor is refused",
          any("is the Form itself" in x for x in IN.check_outline(o)))
    o = copy.deepcopy(OUTLINE)
    o["classes"][0]["public_members"] = ["public void AddLine()", "public bool ShouldStop()", "public int Count { get; }"]
    check("outline: testable class with only AddLine/ShouldStop (no value method) is refused",
          any("takes a value and returns a value" in x for x in IN.check_outline(o)))
    check("value-method rule: IsFinished(int) yes; AddLine(), ShouldStop(), Add(int) void no",
          IN._is_value_method("public bool IsFinished(int linesShown)") and not IN._is_value_method("public void AddLine()")
          and not IN._is_value_method("public bool ShouldStop()") and not IN._is_value_method("public void Add(int x)"))
    check("orchestrator briefing is in the outline and work-order instructions",
          "HOW YOUR PLAN IS USED" in IN.OUTLINE_SYSTEM and "HOW YOUR PLAN IS USED" in IN.WORK_ORDER_SYSTEM
          and "cannot read properties" in IN.ORCHESTRATOR_BRIEFING)
    o = copy.deepcopy(OUTLINE)
    o["classes"][2]["public_members"] = []
    check("outline: entry point without Main in its members is refused",
          any("must list its Main" in x for x in IN.check_outline(o)))

    # =============================================================== full ingestion
    print("5. full ingestion with the stand-in Gemini")
    doc = TMP / "DD" / "hello_window.md"
    real = HERE.parent / "data" / "DD" / "hello_window.md"        # the real design document (CR 21)
    doc.write_text(real.read_text(encoding="utf-8")
                   if real.exists() else "# Hello Window\nTechnology: winforms\n",
                   encoding="utf-8")
    db = DatabaseManager()
    rec = []
    c, clock = client_with(good_script(), record=rec)
    pid, out = run_quiet(IN.Ingestion(db, c, ask=answers("A")).run, doc, "hw")
    steps = db.get_project_steps(pid) if pid else []
    check("project created with 3 steps in order", [s["class_name"] for s in steps] == ["LineFeed", "HelloForm", "Program"])
    check("steps carry namespace, file, unit type", [(s["namespace"], s["filename"], s["unit_type"]) for s in steps] ==
          [("HelloWindow", "LineFeed.cs", "CLASS"), ("HelloWindow", "HelloForm.cs", "CLASS"),
           ("HelloWindow", "Program.cs", "ENTRY_POINT")])
    check("test cases stored only for the testable class", [len(s["test_cases"]) for s in steps] == [3, 0, 0])
    check("every step carries its work order; the stored prompt is the work order's fixed layout",
          all(s["work_order"].get("class_name") == s["class_name"] and s["spec_prompt"] == WO.render_prompt(s["work_order"])
              for s in steps))
    check("entry point's expected console lines copied from the timeline", steps[2]["work_order"].get(
        "expected_output_lines") == EVENT_LOG)
    check("prerequisites follow depends_on", [s["prerequisite_step_ids"] for s in steps] ==
          [[], [steps[0]["step_id"]], [steps[1]["step_id"]]])
    pdir = cfg.PROJECTS_DIR / "hw" / "prompts"
    names = sorted(p.name for p in pdir.iterdir())
    check("prompts folder: design document, outline, numbered prompt files, Gemini log",
          all(x in names for x in ("design_document.md", "outline.md", "outline.json", "01_LineFeed.md",
                                   "02_HelloForm.md", "03_Program.md", "03_Program.json", "gemini_log.jsonl")), names)
    check("outline.md shows technology and classes", "**winforms**" in (pdir / "outline.md").read_text()
          and "### 1. LineFeed" in (pdir / "outline.md").read_text())
    check("entry prompt file keeps the expected event log", "LINE 10 shown" in (pdir / "03_Program.md").read_text())
    check("7 Gemini calls (outline + 3 x prompt and review), logged",
          c.calls_sent == 7 and len((pdir / "gemini_log.jsonl").read_text().splitlines()) == 7, c.calls_sent)
    check("temperatures: outline 0, prompts 0.1, reviews 0",
          [r["temperature"] for r in rec] == [0.0, 0.1, 0.0, 0.1, 0.0, 0.1, 0.0], [r["temperature"] for r in rec])
    check("review request carries the approved timeline", "BEHAVIOUR TIMELINE" in rec[2]["prompt"]
          and "WINDOW CLOSED" in rec[2]["prompt"] and "real mismatches" in rec[2]["system"].lower())
    check("review also checks calls between classes and gets the briefing",
          "calls between classes" in rec[2]["system"] and "HOW YOUR PLAN IS USED" in rec[2]["system"])
    check("planner token limit used on every planning call", all(r["max_tokens"] == cfg.GEMINI_PLANNER_MAX_TOKENS
                                                                 for r in rec), [r["max_tokens"] for r in rec])
    check("approved outline saved (outline_approved.json)", (pdir / "outline_approved.json").exists())
    check("outline shown with the timeline for approval", "BEHAVIOUR TIMELINE" in out and "[console: WINDOW CLOSED]" in out)
    check("work-order files record the review verdict", "Review against the approved outline/timeline: matches" in
          (pdir / "01_LineFeed.md").read_text())
    check("calls spaced 4.5 s send-to-send", all(b["sent_at"] - a["sent_at"] >= 4.5 for a, b in zip(rec, rec[1:])))
    check("HelloForm's request includes LineFeed's finished work order (same member names)",
          "WORK ORDERS ALREADY FILLED IN" in rec[3]["prompt"] and "Write the class LineFeed" in rec[3]["prompt"])
    check("only HelloForm is told it carries the timeline (as handlers)", "THIS CLASS CARRIES THE TIMELINE: describe it as handlers"
          in rec[3]["prompt"]
          and "does NOT carry the timeline" in rec[1]["prompt"] and "does NOT carry the timeline" in rec[5]["prompt"])
    check("prompt request explains the test format", "TEST CASE FORMAT" in rec[1]["system"])
    check("project remembers the technology", db.get_project(project_id=pid)["config_override"].get("app_kind") == "winforms")
    check("window program: no 'do not run it' note any more; told the next command",
          "do not run" not in out and "python run_engine.py --project" in out)

    # (1.2.4, ingest 1.3.4) --reuse-work-orders: the same outline again, every work order kept, no Gemini call
    c2, _ = client_with([], record=[])
    pid2, out2 = run_quiet(IN.Ingestion(db, c2, ask=answers()).run, doc, "hw", True, True, True)
    check("--reuse-outline --reuse-work-orders: all 3 work orders kept, NO Gemini call, steps written again",
          pid2 and c2.calls_sent == 0 and out2.count("reused from the last run") == 3
          and len(db.get_project_steps(pid2)) == 3, (c2.calls_sent, out2[-600:]))
    wo_file = cfg.PROJECTS_DIR / "hw" / "prompts" / "02_HelloForm.json"
    data = json.loads(wo_file.read_text(encoding="utf-8"))
    data["_review"] = "mismatch"
    wo_file.write_text(json.dumps(data), encoding="utf-8")
    c3, _ = client_with(good_script()[3:5], record=[])
    pid3, out3 = run_quiet(IN.Ingestion(db, c3, ask=answers()).run, doc, "hw", True, True, True)
    check("a kept-back work order whose review did not match is made again (2 calls: form + review)",
          pid3 and c3.calls_sent == 2 and out3.count("reused from the last run") == 2, (c3.calls_sent, out3[-600:]))
    err = expect_error(lambda: IN.Ingestion(db, c3, ask=answers()).run(doc, "hw", True, False, True))
    check("--reuse-work-orders without --reuse-outline: BAD_OPTIONS",
          isinstance(err, IN.IngestError) and err.kind == "BAD_OPTIONS", err)

    print("6. outline fixed by Gemini after the code check")
    bad_outline = copy.deepcopy(OUTLINE)
    bad_outline["classes"][1]["testable"] = True
    rec = []
    c, _ = client_with([bad_outline] + good_script(), record=rec)
    pid, out = run_quiet(IN.Ingestion(db, c, ask=answers("A")).run, doc, "hw_fix")
    check("second outline request lists the problem; ingestion completes",
          pid and "cannot be testable" in rec[1]["prompt"] and c.calls_sent == 8)

    print("7. you reject the outline with a note")
    rec = []
    c, _ = client_with([OUTLINE, OUTLINE] + good_script(), record=rec)
    pid, out = run_quiet(IN.Ingestion(db, c, ask=answers("R", "Line 1 at 0 s", "R", "Close at 10 s", "A")).run,
                         doc, "hw_reject")
    check("second outline request carries your note and the previous outline", pid and "Line 1 at 0 s" in rec[1]["prompt"]
          and "YOUR PREVIOUS OUTLINE" in rec[1]["prompt"])
    check("third outline request carries BOTH notes (they add up); then approved",
          "Line 1 at 0 s" in rec[2]["prompt"] and "Close at 10 s" in rec[2]["prompt"] and len(db.get_project_steps(pid)) == 3)

    print("7b. automatic review finds a mismatch -> one rewrite")
    rec = []
    bad_review = {"matches": False, "mismatches": ["line 1 appears after 1 s instead of at 0 s"]}
    script = [OUTLINE, form_for("LineFeed", LINEFEED_TESTS), OK_REVIEW, form_for("HelloForm"), bad_review,
              form_for("HelloForm"), OK_REVIEW, form_for("Program"), OK_REVIEW]
    c, _ = client_with(script, record=rec)
    pid, out = run_quiet(IN.Ingestion(db, c, ask=answers("A")).run, doc, "hw_review")
    check("rewrite request lists the review's mismatch; ingestion completes",
          pid and "MISMATCHES WITH THE APPROVED PLAN" in rec[5]["prompt"] and "after 1 s" in rec[5]["prompt"]
          and c.calls_sent == 9)
    check("work-order file says it matched after one correction", "matches (after one correction)" in
          (cfg.PROJECTS_DIR / "hw_review" / "prompts" / "02_HelloForm.md").read_text())
    c, _ = client_with([OUTLINE, form_for("LineFeed", LINEFEED_TESTS), bad_review, form_for("LineFeed", LINEFEED_TESTS),
                        bad_review])
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_review_fail"))
    check("still mismatched after the rewrite: REVIEW_FAILED, nothing in the database",
          isinstance(err, IN.IngestError) and err.kind == "REVIEW_FAILED"
          and db.get_project(project_name="hw_review_fail") is None, err)
    c, _ = client_with([OUTLINE, form_for("LineFeed", LINEFEED_TESTS), {"verdict": "fine"}])
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_review_bad"))
    check("unusable review reply: REVIEW_UNUSABLE (not treated as a pass)",
          isinstance(err, IN.IngestError) and err.kind == "REVIEW_UNUSABLE")

    print("8. stopping and failures write nothing to the database")
    c, _ = client_with(good_script())
    pid, out = run_quiet(IN.Ingestion(db, c, ask=answers("S")).run, doc, "hw_stop")
    check("S at the outline: nothing in the database", pid is None and db.get_project(project_name="hw_stop") is None)
    c, _ = client_with([OUTLINE, form_for("LineFeed", []), form_for("LineFeed", [])])  # no review: code check fails
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_badprompt"))
    check("form still incomplete after the fix try: WORK_ORDER_INVALID, nothing in the database",
          isinstance(err, IN.IngestError) and err.kind == "WORK_ORDER_INVALID"
          and db.get_project(project_name="hw_badprompt") is None, err)
    c, _ = client_with([OUTLINE, form_for("LineFeed", LINEFEED_TESTS, marker=" etc."),
                        form_for("LineFeed", LINEFEED_TESTS, marker=" etc.")])
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_vague"))
    check("vague wording ('etc.') still there after the fix try: WORK_ORDER_INVALID naming it",
          isinstance(err, IN.IngestError) and err.kind == "WORK_ORDER_INVALID"
          and any("vague wording" in p for p in err.problems), err)
    o_py = copy.deepcopy(OUTLINE)
    o_py["language"] = "python"
    c, _ = client_with([o_py])
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_python"))
    check("a language without a pack: NO_LANGUAGE_PACK after approval, before any work-order call",
          isinstance(err, IN.IngestError) and err.kind == "NO_LANGUAGE_PACK" and c.calls_sent == 1, err)
    c, _ = client_with([OUTLINE, GC.GeminiError("MODEL_NOT_FOUND", "retired")])
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_gemfail"))
    check("Gemini failure mid-way: GeminiError, nothing in the database",
          isinstance(err, GC.GeminiError) and db.get_project(project_name="hw_gemfail") is None)
    unknown = copy.deepcopy(OUTLINE)
    unknown["app_kind"] = "unknown"
    c, _ = client_with([unknown, OUTLINE])
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_unknown"))
    check("technology not stated: stops at once (no second guess), 1 call",
          isinstance(err, IN.IngestError) and err.kind == "OUTLINE_INVALID" and c.calls_sent == 1)
    c, _ = client_with([bad_outline, bad_outline])
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_badoutline"))
    check("outline still wrong after the fix try: OUTLINE_INVALID", isinstance(err, IN.IngestError)
          and err.kind == "OUTLINE_INVALID" and c.calls_sent == 2)

    print("9. ingesting again")
    c, _ = client_with(good_script())
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw"))
    check("existing project without --replace: PROJECT_EXISTS, no Gemini call",
          isinstance(err, IN.IngestError) and err.kind == "PROJECT_EXISTS" and c.calls_sent == 0)
    old_pid = db.get_project(project_name="hw")["project_id"]
    (cfg.PROJECTS_DIR / "hw" / "src").mkdir(parents=True, exist_ok=True)
    (cfg.PROJECTS_DIR / "hw" / "src" / "LineFeed.cs").write_text("old")
    c, _ = client_with(good_script())
    pid, out = run_quiet(IN.Ingestion(db, c, ask=answers("A")).run, doc, "hw", True)
    backups = [p.name for p in cfg.BACKUPS_DIR.iterdir()]
    check("--replace: same project, 3 new steps, old prompts and src copied to backups",
          pid == old_pid and len(db.get_project_steps(pid)) == 3
          and any(n.endswith("_hw_prompts") for n in backups) and any(n.endswith("_hw_src") for n in backups), backups)
    rec = []
    c, _ = client_with(good_script()[1:], record=rec)        # no outline in the script: none may be asked for
    pid, out = run_quiet(IN.Ingestion(db, c, ask=answers()).run, doc, "hw", True, True)
    check("--reuse-outline: no outline call, no approval question, 6 calls, approved outline kept",
          pid == old_pid and c.calls_sent == 6 and not any(r["system"].startswith("You plan") for r in rec)
          and (cfg.PROJECTS_DIR / "hw" / "prompts" / "outline_approved.json").exists()
          and "reusing the outline you approved" in out, (c.calls_sent, out[-300:]))
    c, _ = client_with(good_script())
    err = expect_error(lambda: IN.Ingestion(db, c, ask=answers("A")).run(doc, "hw_none", False, True))
    check("--reuse-outline without an approved outline: NO_APPROVED_OUTLINE", isinstance(err, IN.IngestError)
          and err.kind == "NO_APPROVED_OUTLINE" and c.calls_sent == 0)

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


def run_quiet(fn, *a):
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = fn(*a)
    return result, buf.getvalue()


def expect_error(fn):
    import io
    import contextlib
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            fn()
    except Exception as e:
        return e
    return None


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_milestone6", main))

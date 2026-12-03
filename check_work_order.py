r"""check_work_order.py - self-check of the WORK ORDERS (work_order.py 1.0.0, ingest.py 1.2.0, run_engine.py 1.2.0,
database_manager.py 2.1.0). No Gemini, no Pinky, no dotnet.

VERSION 1.1.6  (harness -> orchestrator, CR 48; 1.1.5 help text for the new folder layout, CR 22)

Runs in a temporary workspace (its own database and folders). Your real database and projects are NOT touched.
It uses a copy of YOUR approved hello_window outline (2026-11-24) and realistic filled-in forms for its three
classes, so the checks are tried on the exact plan that will be ingested again.

Usage (from C:\AI\Orchestrator\code):
    python check_work_order.py          expect:  ALL nn CHECKS PASSED

What is checked
  1. The C# pack: reading public members from finished code; signatures; vague phrases; unknown language.
  2. The form checks: realistic forms for HelloLogic / HelloWindow / Program pass; each kind of gap is found
     (members not equal to the outline, missing rules or edge cases, vague words, rules naming nothing, events
     not matching the timeline, events in the wrong class, uses outside the dependencies or of unknown members,
     tests calling properties, untested methods, the window not being a Form, prohibitions against itself).
  3. The prompt layout: fixed headings, conductor-owned fields (times and console lines from the timeline,
     standard prohibitions, expected console lines) are present and Gemini cannot change them.
  4. The database keeps the work order (new column; old databases get it added automatically).
  5. The run engine: connection points from committed code go to Pinky in dependency_signatures; a member
     missing in the committed code stops the step (PLAN_MISMATCH, nothing counted); code without a listed member
     fails the rule check (counted); steps without a work order are sent as before.

CHANGELOG
---------
1.1.6  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.1.5  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.1.4  2026-11-28  work_order 1.4.0 (form version 3): the realistic HelloWindow form has its clock (Stopwatch) and its
                   controls (lineLabels[n], created while running); the prompt-length bound is 4,000 characters (the
                   three new window rules and the CONTROLS section add about 450).
1.1.3  2026-11-28  work_order 1.3.0 / run_engine (milestone 9): Pinky gets the model's complete texts from the conductor
                   (system_text with rule 8, user_text holding the work-order prompt); the attempt row stores exactly
                   that text (was: the work-order prompt alone).
1.1.2  2026-11-26  work_order 1.2.0 (milestone 8): new form case - a window constructor rule that starts the timer is
                   refused; the window's prompt carries the two winforms rules (start on Shown, Timer written in
                   full); the logic class does not. The window prompt's length limit is now 2,900 characters (the two
                   rules add about 210).
1.1.1  2026-11-26  ingest 1.2.3: an entry point worded differently (Application.Run and HelloWindow in one rule) is
                   accepted.
1.1.0  2026-11-26  work_order 1.1.0 (HANDLERS, form version 2): realistic HelloWindow form written as two handlers
                   ("first shown" = steps 1-2, "each tick" = steps 3-12); new checks: a step produced by no handler or
                   by two, bad step numbers, console lines not written by the actions, the OLD per-step style refused
                   as repetition (handlers and actions), repeated member rules, EXPECTED RESULT block, prompt now
                   short, form version 1 refused by the run engine (OLD_FORM, nothing sent, nothing counted).
                   The test database connections are now closed, so Windows can delete the temporary folder.
1.0.0  2026-11-26  new.
                   * Logging: every run is also written to logs\<script>_<date_time>.log and logs\run_history.log (run_log.py).
"""

import os
import sys
import copy
import json
import shutil
import sqlite3
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="wocheck_"))
os.environ["PINKY_WORKSPACE_ROOT"] = str(TMP)          # must be set BEFORE the conductor files are imported
sys.path.insert(0, str(HERE))

import io                                                # noqa: E402
import contextlib                                        # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    import conductor_config as cfg                       # noqa: E402
import work_order as WO                                  # noqa: E402
import ingest as IN                                      # noqa: E402
import run_engine as RE                                  # noqa: E402
from database_manager import DatabaseManager             # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


def has(problems, text):
    return any(text in p for p in problems)


# ------------------------------------------------------------------ the user's approved outline (copy, 2026-11-24)
OUTLINE = {
    "project_name": "HelloWindow", "app_kind": "winforms", "namespace": "HelloWindowApp",
    "summary": "A Windows Forms application that displays lines of text one by one every second up to 10 lines.",
    "timeline": ([{"step": 1, "time": "0 s", "what_happens": "The window opens.", "console_log": "WINDOW OPENED"},
                  {"step": 2, "time": "0 s", "what_happens": "Line 1 is shown on the window.",
                   "console_log": "LINE 1 shown"}]
                 + [{"step": n + 1, "time": f"{n - 1} s", "what_happens": f"Line {n} is shown on the window.",
                     "console_log": f"LINE {n} shown"} for n in range(2, 11)]
                 + [{"step": 12, "time": "10 s", "what_happens": "The window closes.", "console_log": "WINDOW CLOSED"}]),
    "classes": [
        {"order": 1, "class_name": "HelloLogic", "unit_type": "CLASS", "role": "logic",
         "purpose": "Manages text content, line counting, console log messages, and completion state.",
         "depends_on": [], "testable": True,
         "public_members": ["public int TargetLineCount { get; }", "public string GetLineText(int lineIndex)",
                            "public string GetLineLogText(int lineNumber)", "public bool IsFinished(int linesShown)"]},
        {"order": 2, "class_name": "HelloWindow", "unit_type": "CLASS", "role": "window",
         "purpose": "Represents the WinForms window displaying lines of text sequentially on a timer.",
         "depends_on": ["HelloLogic"], "public_members": ["public HelloWindow(HelloLogic logic)"], "testable": False},
        {"order": 3, "class_name": "Program", "unit_type": "ENTRY_POINT", "role": "entry",
         "purpose": "Starts the WinForms application and runs the main window.",
         "depends_on": ["HelloLogic", "HelloWindow"], "public_members": ["public static void Main()"],
         "testable": False},
    ],
}
CLS = {c["class_name"]: c for c in OUTLINE["classes"]}
LOG = ["WINDOW OPENED"] + [f"LINE {n} shown" for n in range(1, 11)] + ["WINDOW CLOSED"]

LOGIC_TESTS = [
    {"name": "line text for index 0", "method": "GetLineText", "args": [0], "expected": "Hello world"},
    {"name": "line text for index 9", "method": "GetLineText", "args": [9], "expected": "Hello world"},
    {"name": "log text for line 1", "method": "GetLineLogText", "args": [1], "expected": "LINE 1 shown"},
    {"name": "log text for line 10", "method": "GetLineLogText", "args": [10], "expected": "LINE 10 shown"},
    {"name": "not finished after 9", "method": "IsFinished", "args": [9], "expected": False},
    {"name": "finished after 10", "method": "IsFinished", "args": [10], "expected": True},
]


def logic_form():
    return {
        "class_name": "HelloLogic", "base_type": "",
        "members": [
            {"signature": "public int TargetLineCount { get; }", "rules": ["Always returns 10."], "edge_cases": []},
            {"signature": "public string GetLineText(int lineIndex)",
             "rules": ["Returns \"Hello world\" for every lineIndex."],
             "edge_cases": [{"input": "lineIndex = 0", "result": "\"Hello world\""},
                            {"input": "lineIndex = 9", "result": "\"Hello world\""}]},
            {"signature": "public string GetLineLogText(int lineNumber)",
             "rules": ["Returns \"LINE \" + lineNumber + \" shown\"."],
             "edge_cases": [{"input": "lineNumber = 1", "result": "\"LINE 1 shown\""},
                            {"input": "lineNumber = 10", "result": "\"LINE 10 shown\""}]},
            {"signature": "public bool IsFinished(int linesShown)",
             "rules": ["Returns true when linesShown is 10 or more, otherwise false."],
             "edge_cases": [{"input": "linesShown = 0", "result": "false"}, {"input": "linesShown = 9", "result": "false"},
                            {"input": "linesShown = 10", "result": "true"}]},
        ],
        "private_state": [], "handlers": [], "uses": [], "extra_prohibitions": [],
        "test_cases": copy.deepcopy(LOGIC_TESTS),
    }


TICK_ACTIONS = [
    "If logic.IsFinished(linesShown): stop the timer, Console.WriteLine(\"WINDOW CLOSED\") and call Close().",
    "Otherwise: add a Label with the text logic.GetLineText(linesShown) at x 10, y 10 + 25 * linesShown, add 1 to "
    "linesShown, then Console.WriteLine(logic.GetLineLogText(linesShown)).",
]


def window_form():
    handlers = [
        {"trigger": "the window is first shown (its Shown event)", "timeline_steps": [1, 2],
         "actions": ["Console.WriteLine(\"WINDOW OPENED\").",
                     "Add a Label with the text logic.GetLineText(0) at x 10, y 10; set linesShown to 1; "
                     "Console.WriteLine(logic.GetLineLogText(1)).",
                     "Start the timer."]},
        {"trigger": "each tick of the timer", "timeline_steps": ["3-12"], "actions": list(TICK_ACTIONS)},
    ]
    return {
        "class_name": "HelloWindow", "base_type": "System.Windows.Forms.Form",
        "members": [{"signature": "public HelloWindow(HelloLogic logic)",
                     "rules": ["Stores logic in the field _logic.", "Sets Text to \"Hello Window\" and ClientSize to 400 by 400.",
                               "Throws ArgumentNullException when logic is null."],
                     "edge_cases": [{"input": "logic = null", "result": "ArgumentNullException"}]}],
        "private_state": [{"declaration": "private readonly HelloLogic _logic", "meaning": "the logic given to the constructor"},
                          {"declaration": "private int linesShown", "meaning": "number of lines shown; starts at 0"},
                          {"declaration": "private System.Windows.Forms.Timer timer",
                           "meaning": "Interval 1000 ms; created in the constructor, not started"},
                          {"declaration": "private System.Diagnostics.Stopwatch clock",
                           "meaning": "the clock; started when the window is first shown"}],
        "controls": [{"name": "lineLabels[n]", "type": "Label", "position": "x = 10, y = 10 + 25 * n",
                      "size": "AutoSize", "text": ""}],
        "handlers": handlers,
        "uses": [{"class": "HelloLogic", "members": ["GetLineText", "GetLineLogText", "IsFinished"]}],
        "extra_prohibitions": ["No Thread.Sleep (it would freeze the window)."],
        "test_cases": [],
    }


def unrolled_handlers():
    """The OLD per-step style (form version 1 thinking): one handler per tick - must be refused."""
    hs = [window_form()["handlers"][0]]
    for n in range(1, 10):
        hs.append({"trigger": f"timer tick number {n}", "timeline_steps": [n + 2],
                   "actions": [f"Add a Label with logic.GetLineText({n}) at x 10, y {10 + 25 * n}; set linesShown to "
                               f"{n + 1}; Console.WriteLine(logic.GetLineLogText({n + 1}))."]})
    hs.append({"trigger": "timer tick number 10", "timeline_steps": [12],
               "actions": ["Stop the timer, Console.WriteLine(\"WINDOW CLOSED\"), call Close()."]})
    return hs


def program_form():
    return {
        "class_name": "Program", "base_type": "",
        "members": [{"signature": "public static void Main()",
                     "rules": ["Has the [STAThread] attribute.", "Calls ApplicationConfiguration.Initialize().",
                               "Creates var logic = new HelloLogic().",
                               "Runs Application.Run(new HelloWindow(logic)); the program ends when the window closes."],
                     "edge_cases": []}],
        "private_state": [], "handlers": [],
        "uses": [{"class": "HelloLogic", "members": ["HelloLogic"]}, {"class": "HelloWindow", "members": ["HelloWindow"]}],
        "extra_prohibitions": [], "test_cases": [],
    }


FORMS = {"HelloLogic": logic_form, "HelloWindow": window_form, "Program": program_form}


def wo_of(name, change=None):
    form = FORMS[name]()
    if change:
        change(form)
    return WO.assemble(form, CLS[name], OUTLINE)


def problems_of(name, change=None):
    return IN.check_class_work_order(wo_of(name, change), OUTLINE)


# ------------------------------------------------------------------ committed code used by the engine checks
LOGIC_CODE = """namespace HelloWindowApp
{
    public class HelloLogic
    {
        public int TargetLineCount { get; } = 10;
        public string GetLineText(int lineIndex) => "Hello world";
        public string GetLineLogText(int lineNumber) => $"LINE {lineNumber} shown";
        public bool IsFinished(int linesShown) { return linesShown >= TargetLineCount; }
    }
}
"""
LOGIC_CODE_NO_ISFINISHED = LOGIC_CODE.replace(
    "        public bool IsFinished(int linesShown) { return linesShown >= TargetLineCount; }\n", "")
WINDOW_CODE = """namespace HelloWindowApp;
public class HelloWindow : System.Windows.Forms.Form
{
    private readonly HelloLogic _logic;
    public HelloWindow(HelloLogic logic) { _logic = logic ?? throw new ArgumentNullException(nameof(logic)); }
}
"""


def main() -> int:
    print(f"Temporary workspace: {TMP}\n")

    # =========================================================== 1. the C# pack
    print("1. C# language pack")
    pack = WO.get_pack("csharp")
    header, members = pack.extract_public_members(LOGIC_CODE, "HelloLogic")
    check("public members read from finished code", members == CLS["HelloLogic"]["public_members"], members)
    header, members = pack.extract_public_members(WINDOW_CODE, "HelloWindow")
    check("window: header with base type, constructor read",
          header == "public class HelloWindow : System.Windows.Forms.Form"
          and members == ["public HelloWindow(HelloLogic logic)"], (header, members))
    with contextlib.redirect_stdout(io.StringIO()) as out:
        rc = WO._selftest()
    check("work_order.py's own self-check passes", rc == 0, out.getvalue())
    try:
        WO.get_pack("python")
        got = None
    except WO.WorkOrderError as e:
        got = e.kind
    check("a language without a pack stops with NO_LANGUAGE_PACK", got == "NO_LANGUAGE_PACK", got)

    # =========================================================== 2. the form checks
    print("2. form checks on realistic forms (your approved hello_window outline)")
    for name in FORMS:
        probs = problems_of(name)
        check(f"realistic {name} form: no problems", probs == [], probs)

    print("2b. each kind of gap is found")
    cases = [
        ("HelloLogic", "member not in the outline",
         lambda f: f["members"].append({"signature": "public void Reset()", "rules": ["Sets nothing to 0."],
                                        "edge_cases": []}), "not in the approved outline"),
        ("HelloLogic", "outline member missing", lambda f: f["members"].pop(), "is missing"),
        ("HelloLogic", "member signature changed",
         lambda f: f["members"][3].update(signature="public bool IsFinished(long linesShown)"), "not in the approved outline"),
        ("HelloLogic", "member without rules", lambda f: f["members"][1].update(rules=[]), "at least one rule"),
        ("HelloLogic", "method with parameters but no edge cases", lambda f: f["members"][3].update(edge_cases=[]),
         "give edge cases"),
        ("HelloLogic", "edge case without a result",
         lambda f: f["members"][3]["edge_cases"].append({"input": "linesShown = -1", "result": ""}),
         "both an input and an exact result"),
        ("HelloLogic", "vague word 'etc.'",
         lambda f: f["members"][1]["rules"].append("Handles negative indexes, large indexes etc."), "vague wording"),
        ("HelloLogic", "vague 'as needed'",
         lambda f: f["members"][3]["rules"].append("Logs the result as needed."), "vague wording"),
        ("HelloLogic", "rule that names no member or value",
         lambda f: f["members"][1]["rules"].append("Returns the right text."), "names no member, value or class"),
        ("HelloLogic", "test calling a property",
         lambda f: f["test_cases"].append({"name": "target is 10", "method": "TargetLineCount", "expected": 10}),
         "properties and constructors cannot be tested"),
        ("HelloLogic", "method without a test",
         lambda f: f.update(test_cases=[t for t in LOGIC_TESTS if t["method"] != "GetLineLogText"]),
         "without a test: GetLineLogText"),
        ("HelloLogic", "fewer than 3 tests", lambda f: f.update(test_cases=LOGIC_TESTS[:2]), "at least 3"),
        ("HelloLogic", "duplicate test names",
         lambda f: f["test_cases"].append(dict(LOGIC_TESTS[0])), "names must all differ"),
        ("HelloLogic", "handlers in a class that does not carry the timeline",
         lambda f: f.update(handlers=[{"trigger": "x", "timeline_steps": [1], "actions": ["y 1"]}]),
         "handlers must be empty"),
        ("HelloLogic", "the same rule repeated per value (unrolled)",
         lambda f: f["members"][1].update(rules=[f"Returns \"Hello world\" for lineIndex {n}." for n in range(4)]),
         "the same rule is written"),
        ("HelloLogic", "wrong class name in the reply", lambda f: f.update(class_name="Logic"), "class_name must be"),
        ("HelloWindow", "window that is not a Form", lambda f: f.update(base_type=""), "base_type must be"),
        ("HelloWindow", "a timeline step produced by no handler",
         lambda f: f["handlers"][1].update(timeline_steps=["3-11"]), "produced by no handler"),
        ("HelloWindow", "a timeline step produced by two handlers",
         lambda f: f["handlers"][0].update(timeline_steps=[1, 2, 3]), "AND handler"),
        ("HelloWindow", "a step number that does not exist",
         lambda f: f["handlers"][1].update(timeline_steps=["3-13"]), "does not exist"),
        ("HelloWindow", "steps that are not numbers",
         lambda f: f["handlers"][1].update(timeline_steps=["three to twelve"]), "not a timeline step number"),
        ("HelloWindow", "handler without a trigger", lambda f: f["handlers"][0].update(trigger=""), "say what triggers it"),
        ("HelloWindow", "handler without actions", lambda f: f["handlers"][1].update(actions=[]), "list what the class does"),
        ("HelloWindow", "handler without timeline steps", lambda f: f["handlers"][1].update(timeline_steps=[]),
         "give the timeline steps"),
        ("HelloWindow", "console lines not written by the actions",
         lambda f: f["handlers"][1].update(actions=["If logic.IsFinished(linesShown) call Close().",
                                                    "Otherwise add a Label with logic.GetLineText(linesShown)."]),
         "say in the actions how each line is written"),
        ("HelloWindow", "action that names nothing",
         lambda f: f["handlers"][1]["actions"].append("the window is ready."), "names no member, value or class"),
        ("HelloWindow", "the OLD style: one handler per timer tick is refused as repetition",
         lambda f: f.update(handlers=unrolled_handlers()), "same rule with different numbers"),
        ("HelloWindow", "one handler listing every tick as its own action is refused",
         lambda f: f["handlers"][1].update(actions=TICK_ACTIONS[:1] + [
             f"On tick {n}: add a Label with logic.GetLineText({n}) at y {10 + 25 * n}." for n in range(1, 10)]),
         "the same action is written"),
        ("HelloWindow", "uses a class that is not a dependency",
         lambda f: f["uses"].append({"class": "Program", "members": ["Main"]}), "not one of its dependencies"),
        ("HelloWindow", "uses a member the outline does not have",
         lambda f: f["uses"][0]["members"].append("ShouldStop"), "no such member in the approved outline"),
        ("HelloWindow", "dependency not listed under uses", lambda f: f.update(uses=[]), "list it under uses"),
        ("HelloWindow", "window with tests", lambda f: f.update(test_cases=copy.deepcopy(LOGIC_TESTS)), "not testable"),
        ("HelloWindow", "constructor that starts the timer (the Flash Lite flaw of 2026-11-26)",
         lambda f: f["members"][0]["rules"].append("Creates a System.Windows.Forms.Timer with Interval 1000 and starts it."),
         "starts the timer in the constructor"),
        ("HelloWindow", "prohibition against itself",
         lambda f: f["extra_prohibitions"].append("Do not rewrite HelloWindow."), "not to write itself"),
        ("HelloWindow", "public 'private state'",
         lambda f: f["private_state"].append({"declaration": "public int Count", "meaning": "lines"}), "must start with 'private'"),
        ("Program", "entry point that does not Application.Run the window",
         lambda f: f["members"][0].update(rules=["Has the [STAThread] attribute.", "Calls HelloWindow.ShowWindow()."]),
         "Application.Run(new HelloWindow"),
    ]
    for name, title, change, expect in cases:
        probs = problems_of(name, change)
        check(f"{name}: {title}", has(probs, expect), probs)

    loose = problems_of("Program", lambda f: f["members"][0].update(rules=[
        "Has the [STAThread] attribute.", "Calls ApplicationConfiguration.Initialize().",
        "Creates logic = new HelloLogic() and passes a new HelloWindow(logic) to Application.Run."]))
    check("entry point worded differently (Application.Run ... HelloWindow in one rule) is accepted", loose == [], loose)

    # =========================================================== 3. the prompt layout
    print("3. the prompt Pinky gets (fixed layout, conductor-owned fields)")
    win = wo_of("HelloWindow")
    text = WO.render_prompt(win)
    check("prompt starts with the type, namespace and file",
          text.startswith("Write the class HelloWindow in namespace HelloWindowApp, file HelloWindow.cs."))
    check("prompt has the fixed headings in order",
          [h for h in ("PUBLIC MEMBERS", "RULES PER MEMBER", "PRIVATE STATE", "HANDLERS", "EXPECTED RESULT", "USES",
                       "DO NOT") if h in text] == ["PUBLIC MEMBERS", "RULES PER MEMBER", "PRIVATE STATE", "HANDLERS",
                                                    "EXPECTED RESULT", "USES", "DO NOT"]
          and text.index("PUBLIC MEMBERS") < text.index("RULES PER MEMBER") < text.index("HANDLERS")
          < text.index("EXPECTED RESULT") < text.index("USES") < text.index("DO NOT"), text)
    check("handlers shown with their timeline steps as ranges",
          "1. The window is first shown (its Shown event) (timeline steps 1-2):" in text
          and "2. Each tick of the timer (timeline steps 3-12):" in text, text)
    exp = text[text.index("EXPECTED RESULT"):text.index("USES")]
    check("EXPECTED RESULT = the whole timeline once: 12 steps, times and console lines in order",
          all(f"  {line}\n" in exp for line in LOG) and exp.index("WINDOW OPENED") < exp.index("LINE 1 shown")
          < exp.index("LINE 10 shown") < exp.index("WINDOW CLOSED") and " 10 s" in exp and "do not hard-code" in exp, exp)
    check("the timeline is NOT spelled out as instructions per step any more",
          exp.count(" s  ") == 12 and "Write this exact console line" not in text
          and text.count("logic.GetLineText(") == 2, text.count("logic.GetLineText("))
    f = window_form()
    f["expected_timeline"] = [{"step": 1, "time": "5 s", "what_happens": "x", "console_log": "SOMETHING ELSE"}]
    wo = WO.assemble(f, CLS["HelloWindow"], OUTLINE)
    check("Gemini cannot change the expected result (the conductor copies the timeline)",
          wo["expected_timeline"][0]["time"] == "0 s" and wo["expected_timeline"][0]["console_log"] == "WINDOW OPENED")
    check("classes that do not carry the timeline get no EXPECTED RESULT block",
          "EXPECTED RESULT" not in WO.render_prompt(wo_of("HelloLogic")))
    check("standard prohibitions always present (no Main, no ReadLine, no extra members, do not redefine HelloLogic)",
          "No Main method and no top-level statements." in text and "Console.ReadLine" in text
          and "No public members other than" in text and "Do not write or redefine HelloLogic" in text)
    check("Gemini's extra prohibition added", "No Thread.Sleep" in text)
    check("base type stated", "It inherits System.Windows.Forms.Form." in text)
    prog = wo_of("Program")
    check("entry point: expected console lines copied from the timeline", prog["expected_output_lines"] == LOG)
    check("entry point: its own standard prohibition (only Main here)", "exactly one Main here" in WO.render_prompt(prog))
    check("connection points are NOT in the prompt text (they travel separately)",
          "public string GetLineText(int lineIndex)" not in text)
    md = WO.work_order_markdown(2, win, "matches", "gemini-x")
    check("readable .md shows the exact prompt and the plan's connection points",
          text in md and "public string GetLineText(int lineIndex)" in md and "replaced by the real code" in md)
    check("HelloWindow's prompt is short now (under 4,000 characters incl. the milestone 9 window rules and "
          "CONTROLS; the per-step version was 5,204)", len(text) < 4000, len(text))
    check("winforms window prompt carries the timer rules (start on Shown; Timer written in full)",
          all(r in text for r in WO.CSharpPack.WINFORMS_WINDOW_RULES))
    check("the logic class gets no winforms rules",
          not any(r in WO.render_prompt(wo_of("HelloLogic")) for r in WO.CSharpPack.WINFORMS_WINDOW_RULES))
    print(f"      (HelloWindow prompt: {len(text)} characters)")
    old_wo = dict(win, form_version=1)
    check("a work order of form version 1 is refused (OLD_FORM: ingest again)",
          _raises(lambda: WO.render_prompt(old_wo), "form version 1"))

    # =========================================================== 4. the database
    print("4. the database keeps the work order")
    old = TMP / "old_layout.db"
    with contextlib.closing(sqlite3.connect(old)) as c, c:            # a database file from before 2.1.0 (no work_order_json column)
        c.execute("CREATE TABLE pipeline_queue (step_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,"
                  " step_order INTEGER NOT NULL, step_name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'PENDING',"
                  " spec_prompt TEXT NOT NULL)")
    with contextlib.redirect_stdout(io.StringIO()):
        DatabaseManager(db_path=old)
    with contextlib.closing(sqlite3.connect(old)) as c, c:
        cols = {r[1] for r in c.execute("PRAGMA table_info(pipeline_queue)")}
    check("an older database file gets the work_order_json column automatically", "work_order_json" in cols, cols)
    with contextlib.redirect_stdout(io.StringIO()):
        db = DatabaseManager()
    logic_wo = wo_of("HelloLogic")
    window_wo = wo_of("HelloWindow")
    pid = db.create_project("wo_test", str(cfg.PROJECTS_DIR / "wo_test"))
    ids = db.enqueue_pipeline_steps(pid, [
        {"step_order": 1, "step_name": "HelloLogic", "spec_prompt": WO.render_prompt(logic_wo), "class_name": "HelloLogic",
         "namespace": "HelloWindowApp", "filename": "HelloLogic.cs", "unit_type": "CLASS",
         "test_cases": logic_wo["test_cases"], "work_order": logic_wo},
        {"step_order": 2, "step_name": "HelloWindow", "spec_prompt": WO.render_prompt(window_wo),
         "class_name": "HelloWindow", "namespace": "HelloWindowApp", "filename": "HelloWindow.cs", "unit_type": "CLASS",
         "work_order": window_wo},
        {"step_order": 3, "step_name": "Plain", "spec_prompt": "Write the class Plain.", "class_name": "Plain",
         "namespace": "HelloWindowApp", "filename": "Plain.cs", "unit_type": "CLASS"},
    ])
    db.set_step_prerequisites(ids[1], [ids[0]])
    steps = db.get_project_steps(pid)
    check("work order stored and read back unchanged", steps[0]["work_order"] == logic_wo
          and steps[1]["work_order"] == window_wo)
    check("a step without a work order reads back an empty one", steps[2]["work_order"] == {})
    try:
        db.enqueue_pipeline_steps(pid, [{"step_order": 9, "step_name": "Bad", "spec_prompt": "x", "work_order": ["no"]}])
        got = False
    except ValueError:
        got = True
    check("a work order that is not an object is refused", got)

    # =========================================================== 5. the run engine
    print("5. the run engine: connection points from committed code")
    eng = RE.RunEngine(db, hosts=["fake"], port=1, advisor=object(),
                       verifier=lambda *a, **k: {"status": "PASSED", "stage": "WINDOWS_BUILD", "message": "stand-in",
                                                 "ms": 1})
    src = cfg.PROJECTS_DIR / "wo_test" / "src"
    src.mkdir(parents=True, exist_ok=True)
    win_step = db.get_step(ids[1])
    check("nothing committed yet: the step cannot be sent (PLAN_MISMATCH, names the missing class)",
          _raises(lambda: eng.context_for(pid, win_step, src), "HelloLogic is not committed yet"))

    (src / "HelloLogic.cs").write_text(LOGIC_CODE, encoding="utf-8")
    cid = db.register_class(pid, "HelloLogic", "HelloWindowApp", "HelloLogic.cs", unit_type="CLASS")
    db.update_class_status(cid, "COMMITTED")
    files, sig_text = eng.context_for(pid, win_step, src)
    check("connection points = the real signatures of HelloLogic (read from the committed file)",
          "public class HelloLogic" in sig_text and "public string GetLineText(int lineIndex)" in sig_text
          and "public bool IsFinished(int linesShown)" in sig_text and "public HelloLogic()" in sig_text, sig_text)
    check("the committed file is still sent as context", [f["filename"] for f in files] == ["HelloLogic.cs"])
    check("the prompt sent is the work order's fixed layout", eng.prompt_for(win_step) == WO.render_prompt(window_wo))

    (src / "HelloLogic.cs").write_text(LOGIC_CODE_NO_ISFINISHED, encoding="utf-8")
    check("committed HelloLogic without IsFinished: PLAN_MISMATCH naming IsFinished",
          _raises(lambda: eng.context_for(pid, win_step, src), "IsFinished"))
    (src / "HelloLogic.cs").write_text(LOGIC_CODE, encoding="utf-8")

    plain = db.get_step(ids[2])
    files, sig_text = eng.context_for(pid, plain, src)
    check("step without a work order: names only, stored prompt (as before 1.2.0)",
          sig_text.startswith("class HelloWindowApp.HelloLogic") and eng.prompt_for(plain) == "Write the class Plain.",
          sig_text)

    print("5b. a full step through the engine (stand-in Pinky and Windows)")
    sent = []

    def fake_post(host, port, payload, timeout, code=WINDOW_CODE):
        sent.append(payload)
        return {"status": "SUCCESS", "code": code, "stage_reached": "BUILD", "tests_run": False,
                "timings_ms": {}, "model_name": "fake", "worker_version": "FAKE"}
    eng.find = lambda hosts, port, timeout: ("fake", "")
    eng.post = fake_post
    with db.get_connection() as c:
        c.execute("UPDATE pipeline_queue SET status = 'COMPLETED' WHERE step_id = ?;", (ids[0],))
    with contextlib.redirect_stdout(io.StringIO()) as out:
        result = eng.run_one_step(pid)
    check("HelloWindow committed: DONE", result == RE.STEP_DONE, out.getvalue()[-600:])
    check("Pinky received the work-order prompt and the connection points",
          sent and sent[0]["prompt"] == WO.render_prompt(window_wo)
          and "public bool IsFinished(int linesShown)" in sent[0]["dependency_signatures"])
    att = db.get_attempts(ids[1])
    check("Pinky received the model's complete texts from the conductor (system rules incl. rule 8; the "
          "work-order prompt inside the user text)",
          sent and "You are pinky-coder" in sent[0].get("system_text", "")
          and "Carry out EVERY instruction" in sent[0].get("system_text", "")
          and WO.render_prompt(window_wo) in sent[0].get("user_text", "")
          and sent[0]["user_text"].startswith("## TYPE TO WRITE"))
    check("the text stored with the try is exactly what the model received", att and att[-1].get("prompt_text")
          == WO.model_texts_record(sent[0]), list(att[-1].keys()) if att else att)

    # a member missing in Pinky's code = RULE_CHECK failure (counted)
    with db.get_connection() as c:
        c.execute("DELETE FROM classes WHERE class_name = 'HelloWindow';")
        c.execute("UPDATE pipeline_queue SET status = 'PENDING' WHERE step_id = ?;", (ids[1],))
    (src / "HelloWindow.cs").unlink(missing_ok=True)
    bad_code = WINDOW_CODE.replace("public HelloWindow(HelloLogic logic)", "public HelloWindow()")
    eng.post = lambda h, p, payload, t: fake_post(h, p, payload, t, code=bad_code)
    sent.clear()
    with contextlib.redirect_stdout(io.StringIO()) as out:
        RE_one = _one_try(eng, pid)
    att = [a for a in db.get_attempts(ids[1]) if a.get("status") == "FAILED"]
    last = att[-1] if att else {}
    check("code without the listed constructor HelloWindow(HelloLogic): FAILED at RULE_CHECK, counted",
          last.get("status") == "FAILED" and "RULE_CHECK" in (last.get("failure_summary") or "")
          and "public HelloWindow(HelloLogic logic)" in (last.get("failure_summary") or ""),
          (last.get("status"), last.get("failure_summary")))

    # PLAN_MISMATCH stop: nothing sent, nothing counted
    with db.get_connection() as c:
        c.execute("UPDATE pipeline_queue SET status = 'PENDING' WHERE step_id = ?;", (ids[1],))
    (src / "HelloLogic.cs").write_text(LOGIC_CODE_NO_ISFINISHED, encoding="utf-8")
    before = db.count_code_attempts(ids[1])
    n_sent = len(sent)
    with contextlib.redirect_stdout(io.StringIO()) as out:
        result = eng.run_one_step(pid)
    check("plan and committed code disagree: STOPPED, nothing sent to Pinky, nothing counted, step PENDING",
          result == RE.STEP_STOPPED and len(sent) == n_sent and db.count_code_attempts(ids[1]) == before
          and db.get_step(ids[1])["status"] == "PENDING" and "PLAN_MISMATCH" in out.getvalue(), out.getvalue()[-400:])

    # form version 1 in the database: refused before anything is sent, nothing counted
    (src / "HelloLogic.cs").write_text(LOGIC_CODE, encoding="utf-8")
    with db.get_connection() as c:
        c.execute("UPDATE pipeline_queue SET status = 'PENDING', work_order_json = ? WHERE step_id = ?;",
                  (json.dumps(dict(window_wo, form_version=1)), ids[1]))
    before = db.count_code_attempts(ids[1])
    n_sent = len(sent)
    with contextlib.redirect_stdout(io.StringIO()) as out:
        result = eng.run_one_step(pid)
    check("an old (form version 1) work order: STOPPED with OLD_FORM, nothing sent, nothing counted",
          result == RE.STEP_STOPPED and len(sent) == n_sent and db.count_code_attempts(ids[1]) == before
          and "form version 1" in out.getvalue(), out.getvalue()[-400:])

    # =========================================================== 6. ingestion pieces
    print("6. ingestion")
    check("instructions to Gemini describe the form and the reader who knows nothing else",
          "WORK ORDER" in IN.WORK_ORDER_SYSTEM and "knows NOTHING else" in IN.WORK_ORDER_SYSTEM
          and "HOW YOUR PLAN IS USED" in IN.WORK_ORDER_SYSTEM and "<<TEST_FORMAT>>" in IN.WORK_ORDER_SYSTEM)
    check("your approved outline still passes the outline checks (so --reuse-outline works)",
          IN.check_outline(OUTLINE) == [], IN.check_outline(OUTLINE))
    o = copy.deepcopy(OUTLINE)
    o["classes"][2]["public_members"] = []
    check("outline whose entry point does not list Main is refused", has(IN.check_outline(o), "must list its Main"))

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


def _raises(fn, text):
    try:
        fn()
        return False
    except Exception as e:
        return text in str(e)


def _one_try(eng, pid):
    """Run the step but stop after the first counted try (the engine would continue with try 2)."""
    calls = {"n": 0}
    real_post = eng.post

    def once(h, p, payload, t):
        calls["n"] += 1
        if calls["n"] > 1:
            return {"status": "INFRA_ERROR", "error_kind": "WORKER_BUSY", "message": "stop here"}
        return real_post(h, p, payload, t)
    eng.post = once
    try:
        return eng.run_one_step(pid)
    finally:
        eng.post = real_post


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_work_order", main))

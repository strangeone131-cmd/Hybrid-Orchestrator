r"""work_order.py - ZenBook Conductor: the WORK ORDER for one class (the form, its checks, Pinky's prompt).

VERSION 1.5.2  (harness -> orchestrator, CR 48; 1.5.1 help text for the new folder layout, CR 22; split into parts; 1.4.4 milestone 9: controls, clock and Enter rules; 1.3.0 model texts here)

The idea (the user's term "work order")
  Pinky is the digger. It gets an explicit work order and needs neither the purpose, nor the design document,
  nor the outline. The order maker (Gemini + the conductor) knows the purpose. Gemini's job is to FILL IN A FORM
  completely; code checks that the form is complete; the conductor turns the form into Pinky's prompt in one
  fixed layout. Pinky never receives anything else.

Who fills what
  | Field                                   | Filled by                                  | Checked by code                    |
  |-----------------------------------------|--------------------------------------------|------------------------------------|
  | language, class name, unit type,        | the conductor, copied from the APPROVED    | -                                  |
  | namespace, file, role                   | outline (never rewritten by Gemini)        |                                    |
  | members: exact signatures               | Gemini                                     | must equal the approved outline's  |
  |                                         |                                            | public members (locked); syntax    |
  | members: rules, edge cases              | Gemini                                     | every member has rules; every      |
  |   (edge case = INPUT + EXACT RESULT)    |                                            | method with parameters has edge    |
  |                                         |                                            | cases; both parts filled; no vague |
  |                                         |                                            | phrases                            |
  | base type (e.g. a window's Form)        | Gemini                                     | winforms window must inherit Form  |
  | private state                           | Gemini (optional)                          | declaration + meaning; not public  |
  | handlers (trigger, the timeline steps   | Gemini: ONE entry per trigger, written the | every timeline step produced by    |
  |   it produces, actions)                 | way a programmer writes it ("on each timer | exactly one handler; only in the   |
  |                                         | tick: ..."); a repeated behaviour is one   | event owner; console lines written |
  |                                         | rule, never one entry per repetition       | by the actions; no repetition      |
  | expected result (timeline: times and    | the CONDUCTOR, copied from the approved    | -                                  |
  |   console lines)                        | timeline; shown to Pinky as the TARGET,    |                                    |
  |                                         | never as instructions to copy              |                                    |
  | uses (classes and member names called)  | Gemini                                     | only dependencies from the outline;|
  |                                         |                                            | only members those classes have    |
  | CONNECTION POINTS (exact signatures of  | the CONDUCTOR, at run time, read from the  | every used member must exist in    |
  | the used classes)                       | code that already passed and was committed | the committed code                 |
  | prohibitions                            | standard list from the language pack +     | standard list always present       |
  |                                         | Gemini's additions                         |                                    |
  | test cases                              | Gemini                                     | every method tested; methods only; |
  |                                         |                                            | the test file must generate        |
  | expected console lines (entry point)    | the CONDUCTOR, copied from the timeline    | -                                  |

  The event owner (the one class that carries the timeline) is decided by the conductor: the window class if
  the program has one, otherwise the entry point.

Limit (said plainly): the form forces COMPLETENESS, not CORRECTNESS. Gemini can fill every field with a wrong
rule. The review call against the timeline, the tests and the user's approval of the outline + timeline stay.

Languages (language packs)
  The form, the vague-phrase checks and the prompt layout are the same for every language. Everything that
  depends on the programming language sits in one LANGUAGE PACK (class CSharpPack below): signature syntax,
  reading public members from finished code, the standard prohibitions, the test file. Only C# exists now.
  A step in another language stops with NO_LANGUAGE_PACK instead of being half-processed. Adding Python later
  means adding a PythonPack and registering it in PACKS; the form does not change.

Rules, not unrolled steps (the user's principle, 2026-11-26)
  The work order describes RULES the way a coder thinks ("when the window is first shown ...", "on each timer
  tick: if finished, close; otherwise show the next line"). The timeline is a TEST, not an instruction: it is
  shown to Pinky once as the expected result, Gemini's review walks the handlers against it, and in milestone 8
  the real program's console output must equal it. A code check refuses repetition (the same rule written again
  with only the numbers changed), because a repeated behaviour must be ONE rule (a loop / a handler).

Vague phrases (layers 1-5 of the agreed design)
  1. the form demands concrete values (an edge case is "input -> exact result");
  2. Gemini is told the reader knows nothing else;
  3. code detection: VAGUE_PHRASES below + every rule must name a member, a value or a known name;
  4. the review call in ingest.py;
  5. learning: when Pinky fails because of vague wording, add the phrase to VAGUE_PHRASES (and note it in the
     CHANGELOG).

Command line (from C:\AI\Orchestrator\code):
    python work_order.py            self-check of the C# signature reader and the form checks (no Gemini)

WHERE THINGS ARE (1.5.0)
  work_order.py          this file: assemble() (Gemini's form + the conductor's fields = the work order),
                         work_order_markdown() (the readable NN_Class.md) and the self-check. It still offers every
                         name the other files and the checks use (import work_order as WO; WO.render_prompt ...).
  orders/basics.py       settings of the form (FORM_VERSION, limits, VAGUE_PHRASES), WorkOrderError, text helpers
  orders/outline.py      reading the approved outline (event_owner, timeline_log_lines, outline_class)
  orders/prompt.py       render_prompt: Pinky's prompt in its fixed layout
  orders/checks.py       check_work_order (stops), warnings_for (warnings), controls_problems
  orders/connections.py  connection points from committed code, plan signatures, missing members
  packs/csharp.py        the C# LANGUAGE PACK (CSharpPack and its C# text readers)
  packs/__init__.py      PACKS, get_pack, add_model_texts, model_texts_record (another language = another pack file)

CHANGELOG
---------
1.5.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.5.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.5.0  2026-11-28  SPLIT INTO PARTS (user's request; same method as run_engine 1.7.0): the code of 1.4.4 was cut by its
                   exact line ranges and moved WORD FOR WORD into orders\ and packs\ (see WHERE THINGS ARE). NO
                   BEHAVIOUR CHANGE. Proof: all 41 functions/classes/settings appear unchanged in exactly one file;
                   every function finds every outside name it uses; every earlier check passes UNCHANGED (84 / 72 /
                   29 / 94 / 30 / 54 / 66 / 82, self-check 33); tonight's three real alphabet_adder work orders give
                   IDENTICAL prompts, checks, warnings, .md files, model texts and plan signatures from 1.4.4 and 1.5.0.
1.4.4  2026-11-28  a dependency (from the outline) that the class calls nothing of is a WARNING, not a stop: Program
                   only starts the window, the window creates the logic class (ingest stopped 01:53 on "uses
                   'AlphabetLogic': list the member names it calls"). Pinky's prompt says "not called directly".
1.4.3  2026-11-28  user's decision 01:46, after the window work order was refused twice for its length (6,968 with one
                   action at 502; Gemini's "correction" 7,069): the length of one rule/action and of the whole prompt
                   are WARNINGS (warnings_for: shown on screen and in the .md), not stops - they are wording checks.
                   The real size stop is Pinky's own check of the complete request (R1.3.1-m9). Pinky's prompt no
                   longer lists a control twice: a field that is a listed control appears only under CONTROLS AND
                   POSITIONS, with its declaration (saves about 600 characters on the alphabet window).
1.4.2  2026-11-28  limits from real measurements (user's decision 01:38): a work order's prompt up to 7,000 characters
                   (was 6,000) and one rule/action up to 500 (was 400). Tonight's alphabet window, with its timing moved
                   to the logic, still needs about 6,460: what is left is real window work (showing, the typing flow).
                   Pinky R1.3.1-m9 estimates 3.0 characters per token (was 2.5; measured 4.1), so a retry with the
                   previous code still fits. Standard DO NOT line: "(the program never reads from the console)" instead
                   of "(nobody types anything)" - in a window program the user does type, into the window.
1.4.1  2026-11-28  the three new window rules written short (636 -> about 260 characters; they repeated what the
                   CONTROLS section and the form already say). The prompt limit stays 6,000: a window that needs more
                   is doing too much (user's decision 01:27; ingest 1.3.2 moves timing decisions into logic classes).
1.4.0  2026-11-28  milestone 9, part 2 (the user's decisions):
                   * FORM VERSION 3: new field "controls" (window class of a winforms program only): every control
                     with name (the private field's name, or name[n] for controls created while running), type,
                     position ("x = 10, y = 80", n allowed for name[n]), size ("AutoSize" or "200 x 23") and starting
                     text. Structure checks (controls_problems): known type, x and y with numbers, a size, every
                     control field listed and every listed control a field of the same type; a window with a timer
                     must also declare a Stopwatch (the clock rule). Pinky's prompt gets the section CONTROLS AND
                     POSITIONS. Work orders of form version 2 stop with OLD_FORM: re-ingest (--replace --reuse-outline).
                   * Three more winforms window rules in the C# pack: every control exactly at its position and size;
                     the CLOCK RULE (a Stopwatch started on Shown; the timer, Interval 50, only looks at the clock and
                     does everything that is due, also once right away in the Shown handler; never count ticks);
                     Enter in a TextBox sets e.SuppressKeyPress = true and e.Handled = true (no beep).
1.3.0  2026-11-28  milestone 9, the user's principle: Pinky is a tool and has NO instructions of its own; the conductor
                   is the controller. The model's standing instructions ("You are pinky-coder ...", rules 1-7) and the
                   wrapping around the prompt (TYPE TO WRITE, SPECIFICATION, EXISTING TYPES, YOUR PREVIOUS ATTEMPT,
                   ERROR FROM THAT ATTEMPT, ADVICE ...) moved from pinky_engine.py R1.2.1-m8 into the C# pack, word
                   for word: CSharpPack.model_system_text / model_user_text. New rule 8: carry out every instruction
                   of the specification exactly, including positions and sizes; a missed instruction is a failed
                   attempt. add_model_texts(payload) fills 'system_text' and 'user_text' of a request to Pinky
                   (Pinky R1.3.0-m9 refuses a request without them). Another language = another pack with its own
                   texts; Pinky does not change.
1.2.3  2026-11-27  the timer-in-constructor check was too strict: "Subscribes the Shown event of the form to trigger the
                   initial display and start the timer." (correct: the Shown handler starts it) was refused twice and
                   the ingestion stopped (00:23). A rule where the start comes AFTER the word Shown ("the Shown event
                   ... starts the timer") is now accepted; "starts a Timer ... and wires up the Shown event" (the
                   Flash Lite flaw) is still refused.
1.2.2  2026-11-27  third winforms window rule: "Every Label that shows text sets AutoSize = true". The first real
                   hello_window run (00:10) showed only "Hello": Pinky's labels kept the default width (about 100 px),
                   "Hello world" wrapped and its second word was hidden. The console-log check cannot see what is
                   drawn, so this is prevented by a rule.
1.2.1  2026-11-27  clearer correction text for an edge-case RESULT written as bare text (Hello world instead of
                   "Hello world"): the old message "names no member, value or class" did not tell Gemini what to do,
                   so its one correction repeated the mistake and the hello_window ingestion stopped (00:04). The
                   message now says: write a text result in double quotes, e.g. "Hello world". The check itself is
                   unchanged (a bare text stays refused: the reader must see it is an exact string).
1.2.0  2026-11-26  milestone 8, the user's decision (C): two WINFORMS rules in the C# language pack (they are about
                   HOW C# window code is written, so they live in the pack, not in the general form):
                   * Pinky's DO NOT list for the window class of a winforms program gets: "Do not start the timer in
                     the constructor: start it when the window is first shown (its Shown event)" and "Write
                     System.Windows.Forms.Timer in full" (the short name Timer is ambiguous with System.Threading.Timer
                     under the default usings; a compile error the 14B model would otherwise meet first).
                   * New code check: a rule of the window's constructor that STARTS a timer is refused (it is what Flash
                     Lite wrote on 2026-11-26: "instantiates and starts a Timer ..."; the review had said "matches").
                   * standard_prohibitions() takes the program kind and the class's role.
1.1.0  2026-11-26  HANDLERS instead of one event per timeline step (form version 2). In 1.0.0 the form demanded one
                   entry per timeline step, so the same timer tick was spelled out 9 times (HelloWindow's prompt was
                   5,204 characters for a simple class) - a design error in the form, not in the models: the
                   timeline was used as an instruction instead of a test. Now:
                   * Gemini gives one handler per trigger, with the timeline steps it produces ("3-12") and its
                     actions; every timeline step is produced by exactly one handler.
                   * The actions themselves write the console lines (the conductor no longer adds them per event).
                   * Pinky's prompt shows the timeline ONCE as "EXPECTED RESULT" (time + console line), the target
                     the rules must produce.
                   * New code check: repetition - the same rule / action / handler written again with only the
                     numbers changed is refused ("state it once as a general rule").
                   * Work orders of form version 1 are refused at run time (OLD_FORM): ingest again.
1.0.0  2026-11-26  new.
                   * Logging: every run is also written to logs\<script>_<date_time>.log and logs\run_history.log (run_log.py).
"""

import re
import sys
import json
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

# (1.5.0) the parts of the work order; every name is still offered here, so other files and the checks see no change
from orders.basics import FORM_VERSION, DEFAULT_LANGUAGE, MIN_TESTS_TESTABLE, MAX_RULE_CHARS, MAX_PROMPT_CHARS, REPEAT_LIMIT, VAGUE_PHRASES, _IDENT, WorkOrderError, _norm_space, parse_steps, steps_text, _shape, repeated_texts, vague_phrases_in, _field_type_and_name  # noqa: F401,E501
from packs.csharp import _strip_comments_and_strings, _skip_block, _drop_attributes, _cut_after_params, CSharpPack  # noqa: F401,E501
from packs import PACKS, get_pack, add_model_texts, model_texts_record  # noqa: F401,E501
from orders.outline import event_owner, timeline_log_lines, outline_class  # noqa: F401,E501
from orders.prompt import render_prompt  # noqa: F401,E501
from orders.checks import _known_names, _is_concrete, check_work_order, warnings_for, controls_problems  # noqa: F401,E501
from orders.connections import connection_points, plan_connection_points, missing_members  # noqa: F401,E501


WORK_ORDER_VERSION = "1.5.2"

def assemble(form: Any, cls: Dict[str, Any], outline: Dict[str, Any],
             language: Optional[str] = None) -> Dict[str, Any]:
    """Gemini's form + the conductor's fields = the complete work order. Never raises on bad content:
    the content is judged by check_work_order()."""
    pack = get_pack(language)
    form = form if isinstance(form, dict) else {}
    name = str(cls["class_name"])
    unit_type = str(cls.get("unit_type", "CLASS")).upper()
    timeline = [t for t in outline.get("timeline", []) if isinstance(t, dict)]
    is_owner = event_owner(outline) == name

    handlers = []
    for h in form.get("handlers") if isinstance(form.get("handlers"), list) else []:
        if not isinstance(h, dict):
            handlers.append({"trigger": "", "timeline_steps": [], "actions": [], "_step_problems": ["not an object"]})
            continue
        steps, step_problems = parse_steps(h.get("timeline_steps"))
        actions = h.get("actions")
        handlers.append({"trigger": str(h.get("trigger", "")).strip(),
                         "timeline_steps": steps,
                         "actions": [str(a).strip() for a in actions] if isinstance(actions, list) else [],
                         "_step_problems": step_problems})
    # the expected result (the timeline), copied by the conductor; shown to the event owner only
    expected = [{"step": n, "time": str(t.get("time", "")).strip(), "what_happens": str(t.get("what_happens", "")).strip(),
                 "console_log": str(t.get("console_log", "")).strip()}
                for n, t in enumerate(timeline, start=1)] if is_owner else []

    uses = []
    for u in form.get("uses") if isinstance(form.get("uses"), list) else []:
        if isinstance(u, dict):
            mem = u.get("members")
            uses.append({"class": str(u.get("class", "")).strip(),
                         "members": [str(x).strip() for x in mem] if isinstance(mem, list) else []})
    used_names = [u["class"] for u in uses if u["class"]]
    plan_signatures = {}
    for d in used_names:
        oc = outline_class(outline, d)
        if oc:
            plan_signatures[d] = [str(m) for m in (oc.get("public_members") or [])]

    members = []
    for m in form.get("members") if isinstance(form.get("members"), list) else []:
        if not isinstance(m, dict):
            members.append({"signature": "", "rules": [], "edge_cases": []})
            continue
        rules = m.get("rules")
        edges = m.get("edge_cases")
        members.append({
            "signature": _norm_space(m.get("signature", "")),
            "rules": [str(r).strip() for r in rules] if isinstance(rules, list) else [],
            "edge_cases": [{"input": str(e.get("input", "")).strip(), "result": str(e.get("result", "")).strip()}
                           if isinstance(e, dict) else {"input": "", "result": ""}
                           for e in (edges if isinstance(edges, list) else [])],
        })

    state = []
    for s in form.get("private_state") if isinstance(form.get("private_state"), list) else []:
        if isinstance(s, dict):
            state.append({"declaration": _norm_space(s.get("declaration", "")),
                          "meaning": str(s.get("meaning", "")).strip()})
        else:
            state.append({"declaration": _norm_space(s), "meaning": ""})

    controls = []
    for c in form.get("controls") if isinstance(form.get("controls"), list) else []:
        if isinstance(c, dict):
            controls.append({k: _norm_space(str(c.get(k, "") if c.get(k) is not None else ""))
                             for k in ("name", "type", "position", "size", "text")})

    extra = form.get("extra_prohibitions")
    tests = form.get("test_cases")
    return {
        "form_version": FORM_VERSION,
        "language": pack.name,
        "class_name": name,
        "unit_type": unit_type,
        "namespace": str(outline.get("namespace", "")),
        "filename": f"{name}{pack.file_extension}",
        "role": str(cls.get("role", "")).lower(),
        "app_kind": str(outline.get("app_kind", "")).lower(),
        "testable": bool(cls.get("testable")),
        "depends_on": [str(d) for d in (cls.get("depends_on") or [])],
        "outline_members": [str(m) for m in (cls.get("public_members") or [])],
        "event_owner": is_owner,
        "_form_class_name": str(form.get("class_name", "")).strip(),
        "base_type": _norm_space(form.get("base_type", "")),
        "members": members,
        "private_state": state,
        "controls": controls,
        "handlers": handlers,
        "expected_timeline": expected,
        "uses": uses,
        "plan_signatures": plan_signatures,
        "standard_prohibitions": pack.standard_prohibitions(unit_type, name, used_names,
                                                            str(outline.get("app_kind", "")), str(cls.get("role", ""))),
        "extra_prohibitions": [str(x).strip() for x in extra] if isinstance(extra, list) else [],
        "test_cases": tests if isinstance(tests, list) else [],
        "expected_output_lines": timeline_log_lines(outline) if unit_type == "ENTRY_POINT" else [],
    }

def work_order_markdown(n: int, wo: Dict[str, Any], review: str, model: str) -> str:
    """The readable file NN_Class.md: summary + the exact prompt + the connection points from the plan + tests."""
    lines = [f"# {n:02d}. {wo['class_name']}  (work order, form version {wo['form_version']})", "",
             f"- Language: {wo['language']}   Unit type: {wo['unit_type']}   Role: {wo['role']}   "
             f"Namespace: `{wo['namespace']}`   File: {wo['filename']}",
             f"- Depends on: {', '.join(wo['depends_on']) or 'none'}   "
             f"Carries the timeline: {'yes' if wo['event_owner'] else 'no'}",
             f"- Review against the approved outline/timeline: {review}",
             f"- Form filled by: {model}", ""]
    warn = warnings_for(wo)
    if warn:
        lines += ["## Warnings (did not stop the ingestion)", ""] + [f"- {x}" for x in warn] + [""]
    lines += ["## Prompt for Pinky (exactly this text)", "", "```", render_prompt(wo), "```", ""]
    plan = plan_connection_points(wo)
    if plan:
        lines += ["## Connection points (EXISTING TYPES YOU MAY USE)", "",
                  "At run time the conductor reads these from the committed code; shown here from the approved "
                  "outline.", "", "```", plan, "```", ""]
    if wo["test_cases"]:
        lines += [f"## Test cases ({len(wo['test_cases'])}) - turned into an xUnit file by the conductor; "
                  "Pinky's model never sees them", "", "```json", json.dumps(wo["test_cases"], indent=1), "```", ""]
    if wo["expected_output_lines"]:
        lines += ["## Expected console output (copied from the approved timeline; compared with the real run in "
                  "milestone 8)", "", "```"] + wo["expected_output_lines"] + ["```", ""]
    return "\n".join(lines)

def _selftest() -> int:
    ok = bad = 0

    def check(label: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL  {label}")

    pack = get_pack("csharp")
    code = '''using System;
namespace HelloWindowApp
{
    /// <summary>logic</summary>
    public class HelloLogic
    {
        private readonly int _target = 10;   // not public
        public const string Greeting = "Hello { world";
        public int TargetLineCount { get; } = 10;
        public int Counter { get; private set; }
        public string Name => "x";
        public HelloLogic() { }
        public HelloLogic(int target) : this() { _target = target; }
        public string GetLineText(int lineIndex) { if (lineIndex < 0) { return "}"; } return "Hello world"; }
        public string GetLineLogText(int lineNumber) => $"LINE {lineNumber} shown";
        [Obsolete("x")] public bool IsFinished(int linesShown) { return linesShown >= _target; }
        private void Helper() { }
        internal void Inside() { }
        public static List<int> Make<T>(T a, int b = 3) where T : class { return new List<int>(); }
        public event EventHandler? Changed;
    }
}'''
    header, members = pack.extract_public_members(code, "HelloLogic")
    check("header read", header == "public class HelloLogic")
    want = ["public const string Greeting", "public int TargetLineCount { get; }", "public int Counter { get; }",
            "public string Name { get; }", "public HelloLogic()", "public HelloLogic(int target)",
            "public string GetLineText(int lineIndex)", "public string GetLineLogText(int lineNumber)",
            "public bool IsFinished(int linesShown)", "public static List<int> Make<T>(T a, int b = 3)",
            "public event EventHandler? Changed"]
    check(f"public members read exactly (got {members})", members == want)
    win = '''namespace HelloWindowApp {
  public class HelloWindow : System.Windows.Forms.Form {
    private readonly HelloLogic _logic; private int _shown;
    public HelloWindow(HelloLogic logic) : base() { _logic = logic ?? throw new ArgumentNullException(nameof(logic)); Shown += (s, e) => { Console.WriteLine("WINDOW OPENED"); }; }
    protected override void OnLoad(EventArgs e) { base.OnLoad(e); }
  } }'''
    header, members = pack.extract_public_members(win, "HelloWindow")
    check("window header keeps base type", header == "public class HelloWindow : System.Windows.Forms.Form")
    check(f"window members read (got {members})", members == ["public HelloWindow(HelloLogic logic)"])
    try:
        pack.extract_public_members("public class Other {}", "HelloLogic")
        check("missing type raises", False)
    except WorkOrderError as e:
        check("missing type raises SIGNATURES_UNREADABLE", e.kind == "SIGNATURES_UNREADABLE")

    check("kind method", pack.member_kind("public bool IsFinished(int n)", "X") == "method")
    check("kind constructor", pack.member_kind("public X(int n)", "X") == "constructor")
    check("kind property", pack.member_kind("public int N { get; }", "X") == "property")
    check("kind static method", pack.member_kind("public static void Main()", "Program") == "method")
    check("property without accessors refused", bool(pack.signature_problems("public int MaxLines", "X")))
    check("good signature accepted", pack.signature_problems("public string GetLineText(int lineIndex)", "X") == [])
    check("normalize spacing", pack.normalize("public  string GetLineText( int lineIndex );")
          == pack.normalize("public string GetLineText(int lineIndex)"))
    check("vague: etc.", vague_phrases_in("returns lines etc.") == ["etc"])
    check("vague: as needed", "as needed" in vague_phrases_in("Refresh as needed"))
    check("not vague: 'etched'", vague_phrases_in("the etched text") == [])
    check("not vague: plain rule", vague_phrases_in("Returns true when linesShown >= 10.") == [])
    check("steps: list, range text, mixed", parse_steps([3, 4])[0] == [3, 4] and parse_steps(["3-5"])[0] == [3, 4, 5]
          and parse_steps("1-2, 7")[0] == [1, 2, 7] and parse_steps(["x"])[1] != [])
    check("steps shown as ranges", steps_text([1, 2, 3, 5, 7, 8]) == "1-3, 5, 7-8")
    check("repetition: 3 texts differing only in numbers are found",
          repeated_texts(["show line 1 at y 10", "show line 2 at y 35", "show line 3 at y 60"]) == ["show line # at y #"])
    check("repetition: two different rules are not", repeated_texts(["Returns 10.", "Throws when x < 0."]) == [])
    try:
        get_pack("python")
        check("unknown language refused", False)
    except WorkOrderError as e:
        check("unknown language -> NO_LANGUAGE_PACK", e.kind == "NO_LANGUAGE_PACK")
    # winforms pack rules (1.2.0)
    check("timer started in the constructor is found",
          pack.constructor_starts_timer("Instantiates and starts a Timer with Interval 1000, and wires up the Shown event."))
    check("timer.Start() in the constructor is found", pack.constructor_starts_timer("Sets Text and calls timer.Start()."))
    check("timer created but started on Shown is accepted",
          not pack.constructor_starts_timer("Creates the timer (Interval 1000); it is started in the Shown handler."))
    check("'Subscribes the Shown event ... to ... start the timer' is accepted (the Shown handler starts it)",
          not pack.constructor_starts_timer("Subscribes the Shown event of the form to trigger the initial display and "
                                            "start the timer."))
    check("'starts a Timer ..., and wires up the Shown event' is still refused",
          pack.constructor_starts_timer("Instantiates and starts a Timer with Interval 1000, and wires up the Shown event."))
    check("'does not start it' is accepted",
          not pack.constructor_starts_timer("Creates a System.Windows.Forms.Timer with Interval 1000; does not start it."))
    wf = pack.standard_prohibitions("CLASS", "HelloWindow", ["HelloLogic"], "winforms", "window")
    check("winforms window gets the two timer rules", all(r in wf for r in pack.WINFORMS_WINDOW_RULES))
    check("logic class / console window get no winforms rules",
          not set(pack.WINFORMS_WINDOW_RULES) & set(pack.standard_prohibitions("CLASS", "HelloLogic", [], "winforms", "logic")
                                                   + pack.standard_prohibitions("CLASS", "W", [], "console", "window")))
    # 1.3.0: the model's complete texts are made here (Pinky has none of its own)
    pk = {"language": "csharp", "unit_type": "CLASS", "class_name": "HelloWindow", "namespace": "Hello",
          "filename": "HelloWindow.cs", "prompt": "Write the class HelloWindow.", "ui_framework": "winforms",
          "previous_code": "class X {}", "last_error": "CS0103", "guidance": "check the timer"}
    add_model_texts(pk)
    check("system text: role, rule 1 (one code block) and rule 8 (every instruction)",
          pk["system_text"].startswith("You are pinky-coder") and "exactly one fenced code block" in pk["system_text"]
          and "Carry out EVERY instruction" in pk["system_text"])
    check("system text: winforms rule only for window parts",
          "Windows Forms" in pk["system_text"]
          and "Windows Forms" not in add_model_texts(dict(pk, ui_framework=""))["system_text"])
    check("user text: fixed headings, previous try, error, advice, closing line",
          all(h in pk["user_text"] for h in ("## TYPE TO WRITE", "## SPECIFICATION", "## YOUR PREVIOUS ATTEMPT",
                                             "## ERROR FROM THAT ATTEMPT", "## ADVICE FROM A SENIOR REVIEWER",
                                             "Now write the complete corrected file.")))
    try:
        add_model_texts(dict(pk, language="python"))
        check("another language without a pack: NO_LANGUAGE_PACK", False)
    except WorkOrderError as e:
        check("another language without a pack: NO_LANGUAGE_PACK", e.kind == "NO_LANGUAGE_PACK")
    print(f"work_order.py {WORK_ORDER_VERSION} self-check: {ok} passed, {bad} failed")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("work_order", _selftest))

r"""planning/instructions.py - part of ingest.py: the INSTRUCTION TEXTS sent to Gemini: the briefing, the outline, the work-order form, the review.

VERSION 1.0.2  (the coder's facts in the briefing, CR 63; 1.0.1 model texts harness -> orchestrator, CR 50; 1.0.0 2026-11-28: split out of ingest.py 1.3.4 word for word; no behaviour change)

CHANGELOG
---------
1.0.2  2026-12-04  CR 63 (backlog A12; the user chose option (a), facts typed in): the texts sent to Gemini named
                   the coder as "Qwen 2.5 Coder 14B, 8192-token window" (true until 2026-11-28). They now say
                   "Qwen 3.6 35B-A3B, 32768-token window" (the briefing) and "(Qwen 3.6)" instead of "(14B)" (the
                   work-order form). Only those facts change; every rule stays as it was. Gemini now plans for the
                   real coder, so a fresh planning run of hello_window is the proof (not the reused base run).
1.0.1  2026-12-03  CR 50 (rename harness -> orchestrator, texts the models read):
                   the texts sent to Gemini say "the orchestrator" instead of "the harness" (9 places);
                   HARNESS_BRIEFING is now ORCHESTRATOR_BRIEFING. Only that word changes; every rule stays as it was.
                   No change in what the program does; the models read one word differently.
1.0.0  2026-11-28  split out (see the VERSION line).
"""

import re
import sys
import json
import shutil
import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import conductor_config as cfg
import work_order as WO


ORCHESTRATOR_BRIEFING = """HOW YOUR PLAN IS USED (the orchestrator)
- Each class is written by a small local model (Qwen 3.6 35B-A3B, 32768-token window). For each class it sees ONLY
  its WORK ORDER (the form you fill in, laid out by the orchestrator) and the exact public signatures of the classes it
  uses - not the design document, not the outline, not the purpose, not the other work orders. It follows
  instructions literally and cannot ask questions, so every value, text, order and call must be stated in the form.
- Every class is compiled in a project with: .NET 8, C# 12, ImplicitUsings and Nullable enabled, no extra packages.
  A winforms program is built as a Windows Forms project (System.Windows.Forms is available).
- Automatic tests (xUnit) are generated from test cases by a fixed tool. Each test creates a NEW object (or uses a
  static method), calls ONE public METHOD ONCE with plain values (numbers, text, true/false, null, lists) and
  compares its return value, or expects an exception. It cannot read properties or fields, cannot call two methods
  in a row, and cannot test windows, timers, console output or waiting.
- The program is run once at the end; its console lines are compared with the expected lines.
"""

OUTLINE_SYSTEM = """You plan a small C# program for a code-generation orchestrator. You do NOT write code.
A small local model will later write ONE C# file per class from your plan; every class is built and tested
automatically.

Reply with ONE JSON object and nothing else:
{
  "project_name": "short name",
  "app_kind": "console" | "winforms" | "monogame" | "unknown",
  "namespace": "OneNamespaceForAllClasses",
  "summary": "two sentences",
  "timeline": [
    {"step": 1, "time": "0 s", "what_happens": "plain words", "console_log": "exact console line or empty"}
  ],
  "classes": [
    {"order": 1, "class_name": "Name", "unit_type": "CLASS", "role": "logic", "purpose": "one sentence",
     "depends_on": [], "public_members": ["exact C# signature"], "testable": true}
  ]
}

RULES
1. app_kind comes ONLY from the design document. Not clearly stated -> "unknown".
2. timeline: what the running program does, in order, exactly as the design document says: every visible change
   and every console line, with its time from the start when timing matters ("0 s", "1 s", ...; "-" if not).
   Copy times and texts from the document; never shift, merge or invent events. console_log is the exact line the
   program prints for that event ("" if none).
3. C# 12, .NET 8, one type per file, PascalCase names. unit_type: CLASS, INTERFACE, ENUM, STRUCT, RECORD or
   ENTRY_POINT. Exactly ONE ENTRY_POINT (role "entry"), LAST in the order, the only class with Main, and its
   public_members list Main (e.g. "public static void Main()").
4. role: "logic" = decisions and state, "data" = plain data, "window" = the on-screen window, "entry" = start.
   ALL decisions go in logic classes; the window only shows what the logic says and closes itself when the logic
   says it is finished. A console program has no window class.
5. testable: true only for logic/data classes. Every automatic test creates a NEW object (or calls a static
   method) and calls ONE method ONCE with plain values. So each rule must be answerable by one such call, e.g.
   "string LineTextFor(int lineNumber)", "bool IsFinished(int linesShown)". Window and entry: never testable.
6. public_members: exact signatures. Properties are written with accessors: "public int MaxLines { get; }".
7. depends_on: only classes that come EARLIER.
8. Fewest classes that keep the logic separate from the window (usually 2 to 4).
9. Programs end by themselves. A program with a window also prints its console_log lines as events happen.
10. winforms: the window class IS the form: it inherits System.Windows.Forms.Form, its public members include its
    public constructor (e.g. "public HelloWindow()"), and the entry point starts it with
    Application.Run(new HelloWindow()). No separate Show/Start method.
11. A testable class has at least one public METHOD that takes a value and returns a value (that is what the tests
    call). Properties may exist for the window to use, but every rule must ALSO be a method.
12. THE WINDOW STAYS SMALL: it only reads its clock, shows what the logic returns and reacts to the user. Every
    decision about WHAT is shown WHEN is a public method of a logic class that takes the clock time in milliseconds
    and returns the value, so the timing is tested, e.g. "string ForwardTextAt(long elapsedMs)" (the text line 1
    shows at that moment), "bool IsAlphabetDone(long elapsedMs)", "bool ShouldClose(long elapsedMs, long
    resultShownMs)". The window never calculates times itself (no "index * 250" in the window).
""" + "\n" + ORCHESTRATOR_BRIEFING

WORK_ORDER_SYSTEM = """You fill in the WORK ORDER for ONE C# class. A small local code model (Qwen 3.6) will write the
class from it. That reader knows NOTHING else: not the design document, not the purpose, not the other classes'
work orders. It acts only on literal instructions. You do not write code.

Reply with ONE JSON object and nothing else:
{
  "class_name": "ExactName",
  "base_type": "",
  "members": [
    {"signature": "public bool IsFinished(int linesShown)",
     "rules": ["Returns true when linesShown is 10 or more, otherwise false."],
     "edge_cases": [{"input": "linesShown = 9", "result": "false"}, {"input": "linesShown = 10", "result": "true"}]}
  ],
  "private_state": [{"declaration": "private int linesShown", "meaning": "number of lines shown so far; starts at 0"}],
  "controls": [],
  "handlers": [{"trigger": "each tick of the timer (Interval = 50), and once right away in the Shown handler",
                "timeline_steps": ["3-12"],
                "actions": ["While linesShown < logic.LinesDueAt(clock.ElapsedMilliseconds): add a Label with logic.GetLineText(linesShown) at x = 10, y = 10 + 40 * linesShown, add 1 to linesShown, Console.WriteLine(logic.GetLineLogText(linesShown)).",
                            "If logic.ShouldClose(clock.ElapsedMilliseconds): stop the timer, Console.WriteLine(\"DONE\"), call Close()."]}],
  "uses": [{"class": "ExistingClass", "members": ["MemberName"]}],
  "extra_prohibitions": [],
  "test_cases": []
}

RULES FOR THE FORM
1. members: EXACTLY the public_members of this class in the approved outline - same signatures, same order, no
   others (they are fixed; the orchestrator rejects any difference).
2. Every member has at least one rule. A rule says exactly what the member does or returns, with exact values,
   exact texts in quotes and the names of the members, parameters and fields involved. One fact per rule.
   SAY EACH RULE ONCE. Never repeat a rule for each step, each line or each value: state the general rule with the
   changing value (e.g. "for each lineIndex ...", "on each tick ... linesShown"). The orchestrator refuses repetition.
3. Every method that takes parameters has edge cases, each an exact INPUT and an exact RESULT: first, last,
   beyond the last, zero, negative, null - where they make sense. A result may be an exception type. A text result
   is written in double quotes exactly as returned, e.g. "result": "\\"Hello world\\"" (the quotes are part of it).
4. Never write vague words: "etc.", "and so on", "as needed", "as appropriate", "if necessary", "properly",
   "the rest", "standard procedure", "...". If you would write one, write the concrete values instead.
5. private_state: the private fields the class needs (declaration starting with "private", what it holds and its
   starting value). [] if none.
6. handlers: the orchestrator tells you whether THIS class carries the timeline.
   - If it does: describe its behaviour the way a programmer writes it - ONE handler per trigger (e.g. "the window
     is first shown (its Shown event)", "each tick of the timer"), with "timeline_steps" = the timeline steps that
     trigger produces (a list such as [1, 2] or a range such as ["3-12"]) and "actions" = what the class does then.
     Together the handlers produce every timeline step exactly once. A behaviour that repeats is ONE handler whose
     actions use the changing value (a counter, an index); never one handler or one action per repetition.
     The actions say how each console line is written (e.g. Console.WriteLine(logic.GetLineLogText(linesShown))).
     The orchestrator shows the reader the timeline once, as the expected result to check against.
   - If it does not: "handlers": [].
7. uses: every class this one depends on in the approved outline, with the NAMES of the members it calls
   (a constructor is written as the class name). [] if none. The orchestrator sends the reader their exact signatures.
8. base_type: "System.Windows.Forms.Form" for the window class of a winforms program; otherwise "" unless the
   outline requires a base type.
9. extra_prohibitions: only prohibitions special to this class. The orchestrator always adds: no Main outside the
   entry point, no Console.ReadLine/ReadKey, no public members beyond the list, do not change names, do not
   redefine the classes it uses. Never forbid the class to write itself.
10. winforms window class: it IS the form (base_type Form); its constructor sets it up; it closes itself (Close())
    when the logic says it is finished. TIME COMES FROM A CLOCK, never from counting ticks: private_state has
    "private System.Diagnostics.Stopwatch clock" and "private System.Windows.Forms.Timer timer". In the Shown handler
    the clock and the timer (Interval = 50) are STARTED (never in the constructor) and the due steps are done right
    away. On each tick the window does EVERY step whose planned time has been reached on the clock, by asking the
    logic class's time methods with clock.ElapsedMilliseconds (e.g. "forwardLabel.Text =
    logic.ForwardTextAt(clock.ElapsedMilliseconds)"); it never calculates times itself. So steps at 0 s happen as
    soon as the window is shown, a late tick never shifts the later steps, and the timing is tested in the logic.
12. controls (ONLY the window class of a winforms program; [] for every other class): EVERY control the window
    shows, each {"name", "type", "position", "size", "text"}: name = its private field (declare it in private_state,
    e.g. "private System.Windows.Forms.Label promptLabel"), or name[n] for controls created while running (one per
    line), with n in the position; type e.g. Label, TextBox, Button; position "x = 10, y = 80" in pixels; size
    "AutoSize" for a Label, or "width x height" (e.g. "200 x 23" for a TextBox); text = its starting text in quotes,
    or "" if empty. Place them so that NO two controls overlap and every one fits inside the window, with its whole
    text visible: give each line of text its own y, AT LEAST 40 px apart, and leave 60 px below a TextBox or Button
    (screens scaled to 200% draw text and boxes twice as tall as at 100%); make the window big enough for all of it
    and leave room for the longest text.
13. winforms TextBox that reacts to Enter: its KeyDown handler sets e.SuppressKeyPress = true and e.Handled = true
    (otherwise Windows beeps).
11. ENTRY_POINT of a winforms program: Main has [STAThread], calls ApplicationConfiguration.Initialize(), then runs
    the window with Application.Run(new <WindowClass>(...)); the program ends when the window closes. State these
    as rules of Main.

test_cases: [] unless the class is testable. If testable: at least 3, covering EVERY public method at least once
and the edge cases above. Each "name" says what is checked; names must all differ. Each test creates a NEW object
(constructor_args) or calls a static method, calls ONE method ONCE and compares that one return value. Test only
methods from members (never properties or constructors), with exactly those names and parameter types.
Format of each case:
<<TEST_FORMAT>>
""" + "\n" + ORCHESTRATOR_BRIEFING

REVIEW_SYSTEM = """You check ONE class WORK ORDER (shown as the exact prompt the code model will get) against an
APPROVED plan. You do not rewrite it.
Report only REAL mismatches: things that would make the finished program behave differently from the approved
timeline (events, order, times, console lines), use members that do not exist in the approved outline, break the
role of the class (decisions inside the window, a Main outside the entry point), or calls between classes that do
not fit (a method called with the wrong parameters, a value used that the called method does not return, a class
started in a way its members do not allow). Also report every instruction that a reader who knows NOTHING else
could not carry out literally (a missing value, an unclear reference, "the usual way"). If the class has
HANDLERS, walk through them as the program runs (first display, then the ticks, with the CLOCK time and the
counter values) and compare every step, time and console line with the approved timeline. If the class lists
CONTROLS AND POSITIONS, check that no two controls overlap, every control fits inside the window and every text has
room (a control that is not listed but is used is a mismatch). Ignore style.

Reply with ONE JSON object and nothing else:
{"matches": true or false, "mismatches": ["short, specific description of each real mismatch"]}
"""

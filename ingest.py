r"""ingest.py - ZenBook Conductor: design document -> Gemini outline + timeline -> your approval -> one WORK ORDER
per class -> automatic review -> steps.

VERSION 1.6.1  (model profiles, CR 53, with a review fix; 1.5.3 model texts harness -> orchestrator, CR 50; 1.5.2 harness -> orchestrator, CR 48; 1.5.1 new folder layout, CR 21; 1.5.0 two doors: local planner + Gemini review, CR 17; 1.4.0 split into parts; 1.3.4 milestone 9)

Usage (from C:\AI\Orchestrator\code; a short name such as DD\hello_window.md is found in the data folder):
    python ingest.py DD\hello_window.md                      project name = the file name (hello_window)
    python ingest.py DD\hello_window.md --project hw2        choose the project name
    python ingest.py DD\hello_window.md --replace            ingest again into an existing project: its src and
                                                             prompts folders are copied to backups\ first, and its
                                                             steps are replaced in one database transaction
    python ingest.py DD\hello_window.md --replace --reuse-outline
    python ingest.py DD\hello_window.md --replace --reuse-outline --reuse-work-orders
                                                             (1.3.4) also keep the work orders of the last run that
                                                             passed (same outline, review matched, today's checks);
                                                             Gemini is asked only for the missing ones
                                                             keep the outline + timeline you APPROVED last time and
                                                             only write the class work orders again (no new outline)
    python ingest.py DD\hello_window.md --replace --reuse-outline --model gemini-3.5-flash-lite
                                                             use ONLY this Gemini model for this run (instead of the
                                                             chain in conductor_config.GEMINI_PLANNER_MODELS), e.g. to
                                                             compare models; its time limit still comes from the settings
    python ingest.py DD\hello_window.md --use planner=gemini-3.5-flash-lite
                                                             (1.6.0) another model PROFILE for this run (repeatable;
                                                             roles planner, local_planner, reviewer; profiles from
                                                             data\model_profiles.json, a chain as ROLE=A,B)
    python ingest.py DD\hello_window.md --project hw_local --planner local
                                                             (1.5.0) PLAN WITH THE LOCAL PLANNER (Qwen 3.6 on Pinky,
                                                             local_planner_client.py): outline and work orders come from
                                                             Pinky; the REVIEW of every work order stays with Gemini
                                                             (conductor_config.GEMINI_REVIEW_MODELS). --planner gemini =
                                                             the old way. Default: conductor_config.PLANNER_DOOR.
                                                             With --planner local, --model names the Ollama model.

What happens
  STAGE 1  Gemini (temperature 0) returns the OUTLINE: technology (stated in the design document, never guessed),
           namespace, the classes in build order with their roles, AND a BEHAVIOUR TIMELINE in plain words: what
           happens, in what order, at what time, and the console log line of each event.
           Checked by code; one corrective try. Shown to you:
             A = approve   R = reject with a note (Gemini corrects THIS outline; all your notes are kept)   S = stop
           The approved outline is saved as outline_approved.json: from then on it is the contract.
  STAGE 2  For each class: Gemini FILLS IN THE WORK-ORDER FORM (work_order.py): rules and edge cases per member
           (members locked to the approved outline), private state, handlers = rules per trigger (only the class
           that carries the timeline), the classes and members it uses, extra prohibitions, test cases. The
           conductor adds the fields it owns (names, unit type, namespace, file, the timeline as the EXPECTED
           RESULT, standard prohibitions, the entry point's expected console lines). Checked by code; then a REVIEW call:
           Gemini compares the resulting prompt with the approved outline and timeline and lists real mismatches.
           Code problems or mismatches -> one rewrite with the list -> checked and reviewed again -> still wrong
           = stop with the reasons. The prompt Pinky gets is assembled by the conductor in one fixed layout.
  DATABASE Only when every class passed. Nothing is written to the database if anything fails before that.
  Every Gemini call is logged in projects\<name>\prompts\gemini_log.jsonl. No fallback.

Then:  python run_engine.py --project <name>   (console and winforms programs; monogame is not supported yet)

WHERE THINGS ARE (1.4.0)
  ingest.py                 this file: the Ingestion class (stage 1 outline + your approval, stage 2 work orders,
                            reuse, the database) and the command line. It still offers every old name
                            (import ingest as IN; IN.check_outline, IN.WORK_ORDER_SYSTEM ... unchanged).
  planning/basics.py        settings of the ingestion (APP_KINDS, MAX_CLASSES, temperatures ...), IngestError, _say
  planning/instructions.py  the INSTRUCTION TEXTS sent to Gemini: ORCHESTRATOR_BRIEFING, OUTLINE_SYSTEM,
                            WORK_ORDER_SYSTEM, REVIEW_SYSTEM (readable in one place; idea G10 is the next step)
  planning/checks.py        check_outline, check_class_work_order and their helpers
  planning/files.py         outline.md, the outline shown for approval, folder backups
  local_planner_client.py   (1.5.0) the door to the local planner (Ollama on Pinky); gemini_client.py the door to Gemini

CHANGELOG
---------
1.6.1  2026-12-04  independent review (before CR 53 was applied): with --planner local --model NAME the
                   model-switch step loaded the profile's model while the planner then called NAME (Ollama would
                   then swap on its own, and the switch log named the wrong model). The switch now loads NAME at the
                   profile's window; the INGESTED event names the profile and the model.
1.6.0  2026-12-04  MODEL PROFILES (CR 53, backlog A2 + A3). The planning models are a SELECTION from
                   data\model_profiles.json: role "planner" (the Gemini chain), "local_planner" (--planner local) and
                   "reviewer" (the Gemini review of a local plan). --use ROLE=PROFILE changes one for this run;
                   --model still names one model directly. With --planner local the MODEL-SWITCH STEP runs before the
                   first planning call (unload others, load the profile's model at its window size, time it, stop if
                   two are loaded; engine/model_switch.py) - not at all when every work order is reused. The
                   INGESTED event records the profiles used. Nothing else changed.
1.5.3  2026-12-03  CR 50 (rename harness -> orchestrator, texts the models read):
                   uses ORCHESTRATOR_BRIEFING (planning/instructions 1.0.1); the problem lists sent back to Gemini
                   say "THE ORCHESTRATOR" (were "THE HARNESS").
                   No change in what the program does; the models read one word differently.
1.5.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.5.1  2026-11-29  the NEW FOLDER LAYOUT (CR 21; roadmap.md section 34): C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. A design document given by a short (relative) name
                   is now looked up in the workspace (conductor_config.WORKSPACE_ROOT = the data folder), no longer
                   beside the scripts. Nothing else changed.
1.5.0  2026-11-29  TWO DOORS (CR 17; design.md "Two seats on Pinky"; the user's decisions 00:52):
                   * Ingestion(db, client, ask, reviewer=None): the PLANNER (client) makes the outline and the work
                     orders; the REVIEWER makes the review call. Without a reviewer, the planner reviews, exactly as
                     before (every earlier check sees no change).
                   * --planner local|gemini (default conductor_config.PLANNER_DOOR, "gemini"): "local" plans with
                     LocalPlannerClient (Qwen 3.6 on Pinky) and reviews with Gemini (GEMINI_REVIEW_MODELS); "gemini"
                     is unchanged. A local-planner failure stops like a Gemini failure: nothing is written to the
                     database, nothing counted, no switch to Gemini.
                   * Screen and records name the door: the planning lines say "the local planner" instead of
                     "Gemini" when Pinky plans; the DONE line counts the planner's and Gemini's calls apart; work
                     orders made by the local planner also record "_review_model"; the database's INGESTED event
                     records "planner_door" (and, for the local door, "planner_calls" and "review_model"; its
                     "gemini_calls" then counts the review calls only). The log file keeps its name
                     (prompts\gemini_log.jsonl) and holds the calls of both doors; local calls carry "door": "local"
                     and the model's thinking text.
1.4.0  2026-11-28  SPLIT INTO PARTS (same method as run_engine 1.7.0 and work_order 1.5.0): the code of 1.3.4 was cut by
                   its exact line ranges and moved WORD FOR WORD into planning\ (see WHERE THINGS ARE). NO BEHAVIOUR
                   CHANGE. Proof: all 33 functions/classes/settings appear unchanged in exactly one file; every function
                   finds every outside name it uses; the instruction texts and settings are identical; tonight's real
                   alphabet_adder outline gives identical checks, approval screen and outline.md, and its three work
                   orders identical checks; every earlier check passes UNCHANGED (84 / 72 / 29 / 94 / 30 / 54 / 66 /
                   82, work_order 33).
1.3.4  2026-11-28  --reuse-work-orders (user's decision 01:58, after 3.6 Flash's daily limit ran out on the LAST
                   class): with --reuse-outline, work orders of the last run that passed are kept (same outline class,
                   unit type, members and dependencies; current form version; review "matches..."; today's checks
                   pass) and Gemini is asked only for the missing ones. They are read before the prompts folder is
                   backed up. Saves Gemini calls on every re-run.
1.3.3  2026-11-28  work_order 1.4.3: a work order's WARNINGS (a very long action, a long prompt) are printed as
                   "WARNING: ..." lines under its "ok:" line and listed in its .md; they no longer stop the ingestion.
1.3.2  2026-11-28  THE WINDOW STAYS SMALL (user's decision 01:27, after the alphabet window's work order came out at
                   6,674 characters): outline rule 12 - every decision about what is shown when is a public method of a
                   logic class that takes the clock time in ms (e.g. ForwardTextAt(long elapsedMs)), so the timing is
                   TESTED; the window only reads its clock and shows what the logic returns. Form rule 10 and the
                   example handler now call such methods instead of calculating times in the window.
1.3.1  2026-11-28  spacing for scaled screens (user's choice after the first real screen check, 00:54): form rule 12
                   asks for text lines AT LEAST 40 px apart (was 30) and 60 px below a TextBox or Button, because the
                   ZenBook (200% scaling) draws a 9 pt label 32 px tall; the example handler uses 40 px.
1.3.0  2026-11-28  milestone 9 (work_order 1.4.0, form version 3): Gemini fills in "controls" for the window class of
                   a winforms program (form rule 12: every control with position and size, fields declared); form
                   rule 10 now carries the CLOCK RULE (a Stopwatch started on Shown, timer Interval 50 only looks at
                   the clock, everything due is done, also once right away on Shown; never count ticks) and rule 13
                   the Enter rule (e.SuppressKeyPress = true). The example form shows a clock-driven handler. The
                   review walks the handlers with the clock times, and checks positions for overlaps.
1.2.5  2026-11-27  form rule 3: a text RESULT of an edge case is written in double quotes ("Hello world"); Flash Lite
                   wrote it bare twice and the hello_window ingestion stopped (00:04).
1.2.4  2026-11-26  milestone 8 (the user agreed a winforms timer rule, 2026-11-26):
                   * Form rule 10 for a winforms window class now says: the timer is started when the window is
                     first shown (in its Shown handler), never in the constructor (Flash Lite put it in the
                     constructor on 2026-11-26 and neither the code checks nor the review caught it). work_order.py
                     1.2.0 also CHECKS this by code and adds it to Pinky's DO NOT list.
                   * The closing note no longer says "do not run it yet" for winforms programs (milestone 8 runs them);
                     monogame programs still get that note.
1.2.3  2026-11-26  the entry-point check is no longer literal: a rule of Main that mentions Application.Run AND the
                   window class is enough (it demanded the exact text "Application.Run(new HelloWindow(", which cost a
                   correction call in every ingestion). Still refused: an entry point that never calls Application.Run
                   with the window (e.g. a ShowWindow method).
1.2.2  2026-11-26  HANDLERS (work_order 1.1.0, form version 2): Gemini describes the timeline-carrying class as rules
                   per trigger ("each tick of the timer: ...") instead of one entry per timeline step; the timeline
                   is shown to Pinky only as the EXPECTED RESULT; "say each rule once" added to the form rules; the
                   review walks the handlers through the timeline step by step.
1.2.1  2026-11-26  --model NAME: one run with only that planning model (to compare models). The screen now shows
                   every Gemini call with its model and time limit, then how long it took (gemini_client 1.2.0).
1.2.0  2026-11-26  WORK ORDERS (plan section 22):
                   * Stage 2 asks Gemini to fill in a form (JSON fields) instead of writing a free-text prompt.
                     Form, checks, prompt layout and the C# language pack live in work_order.py (shared with
                     run_engine.py). The old free-text checks (headings, copied instruction text) are gone: the
                     conductor writes the layout now.
                   * Public members are LOCKED to the approved outline (user's decision 2026-11-26). Therefore the
                     outline's ENTRY_POINT must list its Main method (new outline check and rule 3).
                   * Times and console lines of events, and the entry point's expected console lines, are copied
                     from the approved timeline by the conductor (Gemini no longer types them).
                   * Vague phrases ("etc.", "as needed", ...) and rules that name no member/value are refused.
                   * Steps store the whole work order (database_manager 2.1.0, column work_order_json);
                     spec_prompt holds the assembled prompt. Language: outline "language" if present, else csharp;
                     a language without a pack stops with NO_LANGUAGE_PACK before any Gemini call of stage 2.
                   * Prompt files: NN_Class.json = the work order, NN_Class.md = the exact prompt + connection
                     points from the plan + tests.
                   * Logging: every run is also written to logs\<script>_<date_time>.log and logs\run_history.log (run_log.py).
1.1.1  2026-11-24  after the second real ingestion (a test called the property MaxLines as a method, so the tests
                   could never compile; the window class was not the Form, so Program could not run it; "do not
                   rewrite <itself>" in DO NOT):
                   * Planning uses the model chain GEMINI_PLANNER_MODELS (gemini-3.8-flash, falling back to
                     gemini-3.6-flash) with GEMINI_PLANNER_MAX_TOKENS; the model actually used is reported and
                     written into the prompt files.
                   * HARNESS BRIEFING added to every instruction: what Pinky's model sees and cannot do, what the
                     test tool can and cannot call, the fixed project settings.
                   * Tests may only call METHODS listed under PUBLIC MEMBERS (never properties) - code check.
                   * winforms: the window class IS the Form, with a public constructor, started by the entry point
                     with Application.Run(new <Window>()) - outline rule + code checks (outline and entry prompt).
                   * A testable class needs at least one method that takes a value and returns one - code check.
                   * DO NOT may not tell a class not to rewrite itself - code check.
                   * The review also checks that calls between classes fit (names, parameters, return types).
1.1.0  2026-11-24  after the first real ingestion (Gemini's MainWindow prompt shifted every line by 1 second and
                   closed the window right after line 10, unlike the design document; tests were thin; the property
                   MaxLines had no accessor; instruction text was copied into the prompts):
                   * Outline gains a BEHAVIOUR TIMELINE (plain words, times, console log lines) that the user
                     approves with the outline. The entry point's expected console lines must equal the timeline's
                     log lines, in order (checked by code).
                   * Reject notes accumulate; Gemini corrects the previous outline instead of starting over.
                   * Approved outline frozen in outline_approved.json; --reuse-outline re-runs stage 2 only.
                   * Temperatures: outline 0, prompts 0.1, review 0.
                   * Prompt layout fixed and concise; stricter code checks: required sections, properties need
                     { get; }, no copied instruction text, testable classes need at least 3 tests, every public
                     method of a testable class must be tested, test names must differ.
                   * Automatic review of every prompt against the approved outline/timeline (one extra call per
                     class); one rewrite allowed.
1.0.0  2026-11-24  new.
"""

import re
import sys
import json
import shutil
import datetime
import argparse
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg
from database_manager import DatabaseManager
import work_order as WO
from gemini_client import GeminiClient, GeminiError
from local_planner_client import LocalPlannerClient, PlannerError   # (1.5.0) the local planner door
import model_profiles as MP                                          # (1.6.0) the model selection

# (1.4.0) the parts of the ingestion; every name is still offered here, so other files and the checks see no change
from planning.basics import APP_KINDS, ROLES, UNIT_TYPES, MAX_CLASSES, MAX_TIMELINE, MAX_OUTLINE_ROUNDS, TEMP_OUTLINE, TEMP_PROMPT, TEMP_REVIEW, APPROVED_FILE, _IDENT, _NAMESPACE, _CS_KEYWORDS, _say, IngestError, timeline_log_lines  # noqa: F401,E501
from planning.instructions import ORCHESTRATOR_BRIEFING, OUTLINE_SYSTEM, WORK_ORDER_SYSTEM, REVIEW_SYSTEM  # noqa: F401,E501
from planning.checks import check_outline, _signature_problems, _is_constructor, _is_value_method, check_class_work_order  # noqa: F401,E501
from planning.files import outline_markdown, outline_screen, _backup_folder  # noqa: F401,E501

INGEST_VERSION = "1.6.1"

class Ingestion:
    def __init__(self, db: DatabaseManager, client: GeminiClient, ask: Callable[[str], str] = input,
                 reviewer: Optional[GeminiClient] = None):
        self.db = db
        self.client = client                      # (1.5.0) the PLANNER: outline and work orders
        self.reviewer = reviewer or client        # (1.5.0) the REVIEWER; without one, the planner reviews (as before)
        self.ask = ask
        self.separate_review = self.reviewer is not self.client
        local = getattr(client, "door", "") == "local"
        self.planner_name = "the local planner" if local else "Gemini"        # words on screen, mid-sentence
        self.Planner_name = "The local planner" if local else "Gemini"        # at the start of a sentence

    # ---- stage 1 --------------------------------------------------------------------------------------
    def _ask_outline(self, doc: str, notes: List[str], problems: Optional[List[str]] = None,
                     previous: Optional[Dict[str, Any]] = None) -> Any:
        prompt = ["DESIGN DOCUMENT", "-" * 15, doc.strip(), ""]
        if previous is not None:
            prompt += ["YOUR PREVIOUS OUTLINE (correct it; keep everything that is not mentioned below)",
                       json.dumps(previous, indent=1), ""]
        if notes:
            prompt += ["THE PERSON'S NOTES (all of them apply; follow every one):"]
            prompt += [f"{i}. {n}" for i, n in enumerate(notes, start=1)] + [""]
        if problems:
            prompt += ["THE ORCHESTRATOR FOUND THESE PROBLEMS (fix all of them):"] + [f"- {p}" for p in problems] + [""]
        prompt.append("Return the outline JSON now.")
        return self.client.generate_json(OUTLINE_SYSTEM, "\n".join(prompt), purpose="outline",
                                         temperature=TEMP_OUTLINE, max_tokens=cfg.GEMINI_PLANNER_MAX_TOKENS)

    def make_outline(self, doc: str, notes: List[str], previous: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        _say(f"  asking {self.planner_name} for the outline ...")
        data = self._ask_outline(doc, notes, previous=previous)
        problems = check_outline(data)
        if problems and not any(p.startswith("UNKNOWN_TECHNOLOGY") for p in problems):
            _say(f"  the outline has {len(problems)} problem(s); {self.Planner_name} gets one chance to fix them:")
            for p in problems:
                _say(f"    - {p}")
            data = self._ask_outline(doc, notes, problems=problems,
                                     previous=data if isinstance(data, dict) else previous)
            problems = check_outline(data)
        if problems:
            raise IngestError("OUTLINE_INVALID", problems)
        return data

    # ---- stage 2 --------------------------------------------------------------------------------------
    def _review(self, outline: Dict[str, Any], cls: Dict[str, Any], wo: Dict[str, Any]) -> List[str]:
        prompt = ["APPROVED OUTLINE (including the BEHAVIOUR TIMELINE)", json.dumps(outline, indent=1), "",
                  f"CLASS UNDER REVIEW: {cls['class_name']} ({cls['unit_type']}, role {cls['role']})", "",
                  "THE EXACT PROMPT THE CODE MODEL WILL GET", WO.render_prompt(wo), ""]
        plan = WO.plan_connection_points(wo)
        if plan:
            prompt += ["THE SIGNATURES OF THE CLASSES IT USES (sent along with the prompt)", plan, ""]
        if wo.get("expected_output_lines"):
            prompt += ["EXPECTED CONSOLE LINES OF THE WHOLE PROGRAM", "\n".join(wo["expected_output_lines"]), ""]
        prompt.append("Return the review JSON now.")
        rv = self.reviewer.generate_json(REVIEW_SYSTEM + "\n" + ORCHESTRATOR_BRIEFING, "\n".join(prompt),
                                       purpose=f"review {cls['class_name']}", temperature=TEMP_REVIEW,
                                       max_tokens=cfg.GEMINI_PLANNER_MAX_TOKENS)
        if not isinstance(rv, dict) or not isinstance(rv.get("matches"), bool):
            raise IngestError("REVIEW_UNUSABLE", [f"{cls['class_name']}: the review reply was not in the expected form."])
        mism = [str(m).strip() for m in (rv.get("mismatches") or []) if str(m).strip()]
        if rv["matches"] and not mism:
            return []
        return mism or ["the reviewer said it does not match but gave no details"]

    def make_work_order(self, doc: str, outline: Dict[str, Any], cls: Dict[str, Any],
                        written: Dict[str, Dict[str, Any]], language: str) -> Tuple[Dict[str, Any], str]:
        ns = outline["namespace"]
        owner = WO.event_owner(outline)
        carries = owner == cls["class_name"]
        base = ["DESIGN DOCUMENT (for you; the code model never sees it)", "-" * 15, doc.strip(), "",
                "APPROVED OUTLINE (including the BEHAVIOUR TIMELINE - follow it exactly)", json.dumps(outline, indent=1), "",
                "FILL IN THE WORK ORDER FOR THIS CLASS", json.dumps(cls, indent=1), f"Namespace: {ns}",
                ("THIS CLASS CARRIES THE TIMELINE: describe it as handlers, one per trigger, that together produce "
                 f"timeline steps 1 to {len(outline.get('timeline', []))} exactly once." if carries else
                 f"This class does NOT carry the timeline ({owner or 'no class'} does): handlers = []."), ""]
        deps = [d for d in (cls.get("depends_on") or []) if d in written]
        if deps:
            base.append("WORK ORDERS ALREADY FILLED IN FOR THE CLASSES IT USES (use exactly these members)")
            for d in deps:
                base += [f"--- {d} ---", WO.render_prompt(written[d])]
            base.append("")
        system = WORK_ORDER_SYSTEM.replace("<<TEST_FORMAT>>", WO.get_pack(language).test_case_format())

        form = self.client.generate_json(system, "\n".join(base + ["Return the JSON now."]),
                                         purpose=f"work order {cls['class_name']}", temperature=TEMP_PROMPT,
                                         max_tokens=cfg.GEMINI_PLANNER_MAX_TOKENS)
        wo = WO.assemble(form, cls, outline, language)
        problems = check_class_work_order(wo, outline)
        mismatches = [] if problems else self._review(outline, cls, wo)
        if problems or mismatches:
            if problems:
                _say(f"    code check: {len(problems)} problem(s)")
                for p in problems:
                    _say(f"      - {p}")
            if mismatches:
                _say(f"    review: {len(mismatches)} mismatch(es) with the approved timeline/outline")
                for m in mismatches:
                    _say(f"      - {m}")
            _say(f"    {self.Planner_name} gets one chance to correct the form.")
            retry = base + ["YOUR PREVIOUS FORM", json.dumps(form, indent=1)[:12000], ""]
            if problems:
                retry += ["PROBLEMS FOUND BY THE ORCHESTRATOR (fix all):"] + [f"- {p}" for p in problems] + [""]
            if mismatches:
                retry += ["MISMATCHES WITH THE APPROVED PLAN FOUND BY THE REVIEW (fix all):"] + \
                         [f"- {m}" for m in mismatches] + [""]
            form = self.client.generate_json(system, "\n".join(retry + ["Return the corrected JSON now."]),
                                             purpose=f"work order {cls['class_name']} (rewrite)",
                                             temperature=TEMP_PROMPT, max_tokens=cfg.GEMINI_PLANNER_MAX_TOKENS)
            wo = WO.assemble(form, cls, outline, language)
            problems = check_class_work_order(wo, outline)
            if problems:
                raise IngestError("WORK_ORDER_INVALID", [f"{cls['class_name']}: {p}" for p in problems])
            mismatches = self._review(outline, cls, wo)
            if mismatches:
                raise IngestError("REVIEW_FAILED", [f"{cls['class_name']}: {m}" for m in mismatches])
            verdict = "matches (after one correction)"
        else:
            verdict = "matches"
        wo["_model"] = self.client.model
        wo["_review"] = verdict
        if self.separate_review:
            wo["_review_model"] = self.reviewer.model
        return wo, verdict

    # ---- everything -----------------------------------------------------------------------------------
    @staticmethod
    def reusable_work_orders(prompts_dir: Path, outline: Optional[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """(1.3.4) Work orders of the last run that can be kept: same approved outline (class, unit type, members,
        dependencies), current form version, review matched, and they pass today's checks. Read BEFORE the
        prompts folder is backed up and emptied."""
        kept: Dict[str, Dict[str, Any]] = {}
        if not outline or not prompts_dir.exists():
            return kept
        for f in sorted(prompts_dir.glob("[0-9][0-9]_*.json")):
            try:
                wo = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            cls = WO.outline_class(outline, str(wo.get("class_name", "")))
            if not cls or int(wo.get("form_version", 0)) != WO.FORM_VERSION:
                continue
            same = (str(cls.get("unit_type", "")).upper() == wo.get("unit_type")
                    and [str(m) for m in cls.get("public_members") or []] == wo.get("outline_members")
                    and [str(d) for d in cls.get("depends_on") or []] == wo.get("depends_on"))
            if not same or not str(wo.get("_review", "")).startswith("matches"):
                continue
            if check_class_work_order(wo, outline):
                continue
            kept[wo["class_name"]] = wo
        return kept

    def run(self, doc_path: Path, project_name: str, replace: bool = False,
            reuse_outline: bool = False, reuse_work_orders: bool = False) -> Optional[int]:
        doc = doc_path.read_text(encoding="utf-8", errors="replace")
        if not doc.strip():
            raise IngestError("EMPTY_DOCUMENT", [f"{doc_path} is empty."])
        existing = self.db.get_project(project_name=project_name)
        if existing and not replace:
            raise IngestError("PROJECT_EXISTS", [f"Project '{project_name}' already exists. Add --replace to ingest "
                                                 "again (its src and prompts folders are backed up first)."])
        root = Path(existing["root_path"]) if existing else cfg.PROJECTS_DIR / project_name
        prompts_dir = root / "prompts"

        approved = None
        if reuse_outline:
            f = prompts_dir / APPROVED_FILE
            if not f.exists():
                raise IngestError("NO_APPROVED_OUTLINE", [f"{f} does not exist: there is no approved outline to reuse. "
                                                          "Run without --reuse-outline."])
            approved = json.loads(f.read_text(encoding="utf-8"))
            problems = check_outline(approved)
            if problems:
                raise IngestError("OUTLINE_INVALID", ["the saved approved outline fails the current checks:"] + problems)
        if reuse_work_orders and not reuse_outline:
            raise IngestError("BAD_OPTIONS", ["--reuse-work-orders needs --reuse-outline (a work order belongs to the "
                                              "outline it was made for)."])
        kept = self.reusable_work_orders(prompts_dir, approved) if reuse_work_orders else {}

        chain = " -> ".join(getattr(self.client, "models", [self.client.model]))
        _say(f"Ingest {INGEST_VERSION}  |  document {doc_path.name} ({len(doc)} characters)  |  project "
             f"'{project_name}'  |  planning model: {chain}"
             + (f"  |  planner door: {getattr(self.client, 'door', 'gemini')}  |  review (Gemini): "
                + " -> ".join(getattr(self.reviewer, "models", [self.reviewer.model])) if self.separate_review else ""))
        if existing:
            dest = _backup_folder(prompts_dir, project_name, "prompts")
            if dest:
                _say(f"Old prompts folder copied to {dest}")
        prompts_dir.mkdir(parents=True, exist_ok=True)
        self.client.log_path = prompts_dir / "gemini_log.jsonl"
        if self.separate_review:
            self.reviewer.log_path = prompts_dir / "gemini_log.jsonl"   # one log for both doors (1.5.0)
        (prompts_dir / "design_document.md").write_text(doc, encoding="utf-8", newline="\n")

        # ---- stage 1 ------------------------------------------------------------------------------------
        if approved is not None:
            outline = approved
            (prompts_dir / APPROVED_FILE).write_text(json.dumps(approved, indent=1), encoding="utf-8", newline="\n")
            clean = {k: v for k, v in approved.items() if not k.startswith("_")}
            (prompts_dir / "outline.json").write_text(json.dumps(clean, indent=1), encoding="utf-8", newline="\n")
            (prompts_dir / "outline.md").write_text(outline_markdown(clean, doc_path.name, 0, "(approved earlier)"), encoding="utf-8",
                                                    newline="\n")
            _say("\nSTAGE 1: reusing the outline you approved before (no Gemini call)")
            _say(outline_screen(outline))
        else:
            _say("\nSTAGE 1: outline and behaviour timeline")
            notes: List[str] = []
            previous = None
            outline = None
            for round_no in range(1, MAX_OUTLINE_ROUNDS + 1):
                outline = self.make_outline(doc, notes, previous=previous)
                (prompts_dir / "outline.md").write_text(outline_markdown(outline, doc_path.name, round_no, self.client.model),
                                                        encoding="utf-8", newline="\n")
                (prompts_dir / "outline.json").write_text(json.dumps(outline, indent=1), encoding="utf-8",
                                                          newline="\n")
                _say("")
                _say(outline_screen(outline))
                _say(f"\n(full outline: {prompts_dir / 'outline.md'})")
                _say("Check the TIMELINE above against what you want the program to do.")
                _say("A = approve    R = reject with a note    S = stop")
                while True:
                    answer = self.ask("> ").strip().upper()
                    if answer in ("A", "R", "S"):
                        break
                    _say("Please type A, R or S.")
                if answer == "S":
                    _say("Stopped. Nothing was written to the database.")
                    return None
                if answer == "A":
                    break
                if round_no == MAX_OUTLINE_ROUNDS:
                    _say(f"{MAX_OUTLINE_ROUNDS} outlines rejected. Stopped; clarify the design document and ingest again.")
                    return None
                note = self.ask(f"Your note for {self.planner_name} (one line): ").strip() or "Correct the outline."
                notes.append(note)
                previous = outline
                _say(f"\nAsking {self.planner_name} to correct the outline (notes so far: {len(notes)}).")
            approved_record = dict(outline)
            approved_record["_approved"] = {"at": datetime.datetime.now().isoformat(timespec="seconds"),
                                            "document": doc_path.name}
            (prompts_dir / APPROVED_FILE).write_text(json.dumps(approved_record, indent=1), encoding="utf-8",
                                                     newline="\n")
            outline.pop("_approved", None)
        outline = {k: v for k, v in outline.items() if not k.startswith("_")}

        # ---- stage 2 ------------------------------------------------------------------------------------
        classes = sorted(outline["classes"], key=lambda c: int(c["order"]))
        for c in classes:
            c["unit_type"] = str(c["unit_type"]).upper()
            c["role"] = str(c["role"]).lower()
        try:
            language = WO.get_pack(outline.get("language") or WO.DEFAULT_LANGUAGE).name
        except WO.WorkOrderError as e:
            raise IngestError(e.kind, [e.message])
        _say(f"\nSTAGE 2: {len(classes)} work orders ({language}), each checked by code and reviewed against the "
             "timeline")
        written: Dict[str, Dict[str, Any]] = {}
        for n, cls in enumerate(classes, start=1):
            _say(f"  {n}/{len(classes)} {cls['class_name']} ...")
            if cls["class_name"] in kept:
                wo = kept[cls["class_name"]]
                verdict = wo.get("_review", "")
                _say(f"     reused from the last run (no Gemini call; made by {wo.get('_model', '?')}, "
                     f"review: {verdict})")
            else:
                wo, verdict = self.make_work_order(doc, outline, cls, written, language)
            written[cls["class_name"]] = wo
            stem = f"{n:02d}_{cls['class_name']}"
            (prompts_dir / f"{stem}.md").write_text(WO.work_order_markdown(n, wo, verdict, wo.get("_model", "")),
                                                    encoding="utf-8", newline="\n")
            (prompts_dir / f"{stem}.json").write_text(json.dumps(wo, indent=1), encoding="utf-8", newline="\n")
            _say(f"     ok: {len(wo['members'])} member(s), {len(wo['handlers'])} handler(s), "
                 f"{len(wo['test_cases'])} test case(s), prompt {len(WO.render_prompt(wo))} characters"
                 + (f", {len(wo['expected_output_lines'])} expected console line(s)"
                    if wo["expected_output_lines"] else "") + f"; review: {verdict}")
            for w in WO.warnings_for(wo):
                _say(f"     WARNING: {w}")

        # ---- database -----------------------------------------------------------------------------------
        steps = []
        for n, cls in enumerate(classes, start=1):
            wo = written[cls["class_name"]]
            steps.append({
                "step_order": n, "step_name": cls["class_name"],
                "description": str(cls.get("purpose", "")).strip()[:500],
                "spec_prompt": WO.render_prompt(wo), "class_name": cls["class_name"],
                "namespace": outline["namespace"], "filename": wo["filename"],
                "unit_type": cls["unit_type"], "language": wo["language"], "test_cases": wo["test_cases"],
                "work_order": wo,
            })
        description = f"{outline.get('app_kind')} | from {doc_path.name} | {str(outline.get('summary', ''))[:300]}"
        if existing:
            pid = existing["project_id"]
            dest = _backup_folder(root / "src", project_name, "src")
            if dest:
                _say(f"Old src folder copied to {dest}")
            info = self.db.replace_pipeline_steps(pid, steps)
            ids = info["new_step_ids"]
            with self.db.get_connection() as conn:
                conn.execute("UPDATE projects SET description = ?, config_override_json = ?, "
                             "updated_at = CURRENT_TIMESTAMP WHERE project_id = ?;",
                             (description, json.dumps({"app_kind": outline.get("app_kind")}), pid))
            _say(f"Replaced {info['removed_steps']} old step(s); database snapshot {info['snapshot_path']}")
        else:
            pid = self.db.create_project(project_name, str(root), description=description,
                                         config_override={"app_kind": outline.get("app_kind")})
            ids = self.db.enqueue_pipeline_steps(pid, steps)
        by_name = {cls["class_name"]: sid for cls, sid in zip(classes, ids)}
        for cls, sid in zip(classes, ids):
            deps = [by_name[d] for d in (cls.get("depends_on") or []) if d in by_name]
            if deps:
                self.db.set_step_prerequisites(sid, deps)
        self.db.log_execution_event(pid, ids[0], "GEMINI_CLOUD", "LAPTOP", "INGESTED",
                                    payload_json={"document": doc_path.name, "classes": len(classes),
                                                  "gemini_calls": self.client.calls_sent,
                                                  "app_kind": outline.get("app_kind"),
                                                  "reused_outline": approved is not None,
                                                  "ingest_version": INGEST_VERSION,
                                                  "work_order_version": WO.WORK_ORDER_VERSION,
                                                  "model": self.client.model,
                                                  "fallbacks": getattr(self.client, "fallbacks", []),
                                                  "planner_door": getattr(self.client, "door", "gemini"),
                                                  "planner_profiles": getattr(self.client, "profile_names", []),
                                                  **({"gemini_calls": self.reviewer.calls_sent,
                                                      "planner_calls": self.client.calls_sent,
                                                      "review_model": self.reviewer.model,
                                                      "review_profiles": getattr(self.reviewer, "profile_names", []),
                                                      "review_fallbacks": getattr(self.reviewer, "fallbacks", [])}
                                                     if self.separate_review else {})},
                                    description=f"Ingested {doc_path.name}: {len(classes)} steps.")
        used = self.client.model
        switched = "; ".join(f"{a} -> {b} ({why})" for a, b, why in getattr(self.client, "fallbacks", []))
        if self.separate_review:
            r_switched = "; ".join(f"{a} -> {b} ({why})" for a, b, why in getattr(self.reviewer, "fallbacks", []))
            _say(f"\nDONE: project '{project_name}' (id {pid}) has {len(classes)} step(s). Local planner calls: "
                 f"{self.client.calls_sent} ({used}). Gemini review calls: {self.reviewer.calls_sent} "
                 f"({self.reviewer.model})" + (f"  (review switched: {r_switched})" if r_switched else ""))
        else:
            _say(f"\nDONE: project '{project_name}' (id {pid}) has {len(classes)} step(s). Gemini calls: "
                 f"{self.client.calls_sent}. Planning model used: {used}" + (f"  (switched: {switched})" if switched else ""))
        _say(f"Prompts folder: {prompts_dir}")
        if outline.get("app_kind") == "monogame":
            _say("NOTE: this is a monogame program. The orchestrator cannot build monogame programs yet; do not run it.")
        else:
            _say(f"Next:  python run_engine.py --project {project_name}")
        return pid

def planner_models(override: str = "") -> Tuple[str, ...]:
    """The planning models for this run: the --model override alone, else the chain from the settings."""
    name = (override or "").strip()
    return (name,) if name else tuple(cfg.GEMINI_PLANNER_MODELS)

def local_switch_profile(profile, model: str = ""):
    """(1.6.1, review) With --planner local --model NAME the planner calls NAME with the profile's settings, so the
    model-switch step must load NAME, not the profile's own model. Returns the profile, or a copy naming NAME."""
    name = (model or "").strip()
    if not name or name == profile.model:
        return profile
    import copy
    other = copy.copy(profile)
    other.model = name
    return other


def switch_before_planning(profile) -> None:
    """(1.6.0) The model-switch step before the local planner's first call. Raises PlannerError to stop."""
    from engine.model_switch import switch_model, log_switch
    result = switch_model(profile, cfg.PINKY_HOSTS, cfg.OLLAMA_PORT, cfg.MODEL_CHECK_TIMEOUT, cfg.MODEL_LOAD_TIMEOUT,
                          cfg.MODEL_UNLOAD_TIMEOUT, say=_say)
    log_switch(result.record, result.ok, result.message, "ingest.py", cfg.TOOLS_DIR)
    if not result.ok:
        raise PlannerError("MODEL_SWITCH", result.message)
    _say(f"Model switch: {result.message}")


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description="Design document -> outline -> work orders -> steps.")
    ap.add_argument("document", help=r"the design document, e.g. DD\hello_window.md")
    ap.add_argument("--project", default="", help="project name (default: the document's file name)")
    ap.add_argument("--replace", action="store_true", help="ingest again into an existing project")
    ap.add_argument("--reuse-outline", action="store_true", help="keep the approved outline; redo the work orders only")
    ap.add_argument("--reuse-work-orders", action="store_true",
                    help="with --reuse-outline: keep the work orders of the last run that passed; ask Gemini only for "
                         "the missing ones")
    ap.add_argument("--model", default="", help="use only this planning model for this run (Gemini door: e.g. "
                                                "gemini-3.5-flash-lite; local door: the Ollama model name)")
    ap.add_argument("--planner", choices=("gemini", "local"), default=cfg.PLANNER_DOOR,
                    help=f"which door plans (default {cfg.PLANNER_DOOR}): gemini, or local = the local_planner "
                         "profile on Pinky (the review stays with Gemini)")
    ap.add_argument("--use", action="append", default=[], metavar="ROLE=PROFILE",
                    help="another model profile for this run (roles: planner, local_planner, reviewer); repeatable")
    args = ap.parse_args(argv[1:])
    try:                                                  # (1.6.0) the model selection for this run
        overrides = MP.parse_use(args.use)
        MP.check_use(cfg.MODEL_PROFILES, overrides, ("planner", "local_planner", "reviewer"))
        planner_chain = cfg.MODEL_PROFILES.chain("planner", overrides)
        local_profile = cfg.MODEL_PROFILES.one("local_planner", overrides)
        review_chain = cfg.MODEL_PROFILES.chain("reviewer", overrides)
    except MP.ProfileError as e:
        _say(f"[STOP] {e}")
        return 2
    doc_path = Path(args.document)
    if not doc_path.is_absolute():
        doc_path = cfg.WORKSPACE_ROOT / doc_path        # the data folder (CR 21)
    if not doc_path.exists():
        _say(f"Design document not found: {doc_path}")
        return 2
    name = args.project or re.sub(r"[^A-Za-z0-9_\-]", "_", doc_path.stem)
    try:
        if args.planner == "local":
            switch_profile = local_switch_profile(local_profile, args.model)      # (1.6.1) --model is loaded
            client = LocalPlannerClient(model=args.model, profile=local_profile,
                                        switch=lambda: switch_before_planning(switch_profile))
            client.profile_names = [local_profile.name + (f" (model {switch_profile.model})"
                                                          if switch_profile is not local_profile else "")]
            _say(f"Local planner profile: {switch_profile.one_line()}")
            reviewer = GeminiClient(model=tuple(p.model for p in review_chain))
            reviewer.profile_names = [p.name for p in review_chain]
        else:
            client = GeminiClient(model=planner_models(args.model) if args.model
                                  else tuple(p.model for p in planner_chain))
            client.profile_names = [] if args.model else [p.name for p in planner_chain]
            reviewer = None
        Ingestion(DatabaseManager(), client, reviewer=reviewer).run(doc_path, name, replace=args.replace,
                                                                    reuse_outline=args.reuse_outline,
                                                                    reuse_work_orders=args.reuse_work_orders)
        return 0
    except PlannerError as e:
        _say(f"\n[STOP] The local planner could not be used: [{e.kind}] {e.message}")
        _say("Nothing was written to the database. The prompts folder keeps whatever was saved so far.")
        return 1
    except GeminiError as e:
        _say(f"\n[STOP] Gemini could not be used: [{e.kind}] {e.message}")
        _say("Nothing was written to the database. The prompts folder keeps whatever was saved so far.")
        return 1
    except IngestError as e:
        _say(f"\n[STOP] {e.kind}:")
        for p in e.problems:
            _say(f"  - {p}")
        if e.kind == "OUTLINE_INVALID" and any(p.startswith("UNKNOWN_TECHNOLOGY") for p in e.problems):
            _say("Add a clear line to the design document, e.g.  Technology: winforms  (or console / monogame).")
        _say("Nothing was written to the database.")
        return 1


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("ingest", lambda: main(sys.argv)))

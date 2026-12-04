r"""run_engine.py - ZenBook Conductor: the run engine (one step at a time, one try at a time).

VERSION 1.9.0  (model profiles + model-switch step, CR 53; 1.8.1 harness -> orchestrator, CR 48; 1.8.0 model check before a run, CR 45; 1.7.2 help text: no Pinky address, CR 38; 1.7.1 new folder layout, CR 21; 1.7.0 split into parts; 1.6.0 milestone 9; 1.5.0 milestone 8; 1.3.0 milestone 7)

What it does
  Takes the next ready step of a project from the database, sends Pinky ONE try at a time, records every
  try in the database, and applies the retry rule from conductor_config.py:

      Pinky 3 tries -> advice -> Pinky 3 tries -> advice -> Pinky 3 tries -> STOP for the user
      (9 tries, 2 pieces of advice)

  Everything is serial: one project, one step, one try at a time. Nothing runs in the background.

  * SUCCESS from Pinky: the conductor checks the code itself (the class is really there; only the entry
    point may contain Main), then WINDOWS VERIFICATION (windows_verify.py): the finished classes + the new
    class are built on the ZenBook and the same xUnit tests are run; an ENTRY_POINT is built as a program
    and run once (it must end cleanly). Only then is the file saved to projects\<name>\src, the class
    recorded as COMMITTED and the step COMPLETED. A Windows build/test/run failure is a normal FAILED try
    (counted, its error goes to the next try); a Windows machinery problem is INFRA_ERROR (not counted, stop).
  * FAILED (the code's fault): counted as a try. The code and a short, de-duplicated error go to the next try.
  * INFRA_ERROR (the machinery's fault: Pinky unreachable, worker busy, bad request, Ollama down, Ctrl+C):
    the try is recorded as INFRA_ERROR, is NOT counted, the step goes back to PENDING and the run STOPS
    with a plain message. Nothing is retried automatically.
  * End of a round: advice is needed before the next round. From milestone 7 GEMINI gives it (class
    GeminiAdvisor, model conductor_config.GEMINI_CLOUD_MODEL = 3.5 Flash Lite): it receives the same request text
    the manual relay used (role, "no code" rule, the work order, test cases, earlier advice, the round's tries,
    the last code and error) and answers in WORDS ONLY. Code checks every answer: empty, too long, containing code
    (a code block or lines that look like C#) or the same as the advice already in use = refused; Gemini gets ONE
    second try with the reason; refused again, or Gemini unusable (no key, quota, down) = the run STOPS, nothing
    is counted, the step waits and the next run asks again. The advice is shown on screen and stored.
    The MANUAL RELAY is still available with --advisor manual:
      1. the engine writes the request to  tools\advice_request_step<N>_round<R>.txt  and waits;
      2. the advice is written into  tools\advice_reply.txt  (by Claude through the folder link, or by hand);
      3. you press Enter; the engine reads it, saves it in the database and renames the reply file to
         tools\advice_reply_step<N>_round<R>.txt so it can never be used twice.
    Typing S then Enter stops instead; the next run asks for the same advice again.
    (class ManualAdvisor; the default advisor is Gemini.)

Usage (from C:\AI\Orchestrator\code):
    python run_engine.py --project m4_greeter              run steps until done or stopped
    python run_engine.py --project m4_greeter --one        run one step only
    python run_engine.py --project m4_greeter --status     show the steps and every try (no Pinky needed)
    python run_engine.py --project m4_greeter --retry-step 3
                                                           a halted step gets a fresh 9 tries (history kept)
  Options:
    --use ROLE=PROFILE        (1.9.0) use another model profile for this run (repeatable): roles coder and advisor,
                              profiles from data\model_profiles.json (python model_profiles.py lists them), e.g.
                              --use coder=qwen36-code-32k
    --host ADDRESS            use only this Pinky address (default: the addresses in data\private_settings.json,
                              LAN first, then Tailscale)
    --force-code FILE         TESTING ONLY: Pinky's AI is skipped and the code in FILE is built and tested on
                              every try (used to force failures and watch the counting)
    --advisor gemini|manual   who gives the advice between rounds (default gemini; manual = the file relay)

  Program kinds (1.4.0, milestone 8): the project's app_kind (from the approved outline) decides how a step is built.
    console   everything as before.
    winforms  the WINDOW class and the ENTRY POINT are "window parts": sent to Pinky with ui_framework "winforms"
              (built as net8.0-windows, BUILD ONLY - Pinky cannot open a window) and built on Windows the same way;
              the entry point is then RUN ONCE on the ZenBook (you see the window). LOGIC classes stay plain net8.0
              with their tests, and their builds never include the window parts.
    other     (e.g. monogame) the step stops before anything is sent (UNSUPPORTED_APP_KIND, not counted).
  The entry point's run is compared with the plan: its console lines must equal its work order's
  expected_output_lines exactly and in order, and each line must arrive at its timeline time (measured from the
  first line) +/- conductor_config.PROGRAM_TIMING_TOLERANCE. A difference is a normal FAILED try (counted;
  PROGRAM_OUTPUT_MISMATCH or PROGRAM_TIMING, with expected vs actual as the feedback).

  You decide when a program runs (1.5.0): with conductor_config.PROGRAM_RUN_MODE = "ask" (the default) the engine
  stops right before the entry point's check run - the only moment a program or window is started - and asks:
  Enter = run it now, S = stop (nothing counted; the step waits and the next run asks again). After the entry point
  is committed, the checked program is copied to projects\<name>\app\ with run_program.bat, so you can start it
  yourself whenever you choose (an older app folder is copied to backups\ first).

WHERE THINGS ARE (1.7.0)
  run_engine.py         this file: the RunEngine class (the step loop run_one_step, run_project, the request to
                        Pinky, context and connection points) and the command line. It still offers every name the
                        other files and the checks use (import run_engine as RE; RE.tidy_feedback ... unchanged).
  engine/basics.py      constants (STEP_DONE ..., UI_ROLES, DEDUPE_KINDS) and small helpers
  engine/pinky_link.py  finding Pinky (LAN, then Tailscale) and sending it one try
  engine/feedback.py    tidying error text for the next try; the conductor's own code rules
  engine/advice.py      advice between rounds (GeminiAdvisor, ManualAdvisor, the advice request) + AdviceSteps
  engine/blame.py       blame the right class (milestone 9) + BlameSteps (_fault_elsewhere)
  engine/finish.py      asking before a program runs, committing, the app folder (FinishSteps)
  engine/status.py      --status

CHANGELOG
---------
1.9.0  2026-12-04  MODEL PROFILES AND THE MODEL-SWITCH STEP (CR 53, backlog A2 + A3; the user's rule: the LLM is a
                   selection, never hard-coded).
                   * The coder is a PROFILE (data\model_profiles.json, role "coder"; --use coder=NAME for one run).
                     Every request to Pinky carries the profile: 'profile', 'model', 'think' and 'options' (window,
                     reply size, temperature with its rise per try, top_p/top_k, time limit). Pinky worker R1.5.0
                     uses exactly these (it refuses a model that is not on its approved list).
                   * The advisor is a profile too (role "advisor"; --use advisor=NAME).
                   * Before step 1 (replaces the CR 45 model check): (a) Pinky's worker must say it takes the model
                     settings from the conductor (an older worker would quietly use its own model) - else [STOP];
                     (b) THE MODEL-SWITCH STEP (engine/model_switch.py): ask Ollama what is loaded, unload anything
                     else (or the same model at another window size), load the coder profile's model at its window
                     size, time the load, STOP if more than one model is loaded, STOP at 0% on the graphics card.
                     Each switch is written to data\tools\model_switch_log.jsonl and shown on screen (run log).
                   * Every try records its profile and the full settings (attempts.model_profile and
                     attempts.model_settings_json, added to the database automatically).
                   * Skipped with --force-code (no AI is used), as before.
1.8.1  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.8.0  2026-12-03  THE MODEL CHECK BEFORE A RUN (CR 45, the user's request). Before step 1, run_project asks Ollama on
                   Pinky whether the coder model (conductor_config CODER_MODEL) is loaded and loads it if not, with
                   Pinky's own context (CODER_NUM_CTX). It then prints how much of it Ollama reports on the graphics
                   card. 0% on the card (the after-boot fault: everything on the CPU), or Ollama not answering /
                   not loading it -> [STOP] before any step, nothing counted, exit code 1. A partial share is normal
                   for a model bigger than the card and goes ahead. Skipped with --force-code (no AI is used).
                   RunEngine takes model_check= (None = no check: the checks' fake Pinky has no Ollama); main()
                   passes the real one (engine/pinky_link.py check_coder_model). Nothing else changed.
1.7.2  2026-12-01  text only (CR 38): the --host help text example (a real Pinky address) is now "--host ADDRESS" - Pinky's
                   addresses are private data (data\private_settings.json, conductor_config 2.9.0) and never appear in
                   the code. No change in what the program does.
1.7.1  2026-11-29  the NEW FOLDER LAYOUT (CR 21; roadmap.md section 34): C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. A --force-code file given by a short (relative) name
                   is now looked up in the workspace (conductor_config.WORKSPACE_ROOT = the data folder), no longer
                   beside the scripts. Nothing else changed.
1.7.0  2026-11-28  SPLIT INTO PARTS (user's request 01:31 and 02:36: the 1,330-line file was hard to manage). The code
                   was cut out of 1.6.0 by its exact line ranges and moved WORD FOR WORD into the engine folder (see
                   WHERE THINGS ARE); RunEngine takes its advice, blame and finishing steps from AdviceSteps,
                   BlameSteps and FinishSteps. NO BEHAVIOUR CHANGE. Proof: all 60 functions/methods/settings of 1.6.0
                   appear unchanged in exactly one new file; every function finds every outside name it uses; every
                   earlier check passes UNCHANGED (84 / 72 / 29 / 94 / 30 / 54 / 66 / 82, work_order 33).
1.6.0  2026-11-28  milestone 9, part 1 (the user's principle: Pinky has no AI instructions of its own): every try's
                   request carries 'system_text' and 'user_text', the model's COMPLETE texts, written by the language
                   pack (work_order.add_model_texts). The attempt row's prompt_text now stores exactly what the model
                   received (system part + user part), not only the work-order prompt. Needs Pinky R1.3.0-m9 to be
                   used; older Pinky files ignore the new fields and still work.
                   milestone 9, part 2 - BLAME THE RIGHT CLASS (user's decision 2026-11-28): when the entry point's
                   check run fails with LAYOUT_FAULT, PROGRAM_OUTPUT_MISMATCH, PROGRAM_TIMING, PROGRAM_TIMEOUT or
                   PROGRAM_FAILED, blame_class() finds the class at fault: the window that owns the control (layout),
                   the class that owns the events (lines, timing, never ending), the class named in the error report
                   (crash); otherwise the entry point. If it is another, committed class: the entry point's try is
                   NOT_COUNTED; the class at fault gets one FAILED try (stage LATE_CHECK) with its committed code and
                   the exact fault, counted under the normal 3+3+3 rule (advice, halt); it waits again and the run
                   goes on with it (STEP_REOPENED). The entry point, when its turn comes, is RE-CHECKED on Windows
                   with its unchanged code; Pinky is not asked.
1.5.0  2026-11-27  the user keeps control of program runs (his decision, 00:14):
                   * ask before the entry point's check run (PROGRAM_RUN_MODE "ask"; windows_verify 1.2.0 before_run).
                     S = INFRA_ERROR / RUN_DECLINED: recorded, NOT counted, step back to PENDING, run stops. The
                     command line uses the setting; an engine built inside a self-check runs without asking unless the
                     check says otherwise (run_mode="ask"), so the older checks are unchanged.
                   * projects\<name>\app\: the checked program's files + run_program.bat (shows the program's console
                     lines and waits for a key at the end). The previous app folder goes to
                     backups\<date_time>_<project>_app first.
1.4.0  2026-11-26  MILESTONE 8 (window programs; the user's decisions B and D):
                   * program kind per step (work order app_kind, else the project's config_override app_kind, else
                     console); SUPPORTED_APP_KINDS from conductor_config; anything else = STOP UNSUPPORTED_APP_KIND.
                   * window parts (winforms window class + entry point): request field ui_framework="winforms" to Pinky
                     (needs pinky_engine R1.2.0-m8), the Windows check gets ui/namespace; tests are never sent for them.
                   * logic classes of a winforms program: the committed window parts are left out of their context
                     (they would not build as net8.0); a logic class whose work order uses a window part = PLAN_MISMATCH.
                   * the entry point's expected console lines and their times (times taken from the timeline that
                     the class carrying it holds) go to the Windows check; the run's lines with their arrival times are
                     stored with the attempt and shown on screen after the commit.
                   * --status: the time column now adds the Windows check time (was Pinky's time only).
                   * The extra arguments are passed to the Windows check only when a step needs them, so the stand-in
                     checks of milestones 4/5/7 work unchanged.
1.3.0  2026-11-26  MILESTONE 7: GeminiAdvisor replaces the manual relay as the default advisor (--advisor manual keeps
                   the relay). Advice model GEMINI_CLOUD_MODEL (3.5 Flash Lite, 500 per day). Gemini replies with JSON
                   {"cause": ..., "advice": [...]}; the engine turns it into plain lines. Code checks: no code (code
                   block, or a line that looks like C#: ends with ';', has '{' '}' or '=>', starts with a declaration or
                   'if (' / 'for (' ...), at most 10 advice lines and ADVICE_MAX_CHARS, not the advice already in use;
                   one second try with the reason. Gemini problems and twice-refused advice stop the run without
                   counting (ADVICE_FAILED in the audit log, with the reason). Every advice call is logged in
                   tools\gemini_advice_log.jsonl. The advice is printed on screen.
1.2.0  2026-11-26  WORK ORDERS (plan section 22; work_order.py 1.0.0):
                   * A step with a work order (ingest 1.2.0) gets its prompt assembled from the work order, and its
                     CONNECTION POINTS (the exact public signatures of the classes it uses) are read from the code that
                     already passed and was committed - never from Gemini. They go to Pinky in the request field
                     dependency_signatures ("EXISTING TYPES YOU MAY USE"); before 1.2.0 that field held only names.
                   * If the work order calls a member that the committed code does not have, or a used class is not
                     committed, the step STOPS before anything is sent (PLAN_MISMATCH): not counted, step back to
                     PENDING. That is a plan problem, not Pinky's.
                   * New rule check on code Pinky reports good: every public member of the work order must be
                     declared (by name). A missing member = FAILED at RULE_CHECK (counted; the list goes to the next try).
                   * The prompt actually sent is the one stored in the attempts table.
                   * Steps without a work order (the milestone 4 test projects) are sent exactly as before.
                   * Logging: every run is also written to logs\<script>_<date_time>.log and logs\run_history.log (run_log.py).
1.1.0  2026-11-24  milestone 5: Windows verification between Pinky's SUCCESS and the commit (windows_verify.py).
                   Stages WINDOWS_BUILD / WINDOWS_TEST / ENTRY_CHECK are recorded in the attempts table with the
                   Windows output and time; the entry point's program output is shown after its commit.
1.0.1  2026-11-24  fixes after the first real runs:
                   * Advice that is identical to the advice already in use for this step is refused (the manual
                     relay asks again; any other advisor stops the run). In the test run, round 3 received round 1's
                     advice a second time because the reply was delivered twice; nothing caught it.
                   * Failed-test feedback is no longer de-duplicated: identical lines such as
                     'Expected: "Hello, stranger!"' belong to different tests and were being removed, so Pinky lost
                     the expected values. De-duplication now applies only to compile errors (BUILD_FAILED,
                     TEST_BUILD_FAILED). xUnit marker lines with either arrow (down or up, '(pos 7)') are dropped.
                   * --status shows "(finished)" / "(halted: all tries used)" instead of a meaningless next try.
1.0.0  2026-11-24  new. Replaces the execution engine inside the old conductor_main.py / old\execution_engine.py,
                   whose faults were: endless retries when Pinky was unreachable, Gemini's advice read as code,
                   skipped tests counted as a pass, hard-coded namespace/unit type, class-registration errors
                   swallowed, no record of individual tries.
"""

import re
import sys
import json
import time
import shutil
import argparse
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg
from database_manager import DatabaseManager
import test_generator as TG
import windows_verify as WV
import work_order as WO

# (1.7.0) the parts of the engine; every name is still offered here, so other files and the checks see no change
from engine.basics import (UI_ROLES, DEDUPE_KINDS, STEP_DONE, STEP_HALTED, STEP_STOPPED, STEP_NONE,  # noqa: F401
                           STEP_REOPENED, _say, _now_stamp, sha256_text, _stage, program_kind, ui_for)
from engine.pinky_link import _get_json, find_pinky, post_attempt, check_coder_model               # noqa: F401
from engine.feedback import (tidy_feedback, check_code_rules, kind_of, feedback_for_next,            # noqa: F401
                             _feedback_of, _MAIN_METHOD, _TOP_LEVEL_HINT)
from engine.advice import (ADVICE_REPLY_NAME, ADVICE_MAX_CHARS, ADVICE_SYSTEM, ADVICE_MAX_LINES,     # noqa: F401
                           same_advice, ManualAdvisor, advice_from_reply, GeminiAdvisor,
                           build_advice_request, AdviceSteps)
from engine.blame import BLAME_KINDS, crash_class, blame_class, BlameSteps                           # noqa: F401
from engine.finish import FinishSteps                                                               # noqa: F401
from engine.status import show_status                                                               # noqa: F401
from engine.model_switch import switch_model, check_worker, log_switch                               # noqa: F401
import model_profiles as MP

ENGINE_VERSION = "1.9.0"


class RunEngine(AdviceSteps, BlameSteps, FinishSteps):
    """One project, one step, one try at a time. (1.7.0) The advice, blame and finishing steps live in
    engine/advice.py, engine/blame.py and engine/finish.py; they are part of this class."""

    def __init__(self, db: DatabaseManager, hosts=None, port: int = cfg.PINKY_PORT,
                 advisor=None, force_code: str = "", verifier=None,
                 probe_timeout: float = cfg.HEARTBEAT_PING_TIMEOUT,
                 attempt_timeout: float = cfg.LONG_READ_SOCKET_TIMEOUT, run_mode: str = "auto",
                 ask: Callable[[str], str] = input, model_check: Optional[Callable[[], Tuple[bool, str]]] = None,
                 coder_profile=None):
        self.db = db
        self.hosts = tuple(hosts) if hosts else tuple(cfg.PINKY_HOSTS)
        self.port = port
        self.advisor = advisor or ManualAdvisor(cfg.TOOLS_DIR)
        self.force_code = force_code or ""
        self.verifier = verifier or WV.verify          # Windows check (replaceable for testing)
        self.probe_timeout = probe_timeout
        self.attempt_timeout = attempt_timeout
        # replaceable for testing
        self.find = find_pinky
        self.post = post_attempt
        self.run_mode = run_mode            # "ask": Enter before a program's check run; "auto": no question
        self.ask = ask
        self._advice_stop_reason = ""
        self.model_check = model_check      # (1.8.0) None = no model check (e.g. the checks' fake Pinky)
        self.coder_profile = coder_profile or cfg.CODER_PROFILE     # (1.9.0) the coder's model and settings

    # ------------------------------------------------------------------ project folders
    def project_paths(self, project: Dict[str, Any]) -> Dict[str, Path]:
        root = Path(project["root_path"])
        paths = {"root": root, "src": root / "src", "staging": root / "staging"}
        for p in paths.values():
            p.mkdir(parents=True, exist_ok=True)
        return paths

    def retry_step(self, step_id: int) -> None:
        """User decision after a halt: fresh counters, old advice no longer applies. History is kept."""
        step = self.db.get_step(step_id)
        if step is None:
            raise ValueError(f"No step {step_id}.")
        if step["status"] == "IN_PROGRESS":
            raise ValueError(f"Step {step_id} is running.")
        self.db.retry_step(step_id)
        self._set_advice_marker(step_id, 0, 0)
        self.db.log_execution_event(step["project_id"], step_id, "USER", "LAPTOP", "RETRY_STEP",
                                    description="User gave the step a fresh set of tries.")

    # ------------------------------------------------------------------ housekeeping at start
    def recover(self, project_id: int) -> None:
        """A run that was killed may leave a step IN_PROGRESS or a try RUNNING. Put them right (not counted)."""
        for s in self.db.recover_orphaned_in_progress_steps(project_id):
            _say(f"[recovery] step {s['step_id']} '{s['step_name']}' was left running; it is waiting again.")
        with self.db.get_connection() as conn:
            rows = conn.execute(
                "SELECT a.attempt_id FROM attempts a JOIN pipeline_queue p ON a.step_id = p.step_id "
                "WHERE p.project_id = ? AND a.status = 'RUNNING';", (project_id,)).fetchall()
        for r in rows:
            self.db.finish_attempt(r["attempt_id"], "INFRA_ERROR",
                                   failure_summary="INTERRUPTED: the conductor stopped before this try finished.")

    # ------------------------------------------------------------------ the request
    def context_for(self, project_id: int, step: Dict[str, Any], src: Path,
                    leave_out_ui: bool = False) -> Tuple[List[Dict[str, str]], str]:
        """The committed files (sent as read-only context) and the EXISTING TYPES text.

        With a work order: the exact public signatures of the classes it uses, read from their committed code
        (work_order.connection_points). Raises RuntimeError('PLAN_MISMATCH: ...') when plan and code disagree.
        leave_out_ui (a logic class of a winforms program): committed window parts are not sent along, because the
        logic class is built as plain net8.0, where Windows Forms code does not compile."""
        files, sigs = [], []
        committed: Dict[str, Dict[str, str]] = {}
        own = (step.get("filename") or "").lower()
        ui_classes = set()
        if leave_out_ui:
            for s in self.db.get_project_steps(project_id):
                if str((s.get("work_order") or {}).get("role") or "").lower() in UI_ROLES \
                        or s.get("unit_type") == "ENTRY_POINT":
                    ui_classes.add(s.get("class_name") or s.get("step_name"))
            used_ui = sorted({u.get("class") for u in (step.get("work_order") or {}).get("uses", [])} & ui_classes)
            if used_ui:
                raise RuntimeError(f"PLAN_MISMATCH: the logic class {step.get('class_name')} uses the window part(s) "
                                   f"{', '.join(used_ui)}. Logic must not depend on the window (design rule 1); fix the "
                                   "plan (ingest again). Pinky was not asked.")
        for c in self.db.get_all_project_classes(project_id):
            if c["status"] != "COMMITTED" or c["file_path"].lower() == own:
                continue
            if c["class_name"] in ui_classes:
                continue
            path = src / c["file_path"]
            if not path.exists():
                raise RuntimeError(f"Committed class '{c['class_name']}' is missing its file {path}.")
            code = path.read_text(encoding="utf-8", errors="replace")
            files.append({"filename": c["file_path"], "code": code})
            sigs.append(f"{c['unit_type'].lower()} {c['namespace']}.{c['class_name']}  (file {c['file_path']})")
            committed[c["class_name"]] = {"code": code, "filename": c["file_path"], "namespace": c["namespace"],
                                          "unit_type": c["unit_type"]}
        wo = step.get("work_order") or {}
        if not wo:
            return files, "\n".join(sigs)
        text, problems = WO.connection_points(wo, committed)
        if problems:
            raise RuntimeError("PLAN_MISMATCH: the work order and the committed code disagree:\n  - "
                               + "\n  - ".join(problems)
                               + "\nFix the plan (ingest again) or the committed class; Pinky was not asked.")
        return files, text

    @staticmethod
    def prompt_for(step: Dict[str, Any]) -> str:
        """With a work order: the prompt assembled in work_order.py's fixed layout; else the stored text."""
        wo = step.get("work_order") or {}
        return WO.render_prompt(wo) if wo else step["spec_prompt"]

    def test_file_for(self, step: Dict[str, Any]) -> Tuple[str, str]:
        if step["unit_type"] == "ENTRY_POINT" or not step.get("test_cases"):
            return "", ""
        code = TG.generate_test_file(step["class_name"], step.get("namespace") or "", step["test_cases"])
        return code, f"{step['class_name']}Tests.cs"

    def expected_output_for(self, project_id: int, step: Dict[str, Any]) -> Tuple[List[str], Optional[List[str]]]:
        """The entry point's expected console lines (its work order) and their times (from the timeline held by
        the class that carries it). Times are None when they cannot be matched line for line."""
        wo = step.get("work_order") or {}
        lines = [str(x) for x in (wo.get("expected_output_lines") or [])] if step["unit_type"] == "ENTRY_POINT" else []
        if not lines:
            return [], None
        for s in self.db.get_project_steps(project_id):
            timeline = (s.get("work_order") or {}).get("expected_timeline") or []
            pairs = [(str(t.get("console_log", "")).strip(), str(t.get("time", "")).strip())
                     for t in timeline if isinstance(t, dict) and str(t.get("console_log", "")).strip()]
            if pairs and [x for x, _ in pairs] == [x.strip() for x in lines]:
                return lines, [t for _, t in pairs]
        return lines, None

    # ------------------------------------------------------------------ one step
    def run_one_step(self, project_id: int) -> str:
        project = self.db.get_project(project_id=project_id)
        paths = self.project_paths(project)

        host, why = self.find(self.hosts, self.port, self.probe_timeout)
        if host is None:
            _say(f"\n[STOP] {why}")
            _say("Nothing was counted. Check that the pinky-worker service is running, then run again.")
            return STEP_STOPPED
        if host != getattr(self, "_announced_host", None):
            _say(f"Pinky answered at {host}:{self.port}.")
            self._announced_host = host

        step = self.db.get_next_pending_step(project_id)          # marks it IN_PROGRESS
        if step is None:
            return STEP_NONE
        sid = step["step_id"]
        if not step.get("class_name"):
            step["class_name"] = step["step_name"]
        if not step.get("filename"):
            step["filename"] = f"{step['class_name']}.cs"

        _say("")
        _say("-" * 70)
        _say(f"STEP {sid}: '{step['step_name']}'  ({step['unit_type']} {step['class_name']}, file {step['filename']})")
        _say("-" * 70)

        kind_of_program = program_kind(step, project)
        ui = ui_for(step, kind_of_program)
        try:
            if kind_of_program not in cfg.SUPPORTED_APP_KINDS:
                raise RuntimeError(f"UNSUPPORTED_APP_KIND: this is a '{kind_of_program}' program; the orchestrator can build "
                                   f"{', '.join(cfg.SUPPORTED_APP_KINDS)} programs only. Pinky was not asked.")
            context_files, signatures = self.context_for(project_id, step, paths["src"],
                                                         leave_out_ui=(kind_of_program == "winforms" and not ui))
            test_code, test_filename = self.test_file_for(step)
            if ui and test_code:
                _say("Note: a window part is build-only; its test cases are not used.")
                test_code, test_filename = "", ""
            prompt = self.prompt_for(step)
            expected_lines, expected_times = self.expected_output_for(project_id, step)
        except Exception as e:
            self.db.abort_current_step(sid)
            self.db.log_execution_event(project_id, sid, "LAPTOP", "USER", "STEP_DEFINITION_ERROR",
                                        description=str(e))
            _say(f"[STOP] The step cannot be sent: {e}\nNothing was counted.")
            return STEP_STOPPED
        if ui:
            _say(f"Program kind: {kind_of_program}. Window part: built as {cfg.TARGET_FRAMEWORK}{cfg.WINDOWS_TFM_SUFFIX} "
                 "(build only on Pinky; built" + (" and RUN once - a window will open -" if step["unit_type"] == "ENTRY_POINT"
                                                  else "") + " on Windows).")
        elif kind_of_program != "console":
            _say(f"Program kind: {kind_of_program}. Logic class: plain {cfg.TARGET_FRAMEWORK} with its tests.")
        if test_code:
            _say(f"Tests: {len(step['test_cases'])} test cases -> {test_filename}")
        else:
            _say("Tests: none for this step (entry point, window part or no test cases).")
        if expected_lines:
            _say(f"Expected run: {len(expected_lines)} console lines"
                 + (f", each at its timeline time +/- {cfg.PROGRAM_TIMING_TOLERANCE} s." if expected_times
                    else " (times could not be matched to the timeline: lines only)."))
        if context_files:
            _say(f"Context: {len(context_files)} finished class file(s) sent along.")
        if step.get("work_order"):
            used = [u["class"] for u in step["work_order"].get("uses", [])]
            _say(f"Work order: {len(step['work_order'].get('members', []))} member(s); connection points read from "
                 f"the committed code of: {', '.join(used) or 'none (uses no other class)'}.")

        # (1.6.0) re-check: the entry point's last counted-or-not try found a fault in ANOTHER class, which has been
        # fixed since. The entry point's own code was not at fault, so it is checked again as it is (no Pinky).
        recheck: Optional[Dict[str, Any]] = None
        if step["unit_type"] == "ENTRY_POINT" and not self.force_code:
            history = [a for a in self.db.get_attempts(sid) if a["status"] != "INFRA_ERROR"]
            if history and history[-1]["status"] == "NOT_COUNTED" and (history[-1].get("code_returned") or "").strip():
                recheck = history[-1]

        while True:
            pos = self.db.get_attempt_position(sid)
            rnd, tr = pos["round_no"], pos["try_no"]

            # ---- start of a later round: advice is needed first --------------------------------------
            guidance = ""
            if rnd > 1:
                guidance = self._advice_for_round(sid, rnd) or ""
                if not guidance:
                    self._advice_stop_reason = ""
                    guidance = self._ask_for_advice(project_id, step, rnd - 1)
                    if guidance is None:
                        self.db.abort_current_step(sid)
                        why = self._advice_stop_reason or "stopped while waiting for advice."
                        _say(f"[STOP] No advice: {why}")
                        _say("Nothing was counted. The step is waiting again; the next run asks for the advice again.")
                        return STEP_STOPPED

            # ---- previous code and error (not on the very first try of a fresh cycle) ----------------
            prev_code = prev_error = ""
            if not (rnd == 1 and tr == 1):
                last = self.db.get_last_failed_attempt(sid)
                if last:
                    prev_code = last.get("code_returned") or ""
                    prev_error = feedback_for_next(last)

            payload = {
                "attempt_id": "",
                "language": step.get("language") or "csharp",
                "unit_type": step["unit_type"],
                "class_name": step["class_name"],
                "namespace": step.get("namespace") or "",
                "filename": step["filename"],
                "prompt": prompt,
                "previous_code": prev_code,
                "last_error": prev_error,
                "guidance": guidance,
                "dependency_signatures": signatures,
                "context_files": context_files,
                "packages": [],
                "test_code": test_code,
                "test_filename": test_filename,
                "target_framework": cfg.TARGET_FRAMEWORK,
                "round_no": rnd,
                "try_no": tr,
            }
            if ui:
                payload["ui_framework"] = ui
            if self.force_code:
                payload["code_override"] = self.force_code
            payload.update(self.coder_profile.pinky_fields())     # (1.9.0) the model and its settings (CR 53)
            # the model's COMPLETE instructions come from the language pack (1.6.0; Pinky has none of its own)
            WO.add_model_texts(payload)
            label = f"round {rnd}/{pos['max_rounds']}, try {tr}/{pos['tries_per_round']}"
            if recheck is not None:
                again = recheck
                recheck = None
                attempt_id = self.db.start_attempt(
                    sid, rnd, tr, f"(re-check on Windows of the code from attempt {again['attempt_id']}; "
                                  "no request was sent to Pinky)", "", "", "")
                _say(f"\n[{label}] re-check: the fault found in the last run belonged to another class, which has "
                     "been fixed since. This class's code is unchanged, so it is checked again as it is (Pinky is "
                     "not asked).")
                started = time.time()
                resp = {"status": "SUCCESS", "code": again["code_returned"], "stage_reached": "BUILD",
                        "model_name": "(re-check, no AI)", "worker_version": "conductor", "message": "re-check"}
            else:
                attempt_id = self.db.start_attempt(sid, rnd, tr, WO.model_texts_record(payload), prev_code,
                                                   prev_error, guidance)
                resp = None
            payload["attempt_id"] = f"s{sid}-r{rnd}-t{tr}-a{attempt_id}"

            if resp is None:
                _say(f"\n[{label}] sending to Pinky{' (advice included)' if guidance else ''}"
                     f"{' (FORCED CODE, no AI)' if self.force_code else ''} ...")
                started = time.time()
            try:
                if resp is None:
                    resp = self.post(host, self.port, payload, self.attempt_timeout)
            except KeyboardInterrupt:
                self.db.finish_attempt(attempt_id, "INFRA_ERROR",
                                       failure_summary="STOPPED_BY_USER: Ctrl+C while waiting for Pinky.")
                self.db.abort_current_step(sid)
                _say("\n[STOP] Stopped with Ctrl+C. This try is not counted. Pinky may still finish the try it "
                     "was working on; if the next run says Pinky is busy, wait a few minutes.")
                return STEP_STOPPED
            secs = time.time() - started

            status = resp.get("status")
            kind = resp.get("error_kind") or ""
            t = resp.get("timings_ms") or {}
            common = dict(
                stage_reached=_stage(resp.get("stage_reached")),
                code_returned=resp.get("code") or "",
                tests_used=test_code,
                build_output=resp.get("build_output") or "",
                test_output=resp.get("test_output") or "",
                tests_passed=int(resp.get("tests_passed") or 0),
                tests_failed=int(resp.get("tests_failed") or 0),
                generation_ms=int(t.get("generation") or 0),
                build_ms=int(t.get("build") or 0),
                test_ms=int(t.get("test") or 0),
                model_name=resp.get("model_name") or "",
                worker_version=resp.get("worker_version") or "",
                model_profile="" if resp.get("worker_version") == "conductor" else self.coder_profile.name,
                model_settings=({} if resp.get("worker_version") == "conductor"
                                else self.coder_profile.settings()),
            )

            # ---- machinery problem: record, do not count, stop -----------------------------------------
            if status == "INFRA_ERROR":
                self.db.finish_attempt(attempt_id, "INFRA_ERROR",
                                       failure_summary=f"{kind}: {resp.get('message', '')}", **common)
                self.db.abort_current_step(sid)
                self.db.log_execution_event(project_id, sid, "PINKY", "LAPTOP", "INFRA_ERROR",
                                            payload_json={"kind": kind, "attempt_id": attempt_id},
                                            description=str(resp.get("message", ""))[:500])
                _say(f"[STOP] Machinery problem ({kind}) after {secs:.0f} s: {resp.get('message', '')}")
                _say("This try is NOT counted. The step is waiting again. Fix the cause, then run again.")
                return STEP_STOPPED

            # ---- Pinky says the code is good: the conductor's own checks ------------------------------
            if status == "SUCCESS":
                problem = check_code_rules(common["code_returned"], step["unit_type"], step["class_name"])
                if not problem and step.get("work_order"):
                    missing = WO.missing_members(step["work_order"], common["code_returned"])
                    if missing:
                        problem = ("The file does not declare these public members of the work order: "
                                   + "; ".join(missing) + ". Declare every listed member with exactly that signature.")
                if problem:
                    common["stage_reached"] = "RULE_CHECK"
                    summary = f"RULE_CHECK: {problem}"
                    feedback = problem
                    kind = "RULE_CHECK"
                else:
                    tests = (f", tests {common['tests_passed']} passed" if resp.get("tests_run") else "")
                    built = " (build only)" if ui else ""
                    _say(f"[{label}] Pinky: SUCCESS after {secs:.0f} s{tests}{built}. Checking on Windows"
                         + (" (a window will open) ..." if ui and step["unit_type"] == "ENTRY_POINT" else " ..."))
                    extra: Dict[str, Any] = {}
                    if ui:
                        extra.update(ui=ui, namespace=step.get("namespace") or "")
                    if expected_lines:
                        extra.update(expected_lines=expected_lines, expected_times=expected_times)
                    if self.run_mode == "ask" and step["unit_type"] == "ENTRY_POINT":
                        extra["before_run"] = (lambda times=expected_times: self.confirm_run(step, times, ui))
                    wv = self.verifier(step["unit_type"], step["filename"], common["code_returned"], context_files,
                                       test_code, test_filename, label=f"s{sid}_r{rnd}_t{tr}_a{attempt_id}", **extra)
                    win_run = ""
                    if wv.get("run_output") or wv.get("run_exit_code") is not None:
                        shown = wv.get("run_timed_output") or wv.get("run_output") or ""
                        win_run = f"PROGRAM OUTPUT (exit code {wv.get('run_exit_code')}):\n{shown}"
                    common.update(windows_build_output=wv.get("build_output") or "",
                                  windows_test_output=(wv.get("test_output") or "") + (("\n" + win_run) if win_run else ""),
                                  windows_ms=int(wv.get("ms") or 0))
                    wstatus = wv.get("status")
                    if wstatus == "INFRA_ERROR" and wv.get("kind") == "RUN_DECLINED":
                        common["stage_reached"] = _stage(wv.get("stage"))
                        self.db.finish_attempt(attempt_id, "INFRA_ERROR",
                                               failure_summary="RUN_DECLINED: you chose not to run the program now.",
                                               **common)
                        self.db.abort_current_step(sid)
                        self.db.log_execution_event(project_id, sid, "USER", "LAPTOP", "RUN_DECLINED",
                                                    payload_json={"attempt_id": attempt_id},
                                                    description="User stopped before the program's check run.")
                        _say("[STOP] You chose not to run the program now. Nothing was counted; the step is waiting.")
                        _say(f"Run again when you are ready:  python run_engine.py --project {project['project_name']}")
                        return STEP_STOPPED
                    if wstatus == "INFRA_ERROR":
                        common["stage_reached"] = _stage(wv.get("stage"))
                        self.db.finish_attempt(attempt_id, "INFRA_ERROR",
                                               failure_summary=f"{wv.get('kind')}: {wv.get('message')}", **common)
                        self.db.abort_current_step(sid)
                        self.db.log_execution_event(project_id, sid, "LAPTOP", "LAPTOP", "INFRA_ERROR",
                                                    payload_json={"kind": wv.get("kind"), "attempt_id": attempt_id,
                                                                  "where": "WINDOWS"},
                                                    description=str(wv.get("message"))[:500])
                        _say(f"[STOP] Machinery problem on Windows ({wv.get('kind')}): {wv.get('message')}")
                        _say("This try is NOT counted. The step is waiting again. Fix the cause, then run again.")
                        return STEP_STOPPED
                    if wstatus == "PASSED":
                        common["stage_reached"] = _stage(wv.get("stage"))
                        self.db.finish_attempt(attempt_id, "PASSED", failure_summary="", **common)
                        self._commit(project, paths, step, common["code_returned"], attempt_id)
                        app = self.publish_program(project, paths, step, wv) if step["unit_type"] == "ENTRY_POINT" else None
                        _say(f"[{label}] PASSED on Windows too ({wv.get('ms', 0) / 1000:.0f} s): {wv.get('message')}")
                        if step["unit_type"] == "ENTRY_POINT":
                            lines = (wv.get("run_timed_output") or wv.get("run_output") or "").strip().splitlines()
                            _say(f"Program output ({len(lines)} lines{', first 15 shown' if len(lines) > 15 else ''}):")
                            for ln in lines[:15]:
                                _say("    " + ln)
                        _say(f"[DONE] Step {sid} '{step['step_name']}' committed to {paths['src'] / step['filename']}")
                        if app:
                            _say(f"The checked program is in {app}. Start it yourself with:  {app / 'run_program.bat'}")
                        return STEP_DONE
                    # Windows says the code is wrong: a normal failed try
                    common["stage_reached"] = _stage(wv.get("stage"))
                    kind = wv.get("kind") or "WINDOWS_FAILED"
                    summary = f"{kind}: {wv.get('message')}"
                    feedback = wv.get("feedback") or wv.get("message") or "The Windows check failed."
                    # (1.6.0) blame the right class: a fault found in the entry point's run may belong elsewhere
                    if step["unit_type"] == "ENTRY_POINT" and kind in BLAME_KINDS:
                        steps = self.db.get_project_steps(project_id)
                        target, why = blame_class(kind, wv, steps, step["class_name"])
                        tstep = next((s for s in steps if (s.get("class_name") or s.get("step_name")) == target), None)
                        if tstep is not None and tstep["step_id"] != sid and tstep.get("status") == "COMPLETED":
                            return self._fault_elsewhere(project, paths, step, attempt_id, common, tstep, why,
                                                         kind, summary, feedback, label, secs)
            else:
                summary = f"{kind}: {resp.get('message', '')}"
                feedback = resp.get("feedback_text") or resp.get("message") or "The attempt failed."

            # ---- the code failed: count it -----------------------------------------------------------
            self.db.finish_attempt(attempt_id, "FAILED", failure_summary=summary + "\n\n" + feedback, **common)
            short = tidy_feedback(feedback, dedupe=kind in DEDUPE_KINDS)
            first = short.splitlines()[0] if short else ""
            _say(f"[{label}] FAILED after {secs:.0f} s ({summary.split(':')[0]}): {first}")
            round_over = self.db.increment_pinky_retry(sid, short)
            if not round_over:
                continue
            out_of_rounds = self.db.increment_cloud_retry(sid, short)   # halts the step when True
            if out_of_rounds:
                used = self.db.count_code_attempts(sid)
                self.db.log_execution_event(project_id, sid, "LAPTOP", "USER", "HALTED_TRIAGE",
                                            description=f"All tries used ({used}). Waiting for the user.")
                _say("")
                _say("=" * 70)
                _say(f"  [HALTED] Step {sid} '{step['step_name']}': all {used} tries used. Your turn.")
                _say(f"  See every try:   python run_engine.py --project {project['project_name']} --status")
                _say(f"  Fresh 9 tries:   python run_engine.py --project {project['project_name']} --retry-step {sid}")
                _say("=" * 70)
                return STEP_HALTED
            _say(f"Round {rnd} used up: advice is needed before round {rnd + 1}.")

    # ------------------------------------------------------------------ several steps
    def run_project(self, project_id: int, only_one: bool = False) -> str:
        if self.model_check is not None and not self.force_code:      # (1.8.0) before step 1 (CR 45)
            ok, message = self.model_check()
            if not ok:
                _say(f"\n[STOP] Model check: {message}")
                _say("Nothing was sent to Pinky and nothing was counted.")
                return STEP_STOPPED
            _say(f"Model check: {message}")
        self.recover(project_id)
        done = 0
        while True:
            result = self.run_one_step(project_id)
            if result == STEP_DONE:
                done += 1
                if only_one:
                    break
                continue
            if result == STEP_REOPENED and not only_one:
                continue                                  # (1.6.0) the class at fault is next in line
            break
        summary = self.db.get_pipeline_summary(project_id)
        counts = summary["status_counts"]
        _say("")
        _say(f"Run finished: {done} step(s) completed in this run. Project now: "
             + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
        if result == STEP_NONE:
            if counts.get("PENDING"):
                _say("Steps are still waiting, but none is ready (an earlier step is not completed).")
            elif not counts.get("HALTED_TRIAGE"):
                _say("All steps are completed.")
        return result


def before_run(coder_profile, hosts) -> Tuple[bool, str]:
    """(1.9.0) Before step 1: Pinky's worker must take the model settings from the conductor, then the model-switch
    step makes Ollama hold exactly the coder profile's model (engine/model_switch.py). Returns (ok, line)."""
    ok, line = check_worker(hosts, cfg.PINKY_PORT, cfg.HEARTBEAT_PING_TIMEOUT + 3.0)
    if not ok:
        return False, line
    _say(line)
    result = switch_model(coder_profile, hosts, cfg.OLLAMA_PORT, cfg.MODEL_CHECK_TIMEOUT, cfg.MODEL_LOAD_TIMEOUT,
                          cfg.MODEL_UNLOAD_TIMEOUT, say=_say)
    log_switch(result.record, result.ok, result.message, "run_engine.py", cfg.TOOLS_DIR)
    return result.ok, result.message


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description="Conductor run engine (milestones 4, 5, 7 and 8).")
    ap.add_argument("--project", required=True, help="project name, e.g. m4_greeter")
    ap.add_argument("--one", action="store_true", help="run one step only")
    ap.add_argument("--status", action="store_true", help="show steps and tries, then exit")
    ap.add_argument("--retry-step", type=int, default=0, help="give a halted step a fresh set of tries")
    ap.add_argument("--host", default="", help="use only this Pinky address")
    ap.add_argument("--force-code", default="", help="TESTING: build this file's code instead of asking the AI")
    ap.add_argument("--advisor", choices=("gemini", "manual"), default="gemini",
                    help="who gives the advice between rounds (default gemini)")
    ap.add_argument("--use", action="append", default=[], metavar="ROLE=PROFILE",
                    help="another model profile for this run (roles: coder, advisor); repeatable")
    args = ap.parse_args(argv[1:])

    try:                                                  # (1.9.0) the model selection for this run
        overrides = MP.parse_use(args.use)
        MP.check_use(cfg.MODEL_PROFILES, overrides, ("coder", "advisor"))
        coder_profile = cfg.MODEL_PROFILES.one("coder", overrides)
        advisor_profile = cfg.MODEL_PROFILES.one("advisor", overrides)
    except MP.ProfileError as e:
        _say(f"[STOP] {e}")
        return 2

    db = DatabaseManager()
    project = db.get_project(project_name=args.project)
    if project is None:
        names = ", ".join(p["project_name"] for p in db.list_selectable_projects()) or "(none)"
        _say(f"No project named '{args.project}'. Projects: {names}")
        _say("Create a test project with:  python add_test_step.py greeter")
        return 2
    pid = project["project_id"]

    if args.status:
        show_status(db, pid)
        return 0

    force_code = ""
    if args.force_code:
        p = Path(args.force_code)
        if not p.is_absolute():
            p = cfg.WORKSPACE_ROOT / p                  # the data folder (CR 21)
        if not p.exists():
            _say(f"--force-code file not found: {p}")
            return 2
        force_code = p.read_text(encoding="utf-8")

    advisor = None
    if args.advisor == "gemini" and not args.retry_step:
        from gemini_client import GeminiError
        try:
            advisor = GeminiAdvisor(profile=advisor_profile)
        except GeminiError as e:
            _say(f"[STOP] The Gemini advisor cannot be used: [{e.kind}] {e.message}")
            _say("Nothing was sent to Pinky. Fix it, or run with --advisor manual.")
            return 1
    hosts = [args.host] if args.host else list(cfg.PINKY_HOSTS)
    engine = RunEngine(db, hosts=[args.host] if args.host else None, force_code=force_code,
                       advisor=advisor if advisor is not None else ManualAdvisor(cfg.TOOLS_DIR),
                       run_mode=cfg.PROGRAM_RUN_MODE, coder_profile=coder_profile,
                       model_check=lambda: before_run(coder_profile, hosts))

    if args.retry_step:
        engine.retry_step(args.retry_step)
        _say(f"Step {args.retry_step} is waiting again with a fresh set of tries (earlier tries are kept).")
        return 0

    if project["project_status"] != "ACTIVE":
        db.update_project_status(pid, "ACTIVE")

    _say(f"Run engine {ENGINE_VERSION}  |  project '{args.project}'  |  rule: "
         f"{cfg.PINKY_TRIES_PER_ROUND} tries x {cfg.MAX_ROUNDS} rounds  |  Pinky: "
         f"{', '.join(engine.hosts)} port {engine.port}")
    _say(f"Advice between rounds: {engine.advisor.name}   |   program check runs: {engine.run_mode}")
    _say(f"Coder profile: {coder_profile.one_line()}")
    if args.advisor == "gemini":
        _say(f"Advisor profile: {advisor_profile.one_line()}")
    if force_code:
        _say(f"TESTING MODE: every try builds the code from {args.force_code} (no AI).")
    result = engine.run_project(pid, only_one=args.one)
    return {STEP_DONE: 0, STEP_NONE: 0, STEP_HALTED: 3, STEP_STOPPED: 1}.get(result, 1)


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("run_engine", lambda: main(sys.argv)))

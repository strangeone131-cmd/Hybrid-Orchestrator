r"""tree_plan.py - plan a project as a TWO-LEVEL TREE (the tree redesign, phase 4; roadmap.md section 39).

VERSION 1.2.0  (2026-12-05, CR 75; 1.1.0 CR 55; needs CR 53's model profiles)

What it does
  Reads a design document, makes the top node, has the maker (Qwen) SPLIT it into parts, checks the split by code,
  shows you the TOP OUTLINE for your A / R, then has the maker SPECIFY every part (checked by code) and the checker
  (Gemma, never the maker) CHECK every part, in batches, until every part has passed or waits for you.
  The tree is kept in data\projects\<project>\tree.db. It writes NOTHING else: not conductor_control.db, not the
  projects' work orders, no code. Building from the tree comes in later phases.

  In PRACTICE MODE (the variable ORCHESTRATOR_PRACTICE names a script in data\practice\) the models are stand-ins
  that answer from the script: nothing is sent to Pinky. Without practice mode it talks to Ollama on Pinky.

Usage (from C:\AI\Orchestrator\code):
    python tree_plan.py DD\alphabet_adder.md --project aa_tree              plan (asks A / R for the top outline)
    python tree_plan.py DD\alphabet_adder.md --project aa_tree --continue   go on with a stopped plan (only then)
    python tree_plan.py --project aa_tree --show                            show the tree and its events
    ... --use local_planner=PROFILE --use checker=PROFILE     choose the profiles for this run
    ... --maker PROFILE --checker PROFILE                     the same, shorter
Which models: NOTHING in the tree code names a model. The maker and the checker are PROFILES from the list
data\model_profiles.json (CR 53): the maker is the local_planner role's profile, the checker the checker role's
profile. A profile holds the model and ALL its settings (window, reply size, thinking, temperature, time limit), so
the checker's thinking, window and temperature are changed in the list, never in code. --use (or --maker/--checker)
picks other profiles for one run. The two must be DIFFERENT MODELS (no model checks its own work; two profiles of
the same model count as the same model), also on --continue.
Model swaps: before the first call and at every batch boundary where the model changes, CR 53's model-switch step
runs (unload the other model, load this profile's model at its window, check that exactly it is loaded). It is
logged in data\tools\model_switch_log.jsonl. If it fails, the run STOPS (nothing counted; go on with --continue).
In practice mode no switch is sent anywhere: the screen only says which profile would be loaded.
Answer to the top outline: A = approve (it is then locked), R = reject (nothing below the top node is stored; for a
new split run the same command again with --continue).
(1.2.0) At the end of the level, rules of the design document that NO part confirmed are listed (the coverage check):
A = fine, no check needed (the level closes), R = something is missing (the level stays open and waits for you).

CHANGELOG
---------
1.2.0  2026-12-05  CR 75: the answer question also serves the coverage check at the level gate (tree/planner 1.4.0):
                   "Rules no part covers" with A = fine / R = missing. Nothing else changed.
1.1.0  2026-12-04  CR 55 (re-based on CR 53's model profiles): the maker and the checker are PROFILES (roles
                   local_planner and checker), chosen with --use ROLE=PROFILE or --maker/--checker PROFILE; their
                   settings come only from the profiles (no hard-coded checker temperature or thinking any more);
                   CR 53's model-switch step runs at every model change (make_clients gives each client its step).
                   Independent review before CR 55: --show of a project without a tree says so and creates nothing
                   (before, it made an empty project folder and tree.db); a design document that is not found is a
                   plain [STOP] before anything is made (before, a Python error after the tree file was made).
1.0.0  2026-12-04  new (first draft, staged but never applied): phase 4 of the tree redesign. Models are a selection (--maker / --checker, defaults
                   from the settings), never named in the tree code (the user's rule, 2026-12-04).
"""

import sys
import argparse
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg                     # noqa: E402
from engine import practice_link                   # noqa: E402
import model_profiles as _MP                       # noqa: E402
from local_planner_client import LocalPlannerClient, PlannerError  # noqa: E402
from tree.storage import TreeStore                 # noqa: E402
from tree.planner import TreePlanner               # noqa: E402

TREE_VERSION = "1.1.0"
ROLES_USED = ("local_planner", "checker")      # --use may name only these


def tree_path(project: str) -> Path:
    return cfg.PROJECTS_DIR / project / "tree.db"


def find_design(name: str) -> Path:
    p = Path(name)
    for c in (p, cfg.WORKSPACE_ROOT / p, cfg.DD_DIR / p.name):
        if c.is_file():
            return c
    raise FileNotFoundError(f"design document not found: {name} (looked in the data folder and data\\DD)")


def choose_profiles(use=None, maker: str = "", checker: str = ""):
    """The maker and checker PROFILES for this run: --use / --maker / --checker, else the roles' defaults in the
    list. Raises model_profiles.ProfileError with a plain message."""
    overrides = _MP.parse_use(use)
    for role, name in (("local_planner", maker), ("checker", checker)):
        if name.strip():
            if role in overrides:
                raise _MP.ProfileError(f"The {('maker' if role == 'local_planner' else 'checker')} is chosen twice "
                                       f"(--use {role}=... and --{'maker' if role == 'local_planner' else 'checker'}).")
            overrides[role] = [name.strip()]
    _MP.check_use(cfg.MODEL_PROFILES, overrides, ROLES_USED)
    if not (overrides.get("checker") or cfg.MODEL_PROFILES.roles.get("checker")):
        raise _MP.ProfileError(f"The list {cfg.MODEL_PROFILES_PATH} has no checker role. Add  \"checker\": \"<profile>\"  "
                               "to its roles, or choose one for this run with --checker PROFILE.")
    return (cfg.MODEL_PROFILES.one("local_planner", overrides), cfg.MODEL_PROFILES.one("checker", overrides))


def switch_step(profile, say=print):
    """CR 53's model-switch step for one profile, as a function the planner calls at a model change.
    Raises PlannerError(MODEL_SWITCH) to stop the run (a machine stop: nothing is counted)."""
    def step():
        if practice_link.is_on():
            say(f"  [PRACTICE] model switch to {profile.name} ({profile.model}, window {profile.num_ctx}) - "
                "nothing is sent")
            return
        from engine.model_switch import switch_model, log_switch
        result = switch_model(profile, cfg.PINKY_HOSTS, cfg.OLLAMA_PORT, cfg.MODEL_CHECK_TIMEOUT,
                              cfg.MODEL_LOAD_TIMEOUT, cfg.MODEL_UNLOAD_TIMEOUT, say=say)
        log_switch(result.record, result.ok, result.message, "tree_plan.py", cfg.TOOLS_DIR)
        if not result.ok:
            raise PlannerError("MODEL_SWITCH", result.message)
        say(f"  Model switch: {result.message}")
    return step


def make_clients(project: str, maker_profile, checker_profile):
    """The ONE place where a chosen profile becomes a client, with its model-switch step."""
    log = cfg.PROJECTS_DIR / project / "prompts" / "tree_log.jsonl"
    maker = LocalPlannerClient(profile=maker_profile, log_path=log)
    checker = LocalPlannerClient(profile=checker_profile, log_path=log)
    maker.switch_step = switch_step(maker_profile)
    checker.switch_step = switch_step(checker_profile)
    return maker, checker


def ask_user(text: str) -> bool:
    question = ("Rules no part covers: A = fine, no check needed, R = something is missing: " if text == "coverage"
                else "Approve this top outline? A = approve, R = reject: ")       # (1.2.0) the coverage check
    while True:
        a = input(question).strip().upper()
        if a in ("A", "R"):
            return a == "A"


def show(store: TreeStore, say=print) -> None:
    top = store.root()
    if top is None:
        say("(no tree yet)")
        return

    def walk(node, indent):
        row = store.row(node["id"])
        say(f"{indent}{node['id']} {node['name']} [{node['kind']}] {row['status']} (tries {row['tries']})")
        for k in store.children(node["id"]):
            walk(k, indent + "    ")
    walk(top, "")
    say("Registry: " + store.registry_summary(2000))
    say("Events:")
    for e in store.events():
        say(f"  {e['n']:>3} {e['node']:<6} {e['station']:<10} {e['outcome']:<9} {e['model']:<14} "
            f"{e['reason_code']:<17} {e['detail'][:90]}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Plan a project as a two-level tree (phase 4).")
    ap.add_argument("design", nargs="?", help="the design document, e.g. DD\\alphabet_adder.md")
    ap.add_argument("--project", required=True)
    ap.add_argument("--continue", dest="go_on", action="store_true", help="go on with a stopped plan")
    ap.add_argument("--show", action="store_true", help="only show the tree and its events")
    ap.add_argument("--use", action="append", metavar="ROLE=PROFILE",
                    help="choose a profile for one run: local_planner (the maker) or checker")
    ap.add_argument("--maker", default="", help="the maker's profile for this run (= --use local_planner=PROFILE)")
    ap.add_argument("--checker", default="", help="the checker's profile for this run (= --use checker=PROFILE)")
    args = ap.parse_args(argv[1:] if argv else None)
    print(f"tree_plan {TREE_VERSION}   project {args.project}   tree {tree_path(args.project)}")
    if practice_link.is_on():
        print(f"PRACTICE MODE: the models answer from {practice_link.script_path()} - nothing is sent to Pinky.")
    if args.show:
        if not tree_path(args.project).is_file():            # (review fix) look only: create nothing
            print(f"(no tree yet for the project {args.project})")
            return 0
        show(TreeStore(tree_path(args.project)))
        return 0
    if not args.design:
        print("[STOP] Name the design document (or use --show).")
        return 1
    try:
        design = find_design(args.design)                     # (review fix) before anything is made
    except FileNotFoundError as e:
        print(f"[STOP] {e}")
        return 1
    try:
        maker_profile, checker_profile = choose_profiles(args.use, args.maker, args.checker)
    except _MP.ProfileError as e:
        print(f"[STOP] {e}")
        return 1
    if maker_profile.model == checker_profile.model:
        print(f"[STOP] The maker ({maker_profile.name}) and the checker ({checker_profile.name}) are both "
              f"{maker_profile.model}. No model checks its own work: choose two different models.")
        return 1
    store = TreeStore(tree_path(args.project))
    maker, checker = make_clients(args.project, maker_profile, checker_profile)
    print(f"Maker:   {maker_profile.one_line()}")
    print(f"Checker: {checker_profile.one_line()}")
    planner = TreePlanner(store, maker, checker, design.name, design.read_text(encoding="utf-8"), ask_user)
    result = planner.run(go_on=args.go_on)
    print()
    print(f"RESULT: {result['result']} - {result['message']}  (model swaps: {result['swaps']})")
    show(store)
    return 0 if result["result"] == "PASSED" else 1


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("tree_plan", main))

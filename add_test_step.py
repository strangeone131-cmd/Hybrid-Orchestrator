r"""add_test_step.py - creates small hand-written test projects for the run engine (milestone 4).

VERSION 1.0.2  (harness -> orchestrator, CR 48; 1.0.1 help text for the new folder layout, CR 22; milestone 4 of the rebuild)

No Gemini is involved: the steps below are written by hand in the same form Gemini will deliver them in
milestone 6 (class name, namespace, unit type, file name, detailed prompt, test cases).

Usage (from C:\AI\Orchestrator\code):
    python add_test_step.py greeter     project m4_greeter: one class (Greeter) with 5 test cases; Pinky's AI writes it
    python add_test_step.py hello       project m4_hello: Greeter (with tests), then the entry point Program,
                                        which uses Greeter. Shows the finished Greeter being sent along as context.
    python add_test_step.py broken      project m4_broken: the Greeter step, plus the file tools\m4_broken_greeter.cs.
                                        Run it with --force-code tools\m4_broken_greeter.cs to force 9 failures.
    python add_test_step.py badname     project m4_badname: a step whose class name has a space in it. Pinky must
                                        refuse it as a machinery problem (BAD_REQUEST): recorded, NOT counted.
    add  --replace  to throw away an existing test project of that name and start it again (its src folder is
    copied to backups\ first).
    python add_test_step.py list        shows the projects in the database

CHANGELOG
---------
1.0.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.0  2026-11-24  new.
"""

import sys
import shutil
import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg
from database_manager import DatabaseManager
import test_generator as TG

HELPER_VERSION = "1.0.2"

GREETER_PROMPT = """Write the class Greeter.

Public members (exactly these):
  public string Greet(string? name)

Behaviour:
  - If name is null, empty or only spaces, return "Hello, stranger!"
  - Otherwise return "Hello, " + the name with leading and trailing spaces removed + "!"
Example: Greet("Ann") returns "Hello, Ann!"; Greet("  Bob ") returns "Hello, Bob!"; Greet(null) returns "Hello, stranger!"
Do not read from or write to the console."""

PROGRAM_PROMPT = """Write the program's entry point class Program.

It must contain exactly one method: public static void Main(string[] args)

Behaviour:
  - Create one Greeter (it already exists in the namespace HelloApp; do not write it again).
  - Print the result of Greet("world") on its own line, 10 times.
  - Wait 1 second (1000 milliseconds) after each line, using System.Threading.Thread.Sleep.
  - Then end normally. Do not wait for a key press."""

BROKEN_GREETER = """namespace HelloApp;

// Deliberately broken (milestone 4 counting test): does not trim, and treats null/empty/spaces wrongly.
public class Greeter
{
    public string Greet(string? name)
    {
        return "Hello, " + name + "!";
    }
}
"""


def greeter_step(namespace: str = "HelloApp") -> dict:
    return {
        "step_order": 1, "step_name": "Greeter", "description": "Greets a person by name.",
        "spec_prompt": GREETER_PROMPT, "class_name": "Greeter", "namespace": namespace,
        "filename": "Greeter.cs", "unit_type": "CLASS", "language": "csharp",
        "test_cases": TG.GREETER_TEST_CASES,
    }


def scenario_steps(name: str) -> list:
    if name in ("greeter", "broken"):
        return [greeter_step()]
    if name == "hello":
        return [greeter_step(), {
            "step_order": 2, "step_name": "Program", "description": "Entry point: prints the greeting 10 times.",
            "spec_prompt": PROGRAM_PROMPT, "class_name": "Program", "namespace": "HelloApp",
            "filename": "Program.cs", "unit_type": "ENTRY_POINT", "language": "csharp", "test_cases": [],
        }]
    if name == "badname":
        step = greeter_step()
        step.update({"step_name": "Bad Name", "class_name": "Bad Name", "filename": "BadName.cs",
                     "test_cases": []})   # no tests, so the request really reaches Pinky
        return [step]
    raise SystemExit(f"Unknown scenario '{name}'. Choose: greeter, hello, broken, badname, list")


def create(db: DatabaseManager, scenario: str, replace: bool) -> int:
    pname = f"m4_{scenario}"
    root = cfg.PROJECTS_DIR / pname
    steps = scenario_steps(scenario)
    existing = db.get_project(project_name=pname)
    if existing and not replace:
        print(f"Project '{pname}' already exists (id {existing['project_id']}). "
              f"Add --replace to start it again, or run it:  python run_engine.py --project {pname}")
        return existing["project_id"]

    if existing:
        pid = existing["project_id"]
        src = Path(existing["root_path"]) / "src"
        if src.exists() and any(src.iterdir()):
            stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
            dest = cfg.BACKUPS_DIR / f"{stamp}_{pname}_src"
            shutil.copytree(src, dest)
            shutil.rmtree(src)
            print(f"Old src folder copied to {dest} and emptied.")
        info = db.replace_pipeline_steps(pid, steps)
        ids = info["new_step_ids"]
        print(f"Replaced {info['removed_steps']} old step(s) and {info['removed_classes']} class record(s). "
              f"Database snapshot: {info['snapshot_path']}")
        db.update_project_status(pid, "ACTIVE")
    else:
        pid = db.create_project(pname, str(root), description=f"Milestone 4 test project ({scenario}).")
        ids = db.enqueue_pipeline_steps(pid, steps)

    # each step waits for the one before it
    for prev, cur in zip(ids, ids[1:]):
        db.set_step_prerequisites(cur, [prev])

    if scenario == "broken":
        bf = cfg.TOOLS_DIR / "m4_broken_greeter.cs"
        bf.write_text(BROKEN_GREETER, encoding="utf-8", newline="\n")
        print(f"Wrote the deliberately broken class to {bf}")

    print(f"Project '{pname}' (id {pid}) ready with {len(ids)} step(s): "
          + ", ".join(f"{s['step_name']} (step {i})" for s, i in zip(steps, ids)))
    run = f"python run_engine.py --project {pname}"
    if scenario == "broken":
        run += r" --force-code tools\m4_broken_greeter.cs"
    print(f"Next:  {run}")
    return pid


def main(argv) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    db = DatabaseManager()
    if args[0] == "list":
        for p in db.list_selectable_projects():
            s = db.get_pipeline_summary(p["project_id"])
            print(f"  {p['project_id']:>3}  {p['project_name']:<16} {p['project_status']:<8} "
                  f"steps {s['total_steps']}: {s['status_counts']}")
        return 0
    create(db, args[0].lower(), "--replace" in argv)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

# pinky/ - the worker's code (master)

VERSION 1.2.0 (CR 142, 2026-12-14)

CHANGELOG
- 1.2.0 2026-12-14 (CR 142): pinky_worker.py R1.5.0 adds the app door (GET /apps, POST /apps/<name>).
- 1.1.0 2026-12-04 (CR 55): this folder is now the MASTER; Pinky is a client of it (the user's decision).
- 1.0.0 2026-12-03 (CR 52): new. First copy of the worker's five files into the repository.

## What Pinky is

Pinky is the second machine of the Hybrid Orchestrator: a Linux computer with a graphics card that runs a
local language model (in Ollama). The conductor on the Windows machine plans the work and sends Pinky one
work order at a time. For each work order Pinky:

1. asks the local model to write the code for one class,
2. builds that code in a fresh folder with dotnet,
3. runs the unit tests that came with the work order,
4. answers with SUCCESS, FAILED (with the reasons) or INFRA_ERROR.

Pinky never decides what happens next and never counts retries: the conductor does. Everything is serial -
one attempt at a time.

## The files

| File | Job |
|---|---|
| pinky_worker.py | the small web service (Flask) the conductor talks to: /health, /card and /run_task; and the app door /apps for the user's other applications |
| pinky_engine.py | does the work of one attempt: model call, build, tests, the answer |
| pinky_settings.py | all of Pinky's settings in one place (model, context size, folders, time limits) |
| warm_test_packages.py | one-off helper: puts the xUnit test packages into the local cache |
| warm_window_pack.py | one-off helper: prepares the Windows Desktop pack so window classes can be built |

## This folder is the MASTER

From CR 55 (2026-12-04) this folder is the master copy of Pinky's code, the same as everything else in the
repository. Pinky is a client: a change is made here first (through a change request), committed, and then
copied to Pinky's worker folder, where the worker service runs it. After the copy the two are compared by
hash. Nobody edits the files on Pinky directly.

## The app door

The worker is the one service between the network and the model for all of the user's applications (Pathfinder is
the first). Each application keeps its own folder, Python and code, and gives the worker one job script: one JSON
object in on stdin, one JSON object out on stdout. The list of applications is data (apps.json beside the worker;
its master is data\pinky_setup\apps.json), so adding an application needs no code change. Each application
checks its own key; the worker never stores or logs a key. Only one job runs at a time.

Not kept here (they stay on Pinky only): the Python virtual environment, the backup folders and the
command files used to operate the machine. No data is ever kept here: the repository is public.

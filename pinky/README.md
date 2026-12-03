# pinky/ - the worker's code (copy)

VERSION 1.0.0 (CR 52, 2026-12-03)

CHANGELOG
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
| pinky_worker.py | the small web service (Flask) the conductor talks to: /health and /run_task |
| pinky_engine.py | does the work of one attempt: model call, build, tests, the answer |
| pinky_settings.py | all of Pinky's settings in one place (model, context size, folders, time limits) |
| warm_test_packages.py | one-off helper: puts the xUnit test packages into the local cache |
| warm_window_pack.py | one-off helper: prepares the Windows Desktop pack so window classes can be built |

## This folder is a COPY

The master copy of these files lives on Pinky itself, where the worker service runs them. This folder is a
copy so the code is kept on GitHub with the rest of the Orchestrator. The rule: every change request that
changes a file on Pinky also copies it here and compares the two by hash before it is committed.

Not copied (they stay on Pinky only): the Python virtual environment, the backup folders and the
command files used to operate the machine.

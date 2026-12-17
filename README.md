# Hybrid Orchestrator - a controlled multi-agent coding pipeline

A learning project: a small, serial "orchestrator" that turns a plain-language design document into a working,
tested C# program, using a cloud planner, a local coding model and a human who approves each stage.
It was built to learn how AI can be used safely in a controlled (bank-style) environment: every step is
checked, logged and approved, and nothing happens in parallel.

## The four parties

| Party | Role |
|---|---|
| The user | writes the design document, approves the outline, starts every run, approves every file change |
| Planner (cloud: Google Gemini; or a local model) | turns the design document into an outline, a timeline and one WORK ORDER per class; reviews the work orders |
| Conductor (Windows laptop, this code) | the control centre: stores the plan in SQLite, sends one try at a time, counts tries, builds and tests on Windows, runs the finished program and checks its output and timing |
| Worker (Linux machine with a GPU, "Pinky") | a small web service plus a local model in Ollama: writes the code for one work order, builds it and runs its unit tests, and reports back |

## How a run works

1. `ingest.py` - design document -> outline + timeline (the user approves it) -> one work order per class ->
   automatic review -> steps in the database.
2. `run_engine.py` - for each step: the worker writes the class, it is built and tested (xUnit) on the worker,
   then again on Windows. Retry rule: 3 tries per round, 3 rounds; between rounds the planner gives advice in
   words only (no code). Failures caused by the machinery (network, worker busy) are never counted as tries.
3. The finished program runs once on Windows (after the user presses Enter); console lines and window
   contents are checked against the timeline.

## Controls

- **Code and data are separate.** This repository holds code only. Database, logs, projects, backups and
  private settings live in a `data` folder beside it, which git never sees; the conductor refuses to run if
  its data folder is inside the code folder.
- **Private settings stay private.** Network addresses are read from `data/private_settings.json`
  (`{"pinky_hosts": ["<LAN address>", "<fallback address>"]}`), never written in the code. The API key is read
  from the environment variable `GEMINI_API_KEY`.
- **Models are a selection, not code.** Which model does which job (coder, planners, reviewer, advisor) and with
  which settings (context window, reply size, thinking, temperature) is a list of named *model profiles* in
  `data/model_profiles.json` (checked by `model_profiles.py`). A run can pick another profile with
  `--use ROLE=PROFILE`. Before a run a *model-switch step* makes the worker's Ollama hold exactly one model: it
  unloads any other, loads the chosen one, times the load and stops if two are loaded. The worker accepts only
  models on its own approved list, and every try records the profile it used.
- **A second engine, on trial.** Beside Ollama, the worker machine can run llama.cpp's own server in router mode
  (one model loaded at a time), mainly for a *thinking cap*: a model may think, but only up to a set number of
  tokens. llama.cpp *models* (the `"models"` part of the profile list) hold what is fixed at load time - the model
  file, the window, the load settings and the model's measured GPU memory; llama.cpp profiles
  (`"provider": "llamacpp"`) name a model and hold only what is sent with each request (thinking and its cap,
  sampling, answer size), so several profiles share one load. The server's preset file is made from the models
  (`python model_profiles.py --llama-presets`). For now only the checker trial
  (`checker_trial.py --checker <llama.cpp profile>`) uses them; before its first call `llamacpp_client.py` asks the
  worker for the GPU's memory (`nvidia-smi`) and the preset file's hash, checks that Ollama holds no model and the GPU
  is empty, loads the one preset and checks that the model landed on the GPU (at least 80 % of its own measured
  figure). A failed check stops the run and leaves a flag file that every later run shows in red until it is cleared.
- **Level tests, frozen before any run.** `chapter_trial.py` runs the first level test (design document -> chapters):
  a writer model groups the design document's numbered rules into chapters, or asks questions and stops. The test is
  data, frozen beforehand (`data/level_tests/`): the design document is pinned by its SHA-256, and the reference
  chapters and the answer key are never sent to the model. Code checks every reply (only real rule numbers, every
  rule placed, exactly one of questions or chapters); a human-level judge scores what code cannot. Questions are
  answered from the frozen answer key through a reviewed answers file, and `--continue` runs the next round.
  `branch_trial.py` runs the level 2 test (one chapter -> branches): the level 1 design document is written once by
  a strong model with the author's answers, approved and frozen; a writer model then splits ONE chapter at a time into
  branches (job, covered requirement numbers, uses / provides, acceptance checks, leaf or split). Code removes the
  source tags, checks the form, coverage of every requirement, the links between chapters and between sibling
  branches; the rest is judged against frozen criteria. `branch_repair_trial.py` runs the same test the way the
  planner works: a reply refused by the code checks goes back to the writer with the problems named, up to a cap,
  and the first-try and final results are both kept.
- **Change requests.** Every file change is requested, approved per file and recorded.
- **Append-only change log.** `change_log_service.py` stores every change in a SQLite log that refuses UPDATE
  and DELETE, with a SHA-256 fingerprint chain that `verify` checks.
- **Self-checks.** Each part has a check script that runs in temporary folders with stand-ins for the
  worker and the planner (no network, no key needed).

## Layout

```
code/      this repository (conductor, checks, change log service)
data/      not in the repository: conductor_control.db, logs/, DD/ (design documents), projects/,
           backups/, private_settings.json, model_profiles.json
```

The worker's own code (Linux side) will be added to this repository later.

## Requirements

- Windows 10/11 with Python 3 (tested on 3.14) and the .NET 8 SDK
- `google-genai` (Python package) for the Gemini planner; everything else is the standard library
- A Linux machine with an NVIDIA GPU, Ollama and the worker service, reachable on the local network

## Running the checks

From the code folder (none of them need the worker or the planner):

```
python check_milestone1.py
python check_milestone4.py
python check_milestone5.py
python check_milestone6.py
python check_milestone7.py
python check_milestone8.py
python check_milestone9.py
python check_work_order.py
python check_local_planner.py
python check_model_profiles.py
python check_tree_groundwork.py
python check_tree_two_level.py
python check_checker_trial.py
python check_llamacpp.py
python check_chapter_trial.py
python check_branch_trial.py
python check_branch_repair_trial.py
python check_change_log.py
python work_order.py
```

Each ends with `ALL n CHECKS PASSED` (work_order.py: `n passed, 0 failed`).

## Status

A working proof of concept: small Windows programs (console and WinForms) are planned, written, tested and
run end to end, with the coder running locally (Qwen 3.6 in Ollama). Next: multi-level outlines, model
profiles chosen by the conductor, and moving the planner from the cloud to the local machine.

## Name history

Until 2026-12-03 this project was called the "Hybrid Harness". It was renamed "Hybrid Orchestrator" because
the project grew past what "harness" usually means (a test harness, or a wrapper around one model). It now
coordinates several parties (a planner model, a local coder model, automatic checks and a human approver)
through approved steps, which is the work of an orchestrator. The conductor keeps its name as the
orchestrator's role. Older changelog entries and records keep the old name as it was used at the time.

## License

MIT - see `LICENSE`. Programs produced with the orchestrator are not covered by this license.

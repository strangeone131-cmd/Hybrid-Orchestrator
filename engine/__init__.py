r"""engine - the parts of the run engine (run_engine.py is the main file and still offers every name).

VERSION 1.2.0  (CR 55, 2026-12-04: the tree groundwork parts listed; 1.1.0 CR 53: lists model_switch.py; 1.0.0 2026-11-28, the user's request: split the big files into manageable parts; no behaviour change)

  basics.py      constants and small helpers
  pinky_link.py  finding Pinky and sending it one try
  feedback.py    tidying error text for the next try; the conductor's own code rules
  advice.py      advice between rounds (Gemini / manual relay) and the engine's advice steps
  blame.py       blame the right class (milestone 9)
  finish.py      asking before a program runs, committing, the app folder
  status.py      --status
  model_switch.py  (CR 53) the model-switch step: exactly one model in Ollama on Pinky, the profile's one
  (1.2.0, CR 55 - tree redesign groundwork, roadmap.md section 39; not used by the running orchestrator yet)
  schemas\       the fixed JSON answer forms (structure only) and their checker
  reason_codes.py the failure reason codes and where each one goes
  prompt_size.py the prompt-size alarm
  practice_link.py practice mode: fake models and worker answering from a script in data\practice\
"""

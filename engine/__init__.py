r"""engine - the parts of the run engine (run_engine.py is the main file and still offers every name).

VERSION 1.0.0  (2026-11-28, the user's request: split the big files into manageable parts; no behaviour change)

  basics.py      constants and small helpers
  pinky_link.py  finding Pinky and sending it one try
  feedback.py    tidying error text for the next try; the conductor's own code rules
  advice.py      advice between rounds (Gemini / manual relay) and the engine's advice steps
  blame.py       blame the right class (milestone 9)
  finish.py      asking before a program runs, committing, the app folder
  status.py      --status
"""

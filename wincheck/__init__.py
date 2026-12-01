r"""wincheck - the parts of the Windows check (windows_verify.py is the main file and still offers every name).

VERSION 1.0.0  (2026-11-28, the user's request: split the big files into manageable parts; no behaviour change)

  basics.py         settings (the same as Pinky's), time limits, the dotnet command, the error class VerifyInfra
  projects.py       project files (.csproj) and the verify folders
  process.py        running dotnet and the finished program (time limit; the program's lines timed as they arrive)
  program_check.py  comparing the program's console lines and their times with the plan
  screen_check.py   the screen check (milestone 9): the probe (C#), reading its file, the layout rules
  summaries.py      summaries of build and test output (same rules as Pinky)
  samples.py        the known programs the two preflights build and run
"""

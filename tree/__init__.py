r"""tree - the orchestrator as a branch/leaf tree (roadmap.md section 39). Phases 3 and 4.

VERSION 1.0.0  (2026-12-04, CR 55)

  storage.py     the nodes, the class registry (one owner per class), the dependency map and the events,
                 in data\projects\<project>\tree.db (phase 3)
  inspection.py  the INSPECTION station: code checks of a split and of a specified node - the quality gate
  stations.py    the model stations: SPLIT, SPECIFY and CHECK (small prompts, fixed JSON answer forms)
  planner.py     the planning line for a two-level tree: batches per model, routing by reason code, level gate
The command is tree_plan.py in the code folder. Not used by run_engine.py or ingest.py: the running orchestrator
does not change.
"""

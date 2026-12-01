r"""database - the parts of the database file (database_manager.py is the main file and still offers every name).

VERSION 1.0.0  (2026-11-28, the user's request: split the big files into manageable parts; no behaviour change)

  layout.py      the table layout: SCHEMA_VERSION, the tables, columns added to older files, forbidden characters
  connection.py  ConnectionPart: the connection, setting up the database file, snapshots and small helpers
  projects.py    ProjectsPart: projects
  classes.py     ClassesPart: classes (the finished files of a project)
  steps.py       StepsPart: the pipeline queue (the steps)
  breakers.py    BreakersPart: the circuit breaker (the 3 + 3 + 3 retry counting)
  attempts.py    AttemptsPart: attempts (one row per Pinky try) and Gemini guidance
  audit.py       AuditPart: the execution audit log and telemetry
  tools.py       ToolsPart: the universal tool catalog
"""

r"""engine/reason_codes.py - the fixed list of FAILURE REASON CODES of the tree redesign, and where each one goes.

VERSION 1.0.0  (2026-12-04, CR 55; roadmap.md section 39.7, the user's design of 2026-12-04)

What it is
  Every failure in the tree (a split, a specified node, a work order, a check, a build) carries ONE reason code
  from this list. The code decides where the failure goes next - the industry word is ESCALATION: a problem is
  passed up only as far as needed to fix it. Nothing here calls a model or touches a file; it is a table and two
  small helpers, so every part of the orchestrator routes failures the same way.

  route_for(code)                -> where the failure goes (one of the ROUTE_ names below)
  is_repeated(problems, latest)  -> True when the same problem has come back (the early stop of section 39.6)

CHANGELOG
---------
1.0.0  2026-12-04  new (CR 55): phase 2 groundwork of the tree redesign. Not used by the running orchestrator yet.
"""

from typing import Dict, Iterable, Tuple

# ---------------------------------------------------------------- where a failure goes (the routes)
ROUTE_RESPLIT = "RESPLIT"        # back to the SPLIT station: break the piece into smaller ones
ROUTE_PARENT = "PARENT"          # up to the parent node: its contract and the child disagree
ROUTE_RETRY = "RETRY"            # the same station tries again (counts against the retry cap)
ROUTE_OWNER = "OWNER"            # to the node that owns the class concerned (strong code ownership)
ROUTE_ASK_USER = "ASK_USER"      # stop and ask the user (only the user can settle it)
ROUTE_STOP = "STOP"              # stop now, nothing counted (machinery trouble); the user decides when to go on

ROUTES = (ROUTE_RESPLIT, ROUTE_PARENT, ROUTE_RETRY, ROUTE_OWNER, ROUTE_ASK_USER, ROUTE_STOP)

# ---------------------------------------------------------------- the codes: code -> (route, plain meaning)
REASONS: Dict[str, Tuple[str, str]] = {
    "TOO_BIG":           (ROUTE_RESPLIT, "the piece is over the size limits (logic, methods or prompt size)"),
    "PROMPT_TOO_LARGE":  (ROUTE_RESPLIT, "the prompt is over the prompt-size alarm's stop size; nothing was sent"),
    "CONTRACT_MISMATCH": (ROUTE_PARENT, "the piece does not keep its parent's contract (provides / needs)"),
    "NOT_COVERED":       (ROUTE_PARENT, "the children do not cover all of the parent (the 100% rule)"),
    "OUTSIDE_PARENT":    (ROUTE_PARENT, "a child does something outside its parent (the 100% rule)"),
    "MODEL_SLIP":        (ROUTE_RETRY, "a plain mistake: a typo, a dropped word, a wrong field"),
    "BAD_FORM":          (ROUTE_RETRY, "the answer is not in the fixed JSON form"),
    "CHECK_FAILED":      (ROUTE_RETRY, "the checker found a problem with the piece"),
    "DUPLICATE_CLASS":   (ROUTE_OWNER, "the piece defines a class that already exists"),
    "NOT_OWNER":         (ROUTE_OWNER, "the piece changes a class it does not own"),
    "SPEC_UNCLEAR":      (ROUTE_ASK_USER, "the order cannot be done as written; only the user can settle it"),
    "REPEATED_PROBLEM":  (ROUTE_ASK_USER, "the same problem came back: another try will not help (early stop)"),
    "RETRY_CAP":         (ROUTE_ASK_USER, "the retry setting is used up"),
    "REVISION_CAP":      (ROUTE_ASK_USER, "a change order went round too many times"),
    "MACHINE":           (ROUTE_STOP, "Pinky, the network or Ollama is not usable; nothing was counted"),
}

# The codes a CHECKER (Gemma) may give in its answer. The others come from code checks or the machinery.
CHECKER_CODES = ("CHECK_FAILED", "MODEL_SLIP", "CONTRACT_MISMATCH", "TOO_BIG", "SPEC_UNCLEAR",
                 "NOT_COVERED", "OUTSIDE_PARENT")


def route_for(code: str) -> str:
    """Where a failure with this reason code goes. An unknown code is a fault in the orchestrator: it asks the user."""
    return REASONS.get(str(code or "").strip().upper(), (ROUTE_ASK_USER, ""))[0]


def meaning(code: str) -> str:
    return REASONS.get(str(code or "").strip().upper(), ("", "unknown reason code"))[1]


def _same(a: str, b: str) -> bool:
    """Two problem texts count as the same when they match after tidying (case, spaces, trailing full stop)."""
    tidy = lambda t: " ".join(str(t or "").lower().split()).rstrip(".")
    return bool(tidy(a)) and tidy(a) == tidy(b)


def is_repeated(earlier_problems: Iterable[str], latest: str) -> bool:
    """True when the latest problem is the same as one already seen for this piece (section 39.6: early stop)."""
    return any(_same(p, latest) for p in earlier_problems)

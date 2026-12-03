r"""orders/basics.py - part of work_order.py: settings of the form, the error type, and text helpers used by every part.

VERSION 1.0.1  (harness -> orchestrator, CR 48; 1.0.0 2026-11-28: split out of work_order.py 1.4.4 word for word; no behaviour change)

CHANGELOG
---------
1.0.1  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.0  2026-11-28  split out (see the VERSION line).
"""

import re
import sys
import json
from typing import Any, Dict, List, Optional, Tuple


FORM_VERSION = 3                       # stored in every work order ("form_version"); 1 = per-step events (retired),

                                       # 2 = before "controls" (milestone 9): re-ingest with --replace --reuse-outline
DEFAULT_LANGUAGE = "csharp"            # the orchestrator's main language; a design document may later name another

MIN_TESTS_TESTABLE = 3

MAX_RULE_CHARS = 500                   # 1.4.2: was 400 (a window's typing flow needs longer actions)

MAX_PROMPT_CHARS = 7000                # keeps Pinky's whole request inside its 8192-token window (1.4.2: was 6000;

                                       # measured 4.1 characters per token; Pinky R1.3.1 estimates 3.0)
REPEAT_LIMIT = 3                       # this many texts that differ only in their numbers = a repeated rule

# Layer 3: phrases that leave the reader guessing. Matched as whole words/phrases, ignoring capitals.
# ADD to this list when a real failure shows a new one (layer 5).
VAGUE_PHRASES = (
    "etc", "and so on", "and so forth", "as needed", "as appropriate", "where appropriate", "if appropriate",
    "as necessary", "if necessary", "if needed", "when needed", "where needed", "as required",
    "standard procedure", "as usual", "the usual way", "the rest", "and more", "or similar", "something like",
    "some kind of", "appropriately", "properly", "suitable", "suitably", "relevant", "various",
    "handle errors", "handle all cases", "handle edge cases", "and the like", "tbd", "todo", "to be decided",
    "complete the rest", "fill in", "...", "\u2026",
)

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

class WorkOrderError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message

def _norm_space(text: str) -> str:
    return " ".join(str(text or "").split())

def parse_steps(value: Any) -> Tuple[List[int], List[str]]:
    """Timeline steps as Gemini may write them: [3, 4, 5], ["3-12"], "1-2", "3-11, 12". Returns (steps, problems)."""
    items = value if isinstance(value, list) else ([value] if isinstance(value, (str, int)) else [])
    steps: List[int] = []
    problems: List[str] = []
    for item in items:
        for part in str(item).split(","):
            part = part.strip()
            if not part:
                continue
            m = re.match(r"^(\d+)\s*(?:-|to|\.\.)\s*(\d+)$", part)
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                if a > b:
                    problems.append(f"step range '{part}' runs backwards.")
                steps += list(range(a, b + 1))
            elif part.isdigit():
                steps.append(int(part))
            else:
                problems.append(f"'{part}' is not a timeline step number or range (e.g. 3 or \"3-12\").")
    return steps, problems

def steps_text(steps: List[int]) -> str:
    """[1, 2, 3, 5] -> '1-3, 5'"""
    out, run = [], []
    for n in sorted(set(steps)):
        if run and n == run[-1] + 1:
            run.append(n)
        else:
            if run:
                out.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else str(run[0]))
            run = [n]
    if run:
        out.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else str(run[0]))
    return ", ".join(out)

def _shape(text: str) -> str:
    """A text with its numbers replaced: 'show line 3 at y 60' -> 'show line # at y #' (for the repetition check)."""
    return _norm_space(re.sub(r"\d+", "#", str(text).lower()))

def repeated_texts(texts: List[str], limit: int = REPEAT_LIMIT) -> List[str]:
    """Shapes that occur `limit` or more times: the same rule written again with only the numbers changed."""
    counts: Dict[str, int] = {}
    for t in texts:
        if str(t).strip():
            k = _shape(t)
            counts[k] = counts.get(k, 0) + 1
    return [k for k, c in counts.items() if c >= limit]

def vague_phrases_in(text: str) -> List[str]:
    found = []
    low = str(text or "").lower()
    for p in VAGUE_PHRASES:
        if p in ("...", "\u2026"):
            if p in low:
                found.append(p)
        elif re.search(r"(?<![A-Za-z])" + re.escape(p) + r"(?![A-Za-z])", low):
            found.append(p)
    return found

def _field_type_and_name(declaration: str) -> Tuple[str, str]:
    """'private System.Windows.Forms.Label promptLabel' -> ('Label', 'promptLabel'); readonly / = ... ignored."""
    words = [w for w in re.split(r"\s+", declaration.split("=")[0].strip().rstrip(";")) if w]
    words = [w for w in words if w not in ("private", "readonly", "static", "protected", "internal")]
    if len(words) < 2:
        return "", ""
    return words[-2].split(".")[-1].split("<")[0].rstrip("?"), words[-1]

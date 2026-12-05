r"""tree/rules.py - the design document cut into NUMBERED RULES, by code (no model), for the checker (phase 5, CR 75).

VERSION 1.0.0  (2026-12-05, CR 75; roadmap.md 39.15 item 1, backlog A20)

What it does
  The checker judges a part against its parent's rules. Until CR 75 it copied each rule's text into its answer,
  and a long rule was cut off at the form's 200-character limit (Gemma's G6 false alarms, 2026-12-04). Now CODE
  numbers every line the checker judges, and the checker answers by NUMBER only ("R3.2: ok"), copying no text.

  cut(design_text)            -> the design document as chapters of numbered rules: one rule per SENTENCE
                                 (the user's choice: finer rules = more exact checks and feedback). A heading
                                 (## or ###) starts a new chapter; rules are numbered R<chapter>.<n>, e.g. R3.2.
                                 Text before the first heading (not the # title) is chapter 0. Numbering by chapter
                                 now lets backlog B9 later send only the chapters a part needs, with the same numbers.
  item_rules(texts, "A")      -> a part's own lines numbered A1, A2 ... (acceptance) or C1, C2 ... (constraints)
  parent_rules(parent, design_text)
                              -> the rules a child is checked against: for a part directly under the top node the
                                 design document's rules (R<chapter>.<n>); deeper, the parent's own constraints and
                                 acceptance (R1, R2 ...: values flow down from parent to child)
  show(rules)                 -> the rules as text for a prompt, grouped under their chapter headings

  How a sentence ends: a full stop, ! or ? followed by a space or the end of the text. Never inside quote marks
  ("Please enter a whole number from 1 to 100." stays whole), never inside brackets, never at "..." and never
  after a few short forms (e.g., i.e., vs., approx.). A decimal (0.25) never ends a sentence: no space follows its
  dot. Each bullet starts a new rule. Lines of one paragraph or bullet are joined first (a sentence may run over
  several lines). A paragraph that starts in lower case right after one that did not end a sentence (ends with ;
  or ,) continues it. Markdown escapes (\- ) and HTML entities (&#x20;) are undone. Nothing else is changed: every
  word of the document is in exactly one rule (check_rules.py proves it on both design documents).

  For the user: python -m tree.rules alphabet_adder     shows the numbered rules of data\DD\alphabet_adder.md
                (a name, or a full path to a .md file)  - it only reads; nothing is sent or written.

CHANGELOG
---------
1.0.0  2026-12-05  new (CR 75): rules by number (backlog A20), numbered by chapter (the user, 2026-12-05 15:45).
"""

import html
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

RULES_VERSION = "1.0.0"

Rule = Dict[str, Any]          # {"id": "R3.2", "chapter": 3, "title": "Letters", "text": "..."}

_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_BULLET = re.compile(r"^\s*(?:[*+\-]|\d+[.)])\s+")
_SHORT_FORMS = ("e.g.", "i.e.", "vs.", "approx.", "incl.", "etc.,", "fig.", "no.")
_ENDS = ".!?"
_OPEN, _CLOSE = "([{", ")]}"
_QUOTES = '"“”'


def _clean(line: str) -> str:
    """Undo HTML entities (&#x20;) and Markdown escapes (\\- \\* \\#)."""
    return re.sub(r"\\([\\`*_{}\[\]()#+\-.!])", r"\1", html.unescape(line))


def _blocks(lines: List[str]) -> List[Tuple[str, str]]:
    """The document as ("heading", title) and ("text", joined text) blocks, in order. A bullet starts a new text
    block; a blank line ends one; other lines join the current block."""
    out: List[Tuple[str, str]] = []
    cur: List[str] = []
    after_blank = False

    def flush():
        if cur:
            out.append(("text", " ".join(" ".join(cur).split())))
            cur.clear()

    for raw in lines:
        line = _clean(raw.rstrip("\n"))
        if not line.strip():
            flush()
            after_blank = True
            continue
        h = _HEADING.match(line)
        if h:
            flush()
            out.append(("heading" if len(h.group(1)) > 1 else "title", h.group(2).strip()))
            after_blank = False
            continue
        if _BULLET.match(line):
            flush()
            cur.append(_BULLET.sub("", line, count=1))
        else:
            text = line.strip()
            prev = out[-1] if out else None
            # a lower-case paragraph right after a text that did not end a sentence (; or ,) continues it
            if (after_blank and not cur and prev and prev[0] == "text" and text[:1].islower()
                    and prev[1].rstrip()[-1:] in ";,"):
                out.pop()
                cur.append(prev[1])
            cur.append(text)
        after_blank = False
    flush()
    return out


def sentences(text: str) -> List[str]:
    """One text block cut into sentences (see the module text for the rule)."""
    out: List[str] = []
    start, depth, quoted = 0, 0, False
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in _QUOTES:
            quoted = not quoted if c == '"' else (c == "“")
        elif not quoted and c in _OPEN:
            depth += 1
        elif not quoted and c in _CLOSE and depth:
            depth -= 1
        elif c in _ENDS and not quoted and depth == 0:
            nxt = text[i + 1] if i + 1 < n else " "
            dots = c == "." and ((i + 1 < n and text[i + 1] == ".") or (i and text[i - 1] == "."))
            word = text[max(start, text.rfind(" ", 0, i) + 1):i + 2].lower()
            short = c == "." and any(word.startswith(s) for s in _SHORT_FORMS)
            if nxt.isspace() and not dots and not short:
                piece = text[start:i + 1].strip()
                if piece:
                    out.append(piece)
                start = i + 1
        i += 1
    rest = text[start:].strip()
    if rest:
        out.append(rest)
    return out


def cut(design_text: str) -> List[Rule]:
    """The design document as numbered rules, one per sentence, numbered R<chapter>.<n> (chapter 0 = text before
    the first ## heading). The # title is not a rule. A chapter with no text gets no rules."""
    rules: List[Rule] = []
    chapter, title, count = 0, "(before the first heading)", 0
    for kind, value in _blocks(design_text.splitlines()):
        if kind == "title":
            continue
        if kind == "heading":
            chapter, title, count = chapter + 1, value, 0
            continue
        for s in sentences(value):
            count += 1
            rules.append({"id": f"R{chapter}.{count}", "chapter": chapter, "title": title, "text": s})
    return rules


def item_rules(texts: List[str], letter: str) -> List[Rule]:
    """A part's own lines numbered: A1, A2 ... (acceptance) or C1, C2 ... (constraints). Order kept."""
    return [{"id": f"{letter}{i}", "chapter": None, "title": "", "text": str(t).strip()}
            for i, t in enumerate(texts or [], 1)]


def parent_rules(parent: Dict[str, Any], design_text: str = "") -> List[Rule]:
    """The rules a child is checked against (39.15 item 1). Directly under the top node (level 0) with the design
    document given: the design document's rules. Deeper: the parent's own constraints, then its acceptance, as
    R1, R2 ... (values flow down from parent to child)."""
    if design_text and int(parent.get("level", 0)) == 0:
        return cut(design_text)
    own = list(parent.get("constraints") or []) + list(parent.get("acceptance") or [])
    return [{"id": f"R{i}", "chapter": None, "title": "", "text": str(t).strip()} for i, t in enumerate(own, 1)]


def show(rules: List[Rule]) -> str:
    """The rules as prompt text: grouped under their chapter heading when they have one."""
    lines: List[str] = []
    last = object()
    for r in rules:
        if r.get("chapter") is not None and r["chapter"] != last:
            last = r["chapter"]
            lines.append(f"[{r['chapter']}] {r['title']}")
        lines.append(f"{r['id']}  {r['text']}")
    return "\n".join(lines)


def ids(rules: List[Rule]) -> List[str]:
    return [r["id"] for r in rules]


def _main(argv: List[str]) -> int:
    if len(argv) != 1:
        print("Usage: python -m tree.rules NAME   (a design document in data\\DD\\, e.g. alphabet_adder; or a path)")
        return 2
    path = Path(argv[0])
    if not path.suffix:
        here = Path(__file__).resolve().parent.parent
        if str(here) not in sys.path:
            sys.path.insert(0, str(here))
        import conductor_config as cfg
        path = Path(cfg.WORKSPACE_ROOT) / "DD" / f"{argv[0]}.md"
    if not path.is_file():
        print(f"No design document at {path}")
        return 1
    rules = cut(path.read_text(encoding="utf-8"))
    print(f"tree/rules.py {RULES_VERSION}: {path}\n")
    print(show(rules))
    longest = max((len(r["text"]) for r in rules), default=0)
    print(f"\n{len(rules)} rules in {len({r['chapter'] for r in rules})} chapters; the longest is {longest} characters.")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))

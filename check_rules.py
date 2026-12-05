r"""check_rules.py - self-check of tree/rules.py: the design document cut into numbered rules (CR 75, phase 5).

VERSION 1.0.0  (2026-12-05, CR 75; roadmap.md 39.15 item 1)

Checks, on any computer, with NO Pinky, NO Gemini and NO API key; it only reads:
  1. sentences: a sentence ends at . ! or ? followed by a space - never inside quote marks, brackets, "...", a
     decimal (0.25) or a short form (e.g.)
  2. the document: the # title is no rule; text before the first heading is chapter 0; each heading starts a
     chapter; each bullet starts a rule; lines of one paragraph are joined; a lower-case paragraph after ; or ,
     continues it; Markdown escapes and HTML entities are undone; numbering R<chapter>.<n>
  3. a part's own lines numbered A1.. / C1..; the parent's rules (the design document under the top node, the
     parent's constraints and acceptance deeper); the prompt text grouped by chapter
  4. YOUR design documents in data\DD\ (every .md there): every word of the document is in exactly one rule
     (nothing lost, nothing doubled), every rule has text, every number is unique
It writes nothing.

Usage (from C:\AI\Orchestrator\code):
    python check_rules.py          expect:  ALL nn CHECKS PASSED

CHANGELOG
---------
1.0.0  2026-12-05  new (CR 75).
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import conductor_config as cfg                 # noqa: E402
from tree import rules as R                    # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if (detail and not ok) else ""))


def same(name, got, want):
    check(name, got == want, f"got {got!r}, wanted {want!r}")


def words(text: str):
    """The words of a text, for the nothing-lost check: Markdown marks, bullets and heading lines left out."""
    out = []
    for line in text.splitlines():
        line = R._clean(line)
        if R._HEADING.match(line):
            continue
        line = R._BULLET.sub("", line, count=1)
        out += line.split()
    return out


def main() -> int:
    print(f"check_rules 1.0.0   tree/rules.py {R.RULES_VERSION}\n")

    # ============================================================== 1. sentences
    print("1. where a sentence ends")
    same("two plain sentences", R.sentences("One thing. Another thing."), ["One thing.", "Another thing."])
    same("! and ? end a sentence", R.sentences("Stop! Why? Go."), ["Stop!", "Why?", "Go."])
    same("never inside quote marks",
         R.sentences('The window shows "Please try again. Use 1 to 100." and waits. Then it goes on.'),
         ['The window shows "Please try again. Use 1 to 100." and waits.', "Then it goes on."])
    same("never at a decimal", R.sentences("A letter every 0.25 s. Done."), ["A letter every 0.25 s.", "Done."])
    same("never at ...", R.sentences("A at 0 s, B at 0.25 s, ... Z at 6.25 s. Then line 2."),
         ["A at 0 s, B at 0.25 s, ... Z at 6.25 s.", "Then line 2."])
    same("never inside brackets", R.sentences("It waits (see note 1. below) and goes on. Next."),
         ["It waits (see note 1. below) and goes on.", "Next."])
    same("never after e.g. or i.e.", R.sentences("Some texts, e.g. names, are short. Others, i.e. long ones, are not."),
         ["Some texts, e.g. names, are short.", "Others, i.e. long ones, are not."])
    same("a sentence without a full stop is kept", R.sentences("Title: Alphabet Adder"), ["Title: Alphabet Adder"])
    same("curly quotes", R.sentences("It shows \u201cDone. Bye.\u201d now. Next."),
         ["It shows \u201cDone. Bye.\u201d now.", "Next."])

    # ============================================================== 2. the document
    print("\n2. a document cut into chapters and rules")
    doc = ("# My Program\n\nTechnology: winforms\n\n## What it does\n\nIt opens a window.\nThe window shows\n"
           "a line. It closes.\n\n## Rules\n\n* First rule. Second sentence.\n* Third rule,\n  on two lines.\n"
           "\\- Timing: at 0 s it opens; line 2 at 1 s;\n\n&#x20; at 2 s it closes.\n\n## Empty\n\n## Last\n\nEnd.\n")
    rl = R.cut(doc)
    same("numbers", R.ids(rl), ["R0.1", "R1.1", "R1.2", "R1.3", "R2.1", "R2.2", "R2.3", "R2.4", "R4.1"])
    same("the # title is no rule; text before the first heading is chapter 0",
         (rl[0]["chapter"], rl[0]["text"]), (0, "Technology: winforms"))
    same("lines of one paragraph are joined", rl[2]["text"], "The window shows a line.")
    same("each bullet starts a rule; a bullet's sentences are rules",
         [r["text"] for r in rl[4:7]], ["First rule.", "Second sentence.", "Third rule, on two lines."])
    same("an escaped - bullet is a bullet; a lower-case paragraph after ; continues it; &#x20; undone",
         rl[7]["text"], "Timing: at 0 s it opens; line 2 at 1 s; at 2 s it closes.")
    same("a chapter with no text gets no rules, but keeps its number", (rl[8]["id"], rl[8]["title"]), ("R4.1", "Last"))
    same("each rule knows its chapter title", rl[4]["title"], "Rules")
    same("an empty document has no rules", R.cut(""), [])

    # ============================================================== 3. items, parent rules, prompt text
    print("\n3. a part's own lines, the parent's rules, the prompt text")
    same("acceptance numbered A1, A2", [(r["id"], r["text"]) for r in R.item_rules([" works ", "shows"], "A")],
         [("A1", "works"), ("A2", "shows")])
    same("constraints numbered C1", R.ids(R.item_rules(["keep it"], "C")), ["C1"])
    same("no lines, no numbers", R.item_rules([], "C"), [])
    top = {"level": 0, "constraints": [], "acceptance": ["the program does everything"]}
    same("under the top node: the design document's rules", R.ids(R.parent_rules(top, doc)), R.ids(rl))
    deep = {"level": 1, "constraints": ["values in ms"], "acceptance": ["ticks every 250 ms", "stops at Z"]}
    same("deeper: the parent's constraints, then its acceptance, as R1, R2 ..",
         [(r["id"], r["text"]) for r in R.parent_rules(deep, doc)],
         [("R1", "values in ms"), ("R2", "ticks every 250 ms"), ("R3", "stops at Z")])
    same("the top node without a design document: its own lines", R.ids(R.parent_rules(top, "")), ["R1"])
    shown = R.show(rl[:2])
    same("the prompt text is grouped under the chapter headings", shown,
         "[0] (before the first heading)\nR0.1  Technology: winforms\n[1] What it does\nR1.1  It opens a window.")
    same("lines without a chapter are listed plainly", R.show(R.item_rules(["a"], "A")), "A1  a")

    # ============================================================== 4. your design documents
    print("\n4. your design documents (data\\DD)")
    dd = Path(cfg.WORKSPACE_ROOT) / "DD"
    files = sorted(dd.glob("*.md")) if dd.is_dir() else []
    check("there is at least one design document in data\\DD", files != [], f"none found in {dd}")
    for f in files:
        text = f.read_text(encoding="utf-8")
        rl = R.cut(text)
        cut_words = " ".join(r["text"] for r in rl).split()
        check(f"{f.name}: {len(rl)} rules; every word of the document is in exactly one rule",
              cut_words == words(text), "the words differ (something was lost, doubled or moved)")
        check(f"{f.name}: every rule has text and every number is unique",
              all(r["text"] for r in rl) and len(set(R.ids(rl))) == len(rl))
        check(f"{f.name}: every number has the form R<chapter>.<n>",
              all(re.fullmatch(r"R\d+\.\d+", i) for i in R.ids(rl)))

    failed = [r for r in RESULTS if not r[1]]
    print()
    if failed:
        print(f"{len(failed)} OF {len(RESULTS)} CHECKS FAILED")
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
    else:
        print(f"ALL {len(RESULTS)} CHECKS PASSED")
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_rules", main))

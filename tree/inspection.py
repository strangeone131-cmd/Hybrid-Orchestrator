r"""tree/inspection.py - the INSPECTION station: code checks of a split and of a specified node (no model).

VERSION 1.1.0  (2026-12-04, CR 61; 1.0.0 CR 55; roadmap.md section 39.4 - the QUALITY GATE)

Each function returns a list of (reason_code, problem) pairs; [] means the piece passes the gate. The reason codes
come from engine/reason_codes.py, so a failure is routed the same way wherever it is found.

  inspect_split(parent, answer, store)          the SPLIT answer for one branch, before anything is stored
  inspect_specify(node, answer, siblings, parent, store)   one SPECIFY answer for one child

What code can check (the rest is the checker's job):
  * the answer has the fixed form (BAD_FORM)
  * the 100% rule as far as code can tell: everything the parent PROVIDES is provided by a child (NOT_COVERED)
  * every NEED is met: by a sibling's PROVIDES, by the parent's NEEDS, or by a class in the registry
    (CONTRACT_MISMATCH)
  * no class is owned twice, among the siblings or against the registry (DUPLICATE_CLASS)
  * a specified child keeps what the split gave it: all its PROVIDES and the same owned classes (CONTRACT_MISMATCH,
    NOT_OWNER)
  * (1.1.0) ESCAPED TEXT: a backslash right before a quote mark (\" or \') in the purpose, a constraint or an
    acceptance item. The program would show the backslash and the quote marks, not the text (the real fault of
    2026-11-29 that every check passed; B3 part F3, missed by every model tried). (MODEL_SLIP)
  * size: a leaf owns at most TREE_LEAF_MAX_CLASSES classes and has at most TREE_LEAF_MAX_ACCEPTANCE acceptance
    items (TOO_BIG). These are first, simple measures; cyclomatic complexity comes with the code (phase 7).

CHANGELOG
---------
1.1.0  2026-12-04  CR 61: escaped_text() - the code rule for double-escaped text (B3 part F3: Gemma, Qwen and Gemini
                   3.5 Flash Lite all missed it, 0 of 3 each); inspect_specify() runs it on every specified node.
1.0.0  2026-12-04  new (CR 55): phase 4 of the tree redesign. Review fix before CR 55: a need on a SIBLING's class
                   (e.g. 'AlphabetWindow.Close()') is met only by what that sibling provides; before, the class
                   being in the registry was enough, so Specify could need a method nobody provides.
"""

import re
from typing import Any, Dict, List, Tuple

import conductor_config as cfg
from engine import schemas
from tree.storage import TreeStore, key

Finding = Tuple[str, str]
ESCAPED_QUOTE = re.compile(r"\\+[\"']")          # (1.1.0) one or more backslashes right before a quote mark


def escaped_text(node: Dict[str, Any]) -> List[Finding]:
    """(1.1.0) Escaped quote marks in the node's own words: the shown text would keep the backslashes and quotes."""
    found: List[Finding] = []
    lines = [("purpose", node.get("purpose") or "")]
    lines += [("constraint", t) for t in node.get("constraints") or []]
    lines += [("acceptance item", t) for t in node.get("acceptance") or []]
    for where, text in lines:
        m = ESCAPED_QUOTE.search(str(text))
        if m:
            found.append(("MODEL_SLIP", f"escaped quote marks ({m.group(0)}) in the {where} '{str(text)[:80]}': the "
                                        "program would show the backslash and the quote marks, not the text; write "
                                        "the text plainly"))
    return found


def _class_of(name: str) -> str:
    """'AlphabetLogic.Next(char)' -> 'alphabetlogic' (the class part of a provided name)."""
    return key(str(name).split(".")[0].split("(")[0])


def _met(need: str, offered: List[str], store: TreeStore, sibling_classes=()) -> bool:
    k = key(need)
    if any(key(o) == k for o in offered):
        return True
    if _class_of(need) in {key(c) for c in sibling_classes}:
        return False        # (review fix) a sibling owns that class: only what it PROVIDES counts, not the class name
    return bool(store.owner_of(need) or store.owner_of(str(need).split(".")[0]))


def inspect_split(parent: Dict[str, Any], answer: Any, store: TreeStore) -> List[Finding]:
    found: List[Finding] = [("BAD_FORM", p) for p in schemas.validate(answer, schemas.load("split_answer"))]
    if found:
        return found
    kids = answer["children"]
    names = [key(c["name"]) for c in kids]
    for n in sorted({n for n in names if names.count(n) > 1}):
        found.append(("MODEL_SLIP", f"two children have the same name '{n}'"))
    owners: Dict[str, str] = {}
    for c in kids:
        for cls in c["owned_classes"]:
            if key(cls) in owners:
                found.append(("DUPLICATE_CLASS", f"{cls} is owned by both {owners[key(cls)]} and {c['name']}"))
            owners[key(cls)] = c["name"]
            if store.owner_of(cls):
                found.append(("DUPLICATE_CLASS", f"{cls} already exists, owned by {store.owner_of(cls)}"))
    provided = [p for c in kids for p in c["provides"]]
    for p in parent["contract"]["provides"]:
        if not any(key(p) == key(x) for x in provided):
            found.append(("NOT_COVERED", f"the parent provides '{p}', but no child does (100% rule)"))
    offered = provided + list(parent["contract"]["needs"])
    sibling_classes = [cls for c in kids for cls in c["owned_classes"]]
    for c in kids:
        for need in c["needs"]:
            if not _met(need, offered, store, sibling_classes):
                found.append(("CONTRACT_MISMATCH", f"{c['name']} needs '{need}', which nobody provides"))
        for p in c["provides"]:
            if _class_of(p) not in {key(x) for x in c["owned_classes"]} and "." in p:
                found.append(("NOT_OWNER", f"{c['name']} provides '{p}' but does not own its class"))
    return found


def inspect_specify(node: Dict[str, Any], answer: Any, siblings: List[Dict[str, Any]], parent: Dict[str, Any],
                    store: TreeStore) -> List[Finding]:
    found: List[Finding] = [("BAD_FORM", p) for p in schemas.validate(answer, schemas.load("specify_answer"))]
    if found:
        return found
    for p in node["contract"]["provides"]:
        if not any(key(p) == key(x) for x in answer["provides"]):
            found.append(("CONTRACT_MISMATCH", f"it no longer provides '{p}', which the split gave it"))
    given = {key(c) for c in node["owned_classes"]}
    for cls in answer["owned_classes"]:
        if key(cls) not in given:
            owner = store.owner_of(cls)
            found.append(("NOT_OWNER", f"it claims the class {cls}" + (f", owned by {owner}" if owner else
                                                                       ", which the split did not give it")))
    for cls in node["owned_classes"]:
        if key(cls) not in {key(c) for c in answer["owned_classes"]}:
            found.append(("CONTRACT_MISMATCH", f"it drops its class {cls}"))
    offered = [p for s in siblings if s["id"] != node["id"] for p in s["contract"]["provides"]]
    offered += list(parent["contract"]["needs"])
    sibling_classes = [cls for s in siblings if s["id"] != node["id"] for cls in s.get("owned_classes", [])]
    for need in answer["needs"]:
        if not _met(need, offered, store, sibling_classes):
            found.append(("CONTRACT_MISMATCH", f"it needs '{need}', which nobody provides"))
    found += escaped_text(answer)                                    # (1.1.0)
    if answer["kind"] == "leaf":
        if len(answer["owned_classes"]) > int(cfg.TREE_LEAF_MAX_CLASSES):
            found.append(("TOO_BIG", f"a leaf owning {len(answer['owned_classes'])} classes (at most "
                                     f"{cfg.TREE_LEAF_MAX_CLASSES})"))
        if len(answer["acceptance"]) > int(cfg.TREE_LEAF_MAX_ACCEPTANCE):
            found.append(("TOO_BIG", f"a leaf with {len(answer['acceptance'])} acceptance items (at most "
                                     f"{cfg.TREE_LEAF_MAX_ACCEPTANCE})"))
    return found

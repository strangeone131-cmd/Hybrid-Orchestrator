r"""check_chain_compliance.py - the BOTTOM-UP compliance check of one chain run (chain_trial.py's folder): from the
leaves up to level 1, does every level still hold what the level above asked for? READ ONLY: it writes nothing.
It also gives the chain's ONE RESULT (the user, 2026-12-19), the only place the word is decided; chain_trial asks here:
    NOT CLEAN   the run stopped, was partial or had a problem; or a FAIL here; or a note judged a "defect"
    REVIEW      none of these, but at least one NOTE is not judged yet
    CLEAN       no FAIL, and every NOTE is judged "accepted" with a name and a reason. Work orders start only from CLEAN

VERSION 1.1.0  (2026-12-19, CR 174)

  0. pins        level 1, the level 2 test, the level 3 template, the referee and every stored method still have the
                 fingerprints in pins.json (the baseline still means what it meant)
  1. leaves      every split node: its children cover every requirement and nothing foreign; the requirement list =
                 the node's covers + its D rules; the D rules = the given rules (= the stored method's rules, word for
                 word, when escalated); every level 1 text word for word (job and "holds exactly as written"); every
                 child has a cover and an acceptance check; links real, mirrored, no circles; every link of the node
                 carried by at least one child
  2. level 2     every chapter fully covered, no foreign numbers, texts word for word, acceptance present, links real
                 and mirrored, no circles, every output sent to a whole chapter taken by a branch there
  3. shared      every S item used by some branch or leaf
  4. names       unique across the whole tree
FAIL = a rule of the chain is broken. NOTE = to be judged (a requirement covered by two or more parts, a leaf with an
open point, an S item no one uses): printed plainly, never in red or yellow. A level 2 requirement with two or more
branches is a PASS when level 2's PARTS step cut it into word-for-word pieces with one owner each (checked again here).
JUDGING: chain_trial writes judgements.json into the chain folder, one entry per NOTE. Fill in "decision" (accepted or
defect), "reason" and "by"; then run this program on the folder again. An entry without all three is not judged.
Exit 0 = CLEAN, 1 = NOT CLEAN (or the check could not run), 2 = REVIEW.

Usage (from C:\AI\Orchestrator\code):
    python check_chain_compliance.py chain_2026-12-18_195542      (a bare name is looked for in the results folder)
    python check_chain_compliance.py <full path of a chain folder>

CHANGELOG
---------
1.1.0  2026-12-19  (CR 174, backlog A51 and A49) the one result NOT CLEAN / REVIEW / CLEAN with judgements.json; a split
                   proven by its pieces is a PASS instead of a NOTE; a level 3+ node without children is a FAIL (1.0.0
                   broke off on it); exit 2 for REVIEW.
1.0.0  2026-12-18  new (CR 171), from the scratchpad check run on chain_2026-12-18_195542 (0 FAIL, 9 NOTE, 63 PASS).
"""

import sys
import json
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import branch_trial as BT                               # noqa: E402
import stepwise_branch_trial as SW                      # noqa: E402

CHECK_VERSION = "1.1.0"
JUDGEMENTS = "judgements.json"
CLEAN, REVIEW, NOT_CLEAN = "CLEAN", "REVIEW", "NOT CLEAN"
HOLDS = " holds exactly as written: "


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def where(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else BT._CH.data_path(path)


class Report:
    def __init__(self):
        self.out: Dict[str, List[str]] = {"FAIL": [], "NOTE": [], "PASS": []}

    def add(self, kind: str, text: str) -> None:
        self.out[kind].append(text)

    def ok(self, good: bool, text: str) -> None:
        self.add("PASS" if good else "FAIL", text)


def word_for_word(R: Report, node: Dict[str, Any], reqtext: Dict[str, str], label: str) -> None:
    bad = [r for r in node["covers"] if f"{r} {reqtext.get(r)}" not in node["job"]]
    badacc = [a[:50] for a in node["acceptance"] if HOLDS in a
              and a.split(HOLDS, 1)[1] != reqtext.get(a.split(HOLDS, 1)[0].split(" ")[-1])]
    R.ok(not bad and not badacc, f"{label} {node['name']}: requirement texts word for word"
         + (f" - MISSING {bad}" if bad else "") + (f" - acceptance differs {badacc}" if badacc else ""))


def links(R: Report, group: List[Dict[str, Any]], outside_ok: set, label: str) -> None:
    by = {b["name"]: b for b in group}
    for b in group:
        for kind in ("uses", "provides"):
            for u in b[kind]:
                if u["where"] not in by and u["where"] not in outside_ok:
                    R.add("FAIL", f"{label} {b['name']} {kind} '{u['where']}': names nothing known")
        for p in b["provides"]:
            if p["where"] in by and not any(u["where"] == b["name"] for u in by[p["where"]]["uses"]):
                R.add("FAIL", f"{label} {b['name']} provides to {p['where']}, which does not list it in uses")
        for u in b["uses"]:
            if u["where"] in by and not any(p["where"] == b["name"] for p in by[u["where"]]["provides"]):
                R.add("NOTE", f"{label} {b['name']} uses {u['where']}, which does not list it in provides")
    graph = {n: {u["where"] for u in b["uses"] if u["where"] in by} for n, b in by.items()}
    pairs = sorted({tuple(sorted((a, c))) for a in graph for c in graph[a] if a in graph[c]})
    R.ok(not pairs, f"{label} no two parts use each other" + (f" - CIRCLES {pairs}" if pairs else ""))

    def circle(start):
        stack, seen = [(start, [start])], set()
        while stack:
            n, path = stack.pop()
            for m in graph[n]:
                if m == start and len(path) > 2:
                    return path
                if m not in seen and m not in path:
                    seen.add(m)
                    stack.append((m, path + [m]))
        return None
    longer = sorted({tuple(sorted(c)) for c in (circle(s) for s in graph) if c})
    if longer:
        R.add("FAIL", f"{label} longer circles {longer}")


def check(folder: Path) -> Report:
    R = Report()
    pins, chain, l2runs = read(folder / "pins.json"), read(folder / "chain.json"), read(folder / "level2.json")
    escal = read(folder / "escalation.json") if (folder / "escalation.json").is_file() else []
    test = BT.load_test(pins["level2_test"]["name"])          # also checks level 1 against the test's own pin
    texts, l1ids, s_ids = test["_texts"], test["level1"]["chapter_ids"], list(test["level1"]["shared_ids"])
    # ------------------------------------------------------------ 0. pins
    tpl = BT._CH.find_file(pins["level3_template"]["name"], BT.TESTS_DIR, "test file")
    for what, path, want in ([("level 1 document", where(pins["level1"]["file"]), pins["level1"]["sha256"]),
                              ("level 2 test", test["_path"], pins["level2_test"]["sha256"]),
                              ("level 3 template", tpl, pins["level3_template"]["sha256"]),
                              ("referee", where(pins["referee"]["file"]), pins["referee"]["sha256"])]
                             + [("stored method " + Path(m["file"]).name, where(m["file"]), m["sha256"])
                                for m in pins["methods"]]):
        same = Path(path).is_file() and sha(path) == want
        R.ok(same, f"pin {what}: {'same' if same else 'CHANGED or missing'}")
    # ------------------------------------------------------------ 4. names
    names = [n["id"] for n in chain["nodes"]]
    dup = sorted({n for n in names if names.count(n) > 1})
    R.ok(not dup, f"names unique across the tree ({len(names)} nodes)" + (f" - DOUBLES {dup}" if dup else ""))
    nodes = {n["id"]: n for n in chain["nodes"]}
    l2b = {b["name"]: dict(b, chapter=r["chapter"]) for r in l2runs for b in r["reply"]["branches"]}
    runs = [read(p) for p in sorted((folder / "nodes").glob("*.json"))] if (folder / "nodes").is_dir() else []
    # ------------------------------------------------------------ 1. leaves -> their split node
    all_names = set(names)
    for run in runs:
        parent = run["branch"]
        node = nodes[parent]
        lab = f"L{node['level'] + 1} under {parent}:"
        if run["kind"] != "branches":
            R.add("FAIL", f"{lab} no children: the step ended as '{run['kind']}'")
            continue
        req, kids = run["requirements"], run["reply"]["branches"]
        cov = {r for k in kids for r in k["covers"]}
        miss, extra = sorted(set(req) - cov), sorted(cov - set(req))
        R.ok(not miss and not extra, f"{lab} the children cover every requirement of the parent ({len(req)})"
             + (f" - UNCOVERED {miss}" if miss else "") + (f" - FOREIGN {extra}" if extra else ""))
        R.ok({r for r in req if not r.startswith("D")} == set(node["covers"]),
             f"{lab} the requirement list = the parent's covers + its D rules")
        given = node.get("given_rules") or []
        R.ok([req.get(f"D{i}") for i in range(1, len(given) + 1)] == given
             and sum(1 for r in req if r.startswith("D")) == len(given),
             f"{lab} D1-D{len(given)} = the parent's given rules, word for word")
        e = next((x for x in escal if x["branch"] == parent and str(x.get("outcome", "")).startswith("ESCALATED")),
                 None)
        if e:
            R.ok(read(where(e["method_file"]))["rules"] == given,
                 f"{lab} the given rules = the stored method's rules ({Path(e['method_file']).name}), word for word")
        for r in req:
            if not r.startswith("D"):
                R.ok(req[r] == texts.get(r), f"{lab} {r} text = the level 1 text")
        for k in kids:
            word_for_word(R, k, req, lab)
            if not k["covers"]:
                R.add("FAIL", f"{lab} {k['name']} covers nothing")
            if not k["acceptance"]:
                R.add("FAIL", f"{lab} {k['name']} has no acceptance check")
        for r in req:
            ks = [k["name"] for k in kids if r in k["covers"]]
            if len(ks) > 1:
                R.add("NOTE", f"{lab} {r} is covered by {len(ks)} children: {', '.join(ks)}")
        links(R, kids, set(s_ids) | set(l1ids) | all_names | set(texts), lab)
        carried = {u["where"] for k in kids for u in k["uses"]} | {p["where"] for k in kids for p in k["provides"]}
        for kind in ("uses", "provides"):
            for u in node.get(kind) or []:
                R.ok(u["where"] in carried, f"{lab} the parent's {kind} '{u['where']}' ({u['what'][:50]}...) is "
                     + ("carried by a child" if u["where"] in carried else "carried by NO child"))
    # ------------------------------------------------------------ 2. level 2 branches -> level 1 chapters
    for r in l2runs:
        ch, br = r["chapter"], r["reply"]["branches"]
        lab = f"L2 {ch}:"
        cov = {x for b in br for x in b["covers"]}
        miss, extra = sorted(set(l1ids[ch]) - cov), sorted(cov - set(l1ids[ch]))
        R.ok(not miss and not extra, f"{lab} the branches cover every requirement of the chapter ({len(l1ids[ch])})"
             + (f" - UNCOVERED {miss}" if miss else "") + (f" - FOREIGN {extra}" if extra else ""))
        for b in br:
            word_for_word(R, b, texts, lab)
            if not b["acceptance"]:
                R.add("FAIL", f"{lab} {b['name']} has no acceptance check")
            if str(b.get("open_point") or "").strip() and b["size"] == "leaf":
                R.add("NOTE", f"{lab} {b['name']} is a leaf with an open point that nothing decides: "
                              f"'{b['open_point'][:90]}'")
        for x in l1ids[ch]:
            ks = [b["name"] for b in br if x in b["covers"]]
            cut = ((r.get("decisions") or {}).get("parts") or {}).get(x)
            if len(ks) > 1 and cut:
                bad, who = SW.check_parts(texts[x], cut)
                good = not bad and sorted(who) == sorted(ks)
                R.ok(good, f"{lab} {x} is split over {', '.join(ks)}, every word with one builder"
                     + ("" if good else f" - BROKEN {bad or who}"))
            elif len(ks) > 1:
                R.add("NOTE", f"{lab} {x} is covered by {len(ks)} branches: {', '.join(ks)}")
    links(R, list(l2b.values()), set(s_ids) | set(l1ids), "L2 all chapters:")
    for b in l2b.values():
        for p in b["provides"]:
            if p["where"] in l1ids:
                takers = [x["name"] for x in l2b.values() if x["chapter"] == p["where"]
                          and any(u["where"] in (b["name"], b["chapter"]) for u in x["uses"])]
                R.add("PASS" if takers else "NOTE", f"L2 {b['name']} provides '{p['what'][:40]}' to chapter "
                      f"{p['where']}: " + (f"taken by {', '.join(takers)}" if takers
                                           else "NO branch there lists it in uses"))
    # ------------------------------------------------------------ 3. level 1 shared items
    used = {u["where"] for b in l2b.values() for u in b["uses"]} | \
           {u["where"] for run in runs for k in (run.get("reply") or {}).get("branches") or [] for u in k["uses"]}
    for s in s_ids:
        R.add("PASS" if s in used else "NOTE", f"L1 shared {s}: "
              + ("used by a branch or leaf" if s in used else "used by NO branch or leaf"))
    return R


# ====================================================================================== the one result (A51)
def judged(folder: Path, notes: List[str]) -> Dict[str, Dict[str, str]]:
    """The notes of this chain that are judged: {note: entry}. An entry without a decision, reason and name, or for a
    note the check does not give, does not count."""
    p = folder / JUDGEMENTS
    if not p.is_file():
        return {}
    out: Dict[str, Dict[str, str]] = {}
    for e in read(p).get("notes") or []:
        full = all(str(e.get(k) or "").strip() for k in ("decision", "reason", "by"))
        if full and e["decision"].strip().lower() in ("accepted", "defect") and e.get("note") in notes:
            out[e["note"]] = dict(e, decision=e["decision"].strip().lower())
    return out


def run_reasons(chain: Dict[str, Any]) -> List[str]:
    """What the run itself says against a clean chain."""
    return ([f"the run stopped: {chain['stopped']}"] if chain.get("stopped") else []) \
        + [f"problem: {x}" for x in chain.get("problems") or []] \
        + (["a partial chain: not every chapter was run"] if chain["pins"].get("partial") else [])


def verdict(folder: Path) -> Tuple[str, List[str], Report]:
    """(NOT CLEAN / REVIEW / CLEAN, the reasons, the report)."""
    chain = read(folder / "chain.json")
    why = run_reasons(chain)
    if chain.get("stopped"):
        return NOT_CLEAN, why, Report()                       # not a whole tree: nothing to check from the leaves up
    R = check(folder)
    why += [f"FAIL: {x}" for x in R.out["FAIL"]]
    done = judged(folder, R.out["NOTE"])
    why += [f"judged a defect by {e['by']}: {n} ({e['reason']})" for n, e in done.items() if e["decision"] == "defect"]
    if why:
        return NOT_CLEAN, why, R
    todo = [n for n in R.out["NOTE"] if n not in done]
    if todo:
        return REVIEW, [f"not judged: {n}" for n in todo], R
    return CLEAN, [f"accepted by {e['by']}: {n} ({e['reason']})" for n, e in done.items()], R


def write_judgements(folder: Path, notes: List[str]) -> None:
    """The form for judging, one empty entry per NOTE (called by chain_trial only; never over an existing file)."""
    p = folder / JUDGEMENTS
    if notes and not p.exists():
        p.write_text(json.dumps({
            "how": "decision = accepted or defect; reason and by must be filled; then run check_chain_compliance.py on "
                   "this folder again",
            "notes": [{"note": n, "decision": "", "reason": "", "by": ""} for n in notes]},
            ensure_ascii=False, indent=1), encoding="utf-8")


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv
    print(f"check_chain_compliance {CHECK_VERSION}")
    if len(argv) != 2:
        print("[STOP] Name one chain folder: python check_chain_compliance.py chain_<stamp>")
        return 1
    folder = Path(argv[1])
    if not folder.is_absolute() and not folder.is_dir():
        folder = BT.RESULTS_DIR / argv[1]
    if not (folder / "pins.json").is_file():
        print(f"[STOP] {folder} is not a chain folder (no pins.json).")
        return 1
    try:
        word, why, R = verdict(folder)
    except (BT.TrialError, ValueError) as e:
        print(f"[STOP] {e}")
        return 1
    print(f"BOTTOM-UP CHECK of {folder.name}")
    for k in ("FAIL", "NOTE", "PASS"):
        print(f"\n== {k}: {len(R.out[k])}")
        for x in R.out[k]:
            print("  " + x)
    print(f"\n{len(R.out['FAIL'])} FAIL, {len(R.out['NOTE'])} NOTE, {len(R.out['PASS'])} PASS")
    print(f"\nRESULT: {word}")
    for x in why:
        print("  " + x)
    return {CLEAN: 0, NOT_CLEAN: 1, REVIEW: 2}[word]


if __name__ == "__main__":
    sys.exit(main())

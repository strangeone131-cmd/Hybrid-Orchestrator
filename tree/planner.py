r"""tree/planner.py - the PLANNING LINE for a two-level tree: Split, approval, Specify, Inspection, Check (phase 4).

VERSION 1.4.0  (2026-12-05, CR 75; 1.3.0 CR 59; 1.2.0 CR 58; 1.1.0 CR 55 after CR 53; roadmap.md 39, 39.15)

The order of work (39.4 and 39.6):
  1. the TOP NODE is made by code from the design document (level 0)
  2. SPLIT (the maker, Qwen): all children of the top node in one call -> INSPECTION by code -> on a finding,
     the same station tries again with the problems (counted; retry cap; early stop on a repeated problem)
  3. the user APPROVES THE TOP OUTLINE (A / R). Nothing is stored before the A. After the A it is locked.
  4. SPECIFY batch (the maker): every child that needs it, one call per child, each through INSPECTION
  5. CHECK batch (the checker, Gemma - never the maker): every specified child; PASS -> PASSED; FAIL -> routed by
     its reason code (engine/reason_codes.py): back to Specify with the problem and hint, or to the user
  6. 4 and 5 repeat (one model swap at each batch boundary) until every child has passed or waits for the user
  7. LEVEL GATE: the top node passes only when every child has passed
     (1.4.0) and then the COVERAGE CHECK (39.15 item 2, the 100% rule by code): every numbered rule of the design
     document must have been confirmed ok by at least one passed part. Rules no part covers are shown to the user
     as sentences: A = fine, no check needed (the level closes); R = something is missing (the level stays open
     and waits for the user). Only "missing" holds the level.
Everything is saved as it happens (tree/storage.py), so a stopped run can go on with --continue - and only then.
A machine problem (Pinky away, the practice script out of step) STOPS at once and counts nothing.
MODEL SWAPS (1.1.0): before the first call and at every batch boundary where the model changes, the client's
switch_step (CR 53's model-switch step, given by tree_plan.make_clients) runs. A failed switch is a machine stop.
The parts directly under the top node get the DESIGN DOCUMENT in their Specify and Check prompts (review note).
Not yet here: deeper levels and re-splitting a leaf (phase 7), the leaf work orders, real runs on Pinky (phase 5),
change orders (phase 6).

CHANGELOG
---------
1.4.0  2026-12-05  CR 75 (roadmap 39.15 items 1 and 2): the checker answers BY NUMBER (tree/stations 1.4.0). check_one
                   gives read_check() the part's numbers (stations.numbered), so a skipped or doubled number is a
                   slip; the maker's feedback names each failed rule by number WITH its text, looked up by code
                   ("R3.4 (Line 2, backward: Z appears at 6.5 s ...): starts at 6.25 s"), so Qwen sees the rule it
                   broke without the checker copying it. A passed part's confirmed R numbers are kept (tree meta
                   "covered <id>"); at the level gate the COVERAGE CHECK lists every rule no passed part confirmed and
                   asks the user once: A = fine, no check needed (the level closes; logged), R = missing (the level
                   waits, reason NOT_COVERED). The user's design of 2026-12-05: descriptive sentences ("so the person
                   can watch it being typed") need no part, so they never fail a level silently.
1.3.0  2026-12-04  CR 59: the check's verdict comes from stations.read_check() (taken from the checker's LINES, not its
                   last word). A FAIL with no problem text gets the failed lines as its problem, and a problem text
                   that does not hold them gets them added, so the maker always sees the failed lines; a hint "NONE"
                   is dropped; a mismatch between the checker's word and its lines is written into the event's
                   detail, and an overruled FAIL is shown on the screen in one plain line (independent review).
1.2.0  2026-12-04  CR 58: the checker's answer (form version 2, five check sections) is judged by tree/stations.
                   read_check(), the one place for that rule (the same code checker_trial.py uses): a PASS with any
                   line not ok, or with something added, is a counted MODEL_SLIP, as before for the single list;
                   so is a PASS that skips some of the part's own lines. The checker also sees the sibling parts.
1.1.0  2026-12-04  CR 55 (re-based on CR 53's model profiles): a model change runs the client's switch_step (the
                   model-switch step); MODEL_SWITCH is a machine stop. Specify and Check of the parts under the top
                   node get the design document (earlier review note, before phase 5).
                   Independent review before CR 55: a checker's PASS that disagrees with its own items (an item not
                   ok, or no items) is a counted MODEL_SLIP, not a pass; after R the message says how to get a new
                   split (--continue: the top node is kept, so a plain second run answers EXISTS).
1.0.0  2026-12-04  new (first draft, staged but never applied): phase 4 of the tree redesign. Review fixes before CR 55: a top split that waits for
                   the user stays ESCALATED on --continue (before, the empty level "passed" with 0 parts); a level
                   with no parts never passes; a machine stop is logged on N1 (before, on the model's name); leftover
                   parts of a run stopped while the outline was being stored are cleared before a new split; a
                   --continue whose checker made a part still waiting for its check is refused (no self-check
                   when models are chosen per run).
"""

import re
from typing import Any, Callable, Dict, List, Optional

import conductor_config as cfg
from engine import reason_codes as RC
from local_planner_client import PlannerError
from tree import stations
from tree import rules as RULES
from tree.inspection import inspect_split, inspect_specify
from tree.storage import TreeStore, TreeError

MACHINE_KINDS = {"NO_PINKY", "MODEL_MISSING", "WORKER_BUSY", "NETWORK", "SERVER", "BAD_REQUEST", "PRACTICE",
                 "MODEL_SWITCH"}
TOP = "N1"


def design_title(text: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+)$", text or "", re.MULTILINE)
    return (m.group(1).strip() if m else fallback)[:60]


def outline_text(top: Dict[str, Any], answer: Dict[str, Any]) -> str:
    lines = [f"TOP OUTLINE for {top['name']} ({len(answer['children'])} parts)"]
    for i, c in enumerate(answer["children"], 1):
        lines.append(f"  {top['id']}.{i}  {c['name']}: {c['purpose']}")
        lines.append(f"        owns: {', '.join(c['owned_classes']) or '-'}")
        lines.append(f"        provides: {'; '.join(c['provides']) or '-'}")
        lines.append(f"        needs: {'; '.join(c['needs']) or '-'}")
    lines.append(f"  Covers all: {answer['covers_all']}")
    return "\n".join(lines)


class TreePlanner:
    def __init__(self, store: TreeStore, maker, checker, design_name: str, design_text: str,
                 approve: Callable[[str], bool], say: Callable[[str], None] = print):
        if maker.model == checker.model:
            raise ValueError("The maker and the checker must be different models (no model checks its own work).")
        self.store, self.maker, self.checker = store, maker, checker
        self.design_name, self.design_text = design_name, design_text
        self.approve, self.say = approve, say
        self.loaded = ""            # the model in use now; a change is one model swap
        self.swaps = 0
        self.cap = int(cfg.TREE_RETRY_CAP)

    # ---------------------------------------------------------------- small helpers
    def _use(self, client) -> None:
        """(1.1.0) A model change runs the client's model-switch step (if it has one). Raises PlannerError."""
        if self.loaded == client.model:
            return
        if self.loaded:
            self.swaps += 1
            self.say(f"  -- model swap at the batch boundary: {self.loaded} -> {client.model}")
        step = getattr(client, "switch_step", None)
        if step is not None:
            step()
        self.loaded = client.model

    def _escalate(self, node_id: str, code: str, detail: str) -> None:
        self.store.set_status(node_id, "ESCALATED")
        self.store.log(node_id, "route", "ESCALATED", reason_code=code, detail=detail)
        self.say(f"  {node_id}: WAITS FOR YOU ({code}) - {detail}")

    def _failed_try(self, node_id: str, station: str, model: str, code: str, problem: str) -> bool:
        """Count one failed try. False = stop trying (escalated: repeated problem or retry cap)."""
        earlier = self.store.row(node_id)["problems"]
        tries = self.store.count_try(node_id, problem)
        self.store.log(node_id, station, "FAIL", model, code, problem)
        self.say(f"  {node_id}: {station} FAIL ({code}) try {tries} of {self.cap}: {problem}")
        core = lambda t: str(t).split(" (hint:")[0]          # the problem itself, without the checker's hint
        if RC.is_repeated([core(p) for p in earlier], core(problem)):
            self._escalate(node_id, "REPEATED_PROBLEM", problem)
            return False
        if tries >= self.cap:
            self._escalate(node_id, "RETRY_CAP", f"{tries} tries used")
            return False
        return True

    # ---------------------------------------------------------------- the top node and its split
    def make_top(self) -> Dict[str, Any]:
        top = {"id": TOP, "parent": None, "name": design_title(self.design_text, self.design_name), "level": 0,
               "kind": "branch", "purpose": f"the whole program described in the design document {self.design_name}",
               "contract": {"provides": [], "needs": []}, "constraints": [],
               "acceptance": ["the program does everything the design document describes"],
               "owned_classes": [], "children": [], "work_order": None}
        self.store.add_node(top)
        self.store.set_design(self.design_name, self.design_text)
        self.store.log(TOP, "top", "MADE", detail=self.design_name)
        return top

    def split_top(self, top: Dict[str, Any]) -> str:
        """Returns 'OK', 'REJECTED' or 'ESCALATED'."""
        feedback: List[str] = []
        self.store.remove_children(TOP)     # (review fix) leftovers of a run stopped while the outline was being stored
        self._use(self.maker)
        while True:
            try:
                answer = stations.split(self.maker, top, self.design_text, self.store.registry_summary(), feedback)
            except stations.StationRefused as e:
                self._escalate(TOP, e.kind, e.message)
                return "ESCALATED"
            except PlannerError as e:
                if e.kind in MACHINE_KINDS:
                    raise
                if not self._failed_try(TOP, "split", self.maker.model, "MODEL_SLIP", f"{e.kind}: {e.message}"):
                    return "ESCALATED"
                continue
            findings = inspect_split(top, answer, self.store)
            if not findings:
                break
            feedback = [p for _, p in findings]
            code = findings[0][0]
            if not self._failed_try(TOP, "inspection", self.maker.model, code, "; ".join(feedback)):
                return "ESCALATED"
        self.store.log(TOP, "split", "PASS", self.maker.model, detail=f"{len(answer['children'])} children")
        text = outline_text(top, answer)
        self.say(text)
        if not self.approve(text):
            self.store.log(TOP, "approval", "REJECTED", detail="the user said R; nothing stored")
            return "REJECTED"
        self.store.log(TOP, "approval", "APPROVED", detail="top outline locked")
        ids = []
        for i, c in enumerate(answer["children"], 1):
            node = {"id": f"{TOP}.{i}", "parent": TOP, "name": c["name"], "level": 1, "kind": "leaf",
                    "purpose": c["purpose"], "contract": {"provides": c["provides"], "needs": c["needs"]},
                    "constraints": [], "acceptance": ["(to be specified)"], "owned_classes": c["owned_classes"],
                    "children": [], "work_order": None}
            self.store.add_node(node)
            for cls in c["owned_classes"]:
                self.store.register(cls, node["id"])
            self.store.set_needs(node["id"], c["needs"])
            ids.append(node["id"])
        top = dict(top, children=ids)
        self.store.save_node(top)
        self.store.set_status(TOP, "SPLIT_DONE")
        return "OK"

    # ---------------------------------------------------------------- one child through Specify + Inspection
    def specify_one(self, node_id: str) -> None:
        node, top = self.store.node(node_id), self.store.node(TOP)
        siblings = self.store.children(TOP)
        problems = self.store.row(node_id)["problems"]
        feedback = problems[-1:] if self.store.row(node_id)["status"] == "RESPECIFY" else []
        while True:
            try:
                answer = stations.specify(self.maker, node, top, siblings, self.store.registry_summary(), feedback,
                                          design_text=self.design_text)
            except stations.StationRefused as e:
                self._escalate(node_id, e.kind, e.message)
                return
            except PlannerError as e:
                if e.kind in MACHINE_KINDS:
                    raise
                if not self._failed_try(node_id, "specify", self.maker.model, "MODEL_SLIP", f"{e.kind}: {e.message}"):
                    return
                continue
            findings = inspect_specify(node, answer, siblings, top, self.store)
            if not findings:
                break
            feedback = [p for _, p in findings]
            if not self._failed_try(node_id, "inspection", self.maker.model, findings[0][0], "; ".join(feedback)):
                return
        node = dict(node, kind=answer["kind"], purpose=answer["purpose"],
                    contract={"provides": answer["provides"], "needs": answer["needs"]},
                    constraints=answer["constraints"], acceptance=answer["acceptance"],
                    owned_classes=answer["owned_classes"])
        self.store.save_node(node)
        self.store.set_needs(node_id, answer["needs"])
        self.store.set_status(node_id, "SPECIFIED")
        self.store.log(node_id, "specify", "PASS", self.maker.model, detail=answer["kind"])
        self.say(f"  {node_id} {node['name']}: specified ({answer['kind']}, {len(answer['acceptance'])} acceptance "
                 "items) and passed the inspection")

    # ---------------------------------------------------------------- one child through the checker
    def check_one(self, node_id: str) -> None:
        node, top = self.store.node(node_id), self.store.node(TOP)
        try:
            verdict = stations.check(self.checker, node, top, design_text=self.design_text,
                                     siblings=self.store.children(TOP))
        except stations.StationRefused as e:
            self._escalate(node_id, e.kind, e.message)
            return
        except PlannerError as e:
            if e.kind in MACHINE_KINDS:
                raise
            self._failed_try(node_id, "check", self.checker.model, "MODEL_SLIP", f"checker: {e.kind}: {e.message}")
            return                      # stays SPECIFIED: checked again in the next batch
        numbers = stations.numbered(node, top, self.design_text)   # (1.4.0) the lines by number
        judged = stations.read_check(verdict, node, numbers)       # (1.2.0) one rule, in tree/stations.py
        if judged["verdict"] is None:
            self._failed_try(node_id, "check", self.checker.model, "BAD_FORM", "checker: " + judged["why"])
            return
        if not judged["usable"]:
            # (1.3.0) a PASS by the lines that skipped some of the part's own lines: incomplete evidence, a checker
            # slip - counted, and the part is checked again in the next batch.
            self._failed_try(node_id, "check", self.checker.model, "MODEL_SLIP", "checker: " + judged["why"])
            return
        if judged["verdict"] == "PASS":                          # (1.3.0) the verdict of the LINES
            self.store.set_meta(f"covered {node_id}", ",".join(judged["ok_rules"]))   # (1.4.0) for the coverage
            self.store.set_status(node_id, "PASSED")
            self.store.log(node_id, "check", "PASS", self.checker.model, detail=judged["why"])
            self.say(f"  {node_id} {node['name']}: PASSED (signed off by {self.checker.model})")
            if judged["mismatch"]:                               # (1.3.0) an overruled FAIL is shown, plainly
                said = verdict["problem"].strip()[:200] or "no reason given"
                self.say(f"    (the checker wrote FAIL: {said}; its lines are all ok, so the part passes by the lines)")
            return
        code = verdict["reason_code"] if verdict["reason_code"] != "NONE" else "CHECK_FAILED"
        texts = {r["id"]: r["text"] for sec in numbers.values() for r in sec}     # (1.4.0) number -> its text
        named = [f"{i} ({texts[i]}): {line.split(': ', 1)[1]}" if i in texts else line
                 for i, line in zip(judged["not_ok_ids"], judged["not_ok"])]
        evidence = "; ".join(named + [f"added: {a}" for a in judged["added"]])
        text = verdict["problem"].strip() if verdict["problem"].strip().upper() not in ("", "NONE") else evidence
        if evidence and evidence not in text:                    # (1.3.0) the maker always gets the failed lines
            text = text.rstrip(". ") + f" (failed lines: {evidence[:1200]})"  # (the early stop still sees a repeat)
        problem = text + (f" (hint: {verdict['hint']})" if verdict["hint"].strip().upper() not in ("", "NONE") else "")
        route = RC.route_for(code)
        if not self._failed_try(node_id, "check", self.checker.model, code, problem):
            return
        if route in (RC.ROUTE_RETRY, RC.ROUTE_PARENT, RC.ROUTE_OWNER):
            # PARENT / OWNER: the top outline is approved and locked, so the child must keep it: back to Specify.
            self.store.set_status(node_id, "RESPECIFY")
        elif route == RC.ROUTE_RESPLIT:
            self._escalate(node_id, code, "re-splitting a leaf comes with full depth (phase 7)")
        else:
            self._escalate(node_id, code, problem)

    def uncovered(self, kids: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """(1.4.0) The rules of the top node's parent rules (the design document's numbered rules) that no passed
        child confirmed ok in its check (39.15 item 2)."""
        covered = set()
        for k in kids:
            covered |= {i for i in self.store.meta(f"covered {k['id']}").split(",") if i}
        return [r for r in RULES.parent_rules(self.store.node(TOP), self.design_text) if r["id"] not in covered]

    # ---------------------------------------------------------------- the whole line
    def run(self, go_on: bool = False) -> Dict[str, Any]:
        """Returns {result: PASSED | ESCALATED | REJECTED | STOPPED | EXISTS, swaps, message}."""
        top = self.store.root()
        if top is not None and not go_on:
            return {"result": "EXISTS", "swaps": 0,
                    "message": "A tree already exists for this project. It goes on only when you say so: --continue."}
        if top is not None:                                    # (review fix) a resume with other models
            made = {}
            for e in self.store.events():
                if e["station"] == "specify" and e["outcome"] == "PASS":
                    made[e["node"]] = e["model"]
            own = [n for n in self.store.ids_with_status("SPECIFIED", 1) if made.get(n) == self.checker.model]
            if own:
                return {"result": "STOPPED", "swaps": 0,
                        "message": f"{', '.join(own)} were made by {self.checker.model}, which is now the checker. No "
                                   "model checks its own work: go on with the models used before, or another checker."}
        try:
            if top is None:
                top = self.make_top()
            if self.store.row(TOP)["status"] == "NEW":
                outcome = self.split_top(top)
                if outcome == "REJECTED":                              # (review fix before CR 55)
                    return {"result": outcome, "swaps": self.swaps,
                            "message": "top outline: REJECTED. Nothing below the top node was stored. For a new "
                                       "split, run the same command again with --continue."}
                if outcome != "OK":
                    return {"result": outcome, "swaps": self.swaps, "message": f"top outline: {outcome}"}
            if self.store.row(TOP)["status"] == "ESCALATED":          # (review fix) the split waits for the user
                return {"result": "ESCALATED", "swaps": self.swaps,
                        "message": "the top split waits for you (see the events); nothing below it was planned."}
            while True:
                todo = self.store.ids_with_status("NEW", 1) + self.store.ids_with_status("RESPECIFY", 1)
                todo.sort(key=lambda i: int(i.split(".")[-1]))
                if todo:
                    self.say(f"SPECIFY BATCH ({self.maker.model}): {', '.join(todo)}")
                    self._use(self.maker)
                    for nid in todo:
                        self.specify_one(nid)
                to_check = self.store.ids_with_status("SPECIFIED", 1)
                if to_check:
                    self.say(f"CHECK BATCH ({self.checker.model}): {', '.join(to_check)}")
                    self._use(self.checker)
                    for nid in to_check:
                        self.check_one(nid)
                if not todo and not to_check:
                    break
        except PlannerError as e:
            self.store.log(TOP, "machine", "STOPPED", self.loaded, "MACHINE", f"{e.kind}: {e.message}")
            return {"result": "STOPPED", "swaps": self.swaps,
                    "message": f"STOPPED ({e.kind}): {e.message.rstrip('.')}. Nothing was counted for it; everything done so far "
                               "is saved. Fix the cause, then go on with --continue."}
        kids = self.store.children(TOP)
        waiting = [k["id"] for k in kids if self.store.row(k["id"])["status"] != "PASSED"]
        if not kids:                                                   # (review fix) never pass an empty level
            return {"result": "ESCALATED", "swaps": self.swaps, "message": "the top node has no parts: nothing to pass."}
        if waiting:
            return {"result": "ESCALATED", "swaps": self.swaps,
                    "message": f"level 1 is NOT closed: {', '.join(waiting)} wait for you (see the events)."}
        uncovered = self.uncovered(kids)                              # (1.4.0) the coverage check
        if uncovered:
            listing = "\n".join(f"  {r['id']}  {r['text']}" for r in uncovered)
            self.say(f"COVERAGE: {len(uncovered)} rule(s) of the design document were confirmed by NO part:\n"
                     f"{listing}\nA = fine, no check needed (the level closes)   R = something is missing "
                     "(the level stays open and waits for you)")
            ids = ", ".join(r["id"] for r in uncovered)
            if not self.approve("coverage"):
                self.store.log(TOP, "coverage", "ESCALATED", reason_code="NOT_COVERED", detail=f"missing: {ids}")
                return {"result": "ESCALATED", "swaps": self.swaps,
                        "message": f"level 1 is NOT closed: you marked rules no part covers as missing ({ids}). "
                                   "See the events; go on with --continue when it is settled."}
            self.store.log(TOP, "coverage", "ACCEPTED", detail=f"not covered, accepted by the user: {ids}")
        else:
            self.store.log(TOP, "coverage", "PASS", detail="every rule confirmed by at least one part")
        self.store.set_status(TOP, "PASSED")
        self.store.log(TOP, "level gate", "PASS", detail=f"all {len(kids)} children passed")
        deeper = [k["id"] for k in kids if k["kind"] == "branch"]
        return {"result": "PASSED", "swaps": self.swaps,
                "message": f"level 1 closed: all {len(kids)} parts passed."
                           + (f" Branches to split further from phase 7: {', '.join(deeper)}." if deeper else "")}

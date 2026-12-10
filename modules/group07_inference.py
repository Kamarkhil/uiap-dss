"""
Group 7 — Academic Rules and Logical Inference Engine
UIAP-DSS (University Intelligent Academic Planning and Decision Support System)
Afghan International Islamic University — AI Techniques, Dr. Rohani Rohan

Implements forward chaining and backward chaining over a restricted
Horn-clause rule language, using facts supplied by Group 6
(Knowledge Representation).

GROUP 6 COMPATIBILITY (checked 2026-12-09 by reading the
group06-knowledge branch of https://github.com/Kamarkhil/uiap-dss;
Group 6's code was NOT run or imported):
  Group 6 predicates (modules/group06_knowledge.py, SIGNATURES) are:
    teaches(L, C), located_in(R, B), has_equipment(R, E),
    requires_equipment(C, E), has_capacity(R, N), enrollment(C, N),
    accessible(R, bool), room_status(R, "available"|"occupied"|"unavailable"),
    available_at(R, Slot).
  Facts are dicts {"predicate": ..., "arguments": [...]}.
  This module therefore uses has_capacity (not "capacity"),
  room_status(R, "available") (not "room_available"),
  accessible(R, true) (not a bare accessible(R) fact), and
  available_at for slot availability. Derived Group 7 predicates
  (eligible_room, ineligible_room, lecturer_conflict, ...) are
  Group 7's own and are not stored by Group 6.
  "scheduled" / "scheduled_in" are NOT Group 6 predicates: they come
  from Group 4's timetable (payload), never through Group 6's KB,
  whose add_fact() would reject them.
  The branch as pushed has EMPTY data/*.json files and no
  data/knowledge_facts.json; Group 6's own run() cannot work until
  `python data/generate_synthetic.py` is run in the repo. This
  module's sample data in data/ therefore mirrors the generated
  dataset (same rooms/courses/lecturers), so it works standalone.

Public interface (shared contract, Section 6 of the project document):
    def run(input_data: dict) -> dict

    Task: "infer_rules"
    Payload (mandatory fields):
        facts   : list of facts (see load_facts), OR
        rooms / courses / lecturers : lists of entity dicts, converted to facts
        query   : e.g. "eligible_room(R101, AI501)" or
                  {"predicate": "eligible_room", "args": ["R101", "AI501"]}
                  Variables are written "?R", "?C", ...
        rules   : optional list of rules (default: data/rules.json / DEFAULT_RULES)
        method  : "forward" | "backward" | "both"  (default "both")

    Response: the common wrapper — request_id, module, status
    (success / no_solution / invalid_input / error), result, explanation,
    metrics {runtime_ms}, error.

What this module does NOT claim:
  * It is not unrestricted first-order theorem proving. Rules are Horn
    clauses (one positive head, a conjunction of premises) plus three
    documented, restricted extensions used only where Horn clauses alone
    cannot express the rule:
      - builtin comparisons (gte, lt, neq, ...) for numbers / inequality,
      - a "forall" premise for equipment ("every required item is present"),
      - an explicit-negative premise, proved only by an explicit negative
        fact — never by mere absence of a fact.
  * An unproven conclusion is "unknown", NOT "false", unless an explicit
    negative fact exists or the opposite predicate (e.g. ineligible_room)
    is itself proved. Equipment and room status are the documented
    closed-world exceptions: rooms.json lists *all* equipment a room has,
    so a room that does not list an item is taken to lack it — that fact
    is materialised as lacks_equipment(R, E) by the data loader, so the
    inference engine itself still only reasons from explicit facts.
  * Contradictory facts (P and not_P) are detected and reported, not
    silently ignored.

Dependencies: Python 3.11+ standard library only. No NumPy, no paid API.
Group 6 dependency: facts are accepted in the formats Group 6 produces
(see load_facts). If Group 6's module is importable, load_g6_facts()
tries it first; otherwise the sample data in data/ is used. Until Group 6
is integrated, every other group is served by the mock / sample facts
exactly as the project document prescribes (Section 3, Stage 1).
"""

from __future__ import annotations

import copy
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

MODULE_NAME = "group07_inference"
VERSION = "1.0"

# ---------------------------------------------------------------------------
# Atom representation
# ---------------------------------------------------------------------------
# A fact / goal is a tuple: (predicate: str, args: tuple)
#   e.g. ("teaches", ("L01", "AI501")), ("capacity", ("R101", 40))
# A variable is a string starting with "?" — e.g. "?R", "?C", "?Cap".
# Constants are strings, ints, floats or bools.

Atom = Tuple[str, tuple]


def is_var(token: Any) -> bool:
    return isinstance(token, str) and token.startswith("?")


def parse_atom(text: str) -> Atom:
    """Parse 'eligible_room(R101, AI501)' or 'has_capacity(R101, 40)'.

    Also accepts a bare predicate 'room_status(R101, available)' and a negated
    form 'not eligible_room(R101, AI501)' / '~eligible_room(...)'.
    A leading '?' variable is kept as-is. Numbers become int/float.
    """
    text = text.strip()
    negated = False
    if text.startswith("~"):
        negated = True
        text = text[1:].strip()
    elif text.lower().startswith("not "):
        negated = True
        text = text[4:].strip()
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*$", text, re.S)
    if not m:
        # bare predicate with no arguments, e.g. "class_can_proceed"
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", text):
            pred = text
            args: tuple = ()
        else:
            raise ValueError(f"Cannot parse atom: {text!r}")
    else:
        pred = m.group(1)
        raw = m.group(2).strip()
        args = tuple(_parse_value(a.strip()) for a in _split_args(raw)) if raw else ()
    if negated:
        pred = "not_" + pred
    return (pred, args)


def _split_args(raw: str) -> List[str]:
    parts, depth, cur = [], 0, ""
    for ch in raw:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return parts


def _parse_value(token: str) -> Any:
    token = token.strip().strip('"').strip("'")
    if is_var(token):
        return token
    try:
        return int(token)
    except ValueError:
        pass
    try:
        return float(token)
    except ValueError:
        pass
    if token.lower() == "true":
        return True
    if token.lower() == "false":
        return False
    return token


def format_atom(atom: Atom) -> str:
    pred, args = atom
    return f"{pred}({', '.join(str(a) for a in args)})"


def format_fact(fact: Atom) -> str:
    return format_atom(fact)


# ---------------------------------------------------------------------------
# Unification / substitution
# ---------------------------------------------------------------------------

def apply_subst(args: tuple, subst: Dict[str, Any]) -> tuple:
    out = []
    for a in args:
        if is_var(a):
            out.append(subst.get(a, a))
        else:
            out.append(a)
    return tuple(out)


def apply_subst_atom(atom: Atom, subst: Dict[str, Any]) -> Atom:
    return (atom[0], apply_subst(atom[1], subst))


def unify(pattern_args: tuple, fact_args: tuple,
          subst: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """Unify a pattern (may contain ?variables) with ground fact args.

    Returns a new substitution, or None if they cannot unify.
    A variable already bound must match the same value (occurs-check is
    unnecessary here: variables never bind to terms containing variables
    in this restricted language).
    """
    subst = dict(subst or {})
    if len(pattern_args) != len(fact_args):
        return None
    for pat, val in zip(pattern_args, fact_args):
        if is_var(pat):
            if pat in subst:
                if subst[pat] != val:
                    return None
            else:
                subst[pat] = val
        else:
            if pat != val:
                return None
    return subst


def subst_to_str(subst: Dict[str, Any]) -> Dict[str, str]:
    return {k: str(v) for k, v in subst.items()}


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------
# A rule is a dict:
#   {"rule_id": "R1", "name": "...", "description": "...",
#    "head": {"predicate": "eligible_room", "args": ["?R", "?C"]},
#    "body": [ <premise>, ... ]}
# A premise is one of:
#   {"predicate": "...", "args": [...]}                       atom
#   {"predicate": "...", "args": [...], "negated": true}      explicit negative
#   {"builtin": "gte"|"gt"|"lte"|"lt"|"eq"|"neq", "args": [...]}
#   {"forall": {"var": "?E",
#               "in":  {"predicate": "...", "args": [...]},
#               "check": {"predicate": "...", "args": [...]}}}

BUILTINS = {"gte", "gt", "lte", "lt", "eq", "neq"}


def rule_head_atom(rule: dict) -> Atom:
    h = rule["head"]
    return (h["predicate"], tuple(h["args"]))


def premise_to_atom(premise: dict) -> Atom:
    return (premise["predicate"], tuple(premise.get("args", [])))


def eval_builtin(name: str, args: tuple) -> Optional[bool]:
    """Evaluate a builtin. Returns None if an argument is still unbound."""
    if any(is_var(a) for a in args):
        return None
    try:
        if name == "gte":
            return args[0] >= args[1]
        if name == "gt":
            return args[0] > args[1]
        if name == "lte":
            return args[0] <= args[1]
        if name == "lt":
            return args[0] < args[1]
        if name == "eq":
            return args[0] == args[1]
        if name == "neq":
            return args[0] != args[1]
    except TypeError:
        return False
    raise ValueError(f"Unknown builtin: {name!r}")

# ---------------------------------------------------------------------------
# Default rules (mirrored in data/rules.json — the file is the source of
# truth for the report; this copy lets the module run standalone)
# ---------------------------------------------------------------------------

def _atom(pred, *args):
    return {"predicate": pred, "args": list(args)}


def _rule(rid, name, head_pred, head_args, body, description=""):
    return {"rule_id": rid, "name": name, "description": description,
            "head": {"predicate": head_pred, "args": list(head_args)},
            "body": body}


DEFAULT_RULES: List[dict] = [
    _rule("R1", "eligible_room", "eligible_room", ["?R", "?C"], [
        _atom("sufficient_capacity", "?R", "?C"),
        _atom("equipment_satisfied", "?R", "?C"),
        _atom("room_status", "?R", "available"),
    ], "A room is eligible for a course if it has enough capacity, "
       "satisfies all equipment needs, and is available "
       "(Group 6: room_status(R, \"available\"))."),
    _rule("R2", "sufficient_capacity", "sufficient_capacity", ["?R", "?C"], [
        _atom("has_capacity", "?R", "?Cap"),
        _atom("enrollment", "?C", "?Enr"),
        {"builtin": "gte", "args": ["?Cap", "?Enr"]},
    ], "Capacity is sufficient when room capacity >= course enrolment "
       "(Group 6 predicate: has_capacity)."),
    _rule("R3", "equipment_satisfied", "equipment_satisfied", ["?R", "?C"], [
        _atom("course", "?C"),
        _atom("room", "?R"),
        {"forall": {"var": "?E",
                    "in": _atom("requires_equipment", "?C", "?E"),
                    "check": _atom("has_equipment", "?R", "?E")}},
    ], "Equipment is satisfied when every item the course requires is "
       "present in the room (vacuously true if the course requires none)."),
    _rule("R4", "ineligible_room_equipment", "ineligible_room", ["?R", "?C"], [
        _atom("requires_equipment", "?C", "?E"),
        _atom("lacks_equipment", "?R", "?E"),
    ], "A room is ineligible if it lacks an item the course requires. "
       "lacks_equipment is materialised by the loader (closed-world on "
       "the equipment list in rooms.json)."),
    _rule("R5", "ineligible_room_capacity", "ineligible_room", ["?R", "?C"], [
        _atom("has_capacity", "?R", "?Cap"),
        _atom("enrollment", "?C", "?Enr"),
        {"builtin": "lt", "args": ["?Cap", "?Enr"]},
    ], "A room is ineligible if its capacity is below the enrolment."),
    _rule("R6", "lecturer_conflict", "lecturer_conflict", ["?L", "?S"], [
        _atom("teaches", "?L", "?C1"),
        _atom("teaches", "?L", "?C2"),
        _atom("scheduled", "?C1", "?S"),
        _atom("scheduled", "?C2", "?S"),
        {"builtin": "neq", "args": ["?C1", "?C2"]},
    ], "A lecturer has a conflict if two different courses they teach "
       "are scheduled in the same slot."),
    _rule("R7", "room_conflict", "room_conflict", ["?R", "?S"], [
        _atom("scheduled_in", "?C1", "?R", "?S"),
        _atom("scheduled_in", "?C2", "?R", "?S"),
        {"builtin": "neq", "args": ["?C1", "?C2"]},
    ], "A room has a conflict if two different courses are scheduled "
       "in it in the same slot."),
    _rule("R8", "lab_eligible", "lab_eligible", ["?R", "?C"], [
        _atom("eligible_room", "?R", "?C"),
        _atom("has_equipment", "?R", "computers"),
        _atom("requires_equipment", "?C", "computers"),
    ], "A laboratory is eligible for a practical course if it is an "
       "eligible room, the room has computers, and the course requires "
       "computers (Group 6 RULE07). Group 6 stores no separate lab "
       "flag; in the shared dataset a room has computers exactly when "
       "it is a lab (LAB1–LAB4)."),
    _rule("R9", "accessible_room", "accessible_room", ["?R", "?C"], [
        _atom("eligible_room", "?R", "?C"),
        _atom("accessible", "?R", True),
    ], "An eligible room that is accessible (Group 6: "
       "accessible(R, true), Group 6 RULE06)."),
    _rule("R10", "needs_alternative", "needs_alternative", ["?C"], [
        _atom("scheduled_in", "?C", "?R", "?S"),
        _atom("room_status", "?R", "unavailable"),
    ], "A course needs an alternative room if its scheduled room "
       "has become unavailable (Group 6: room_status(R, \"unavailable\")) "
       "— the trigger Group 5 plans around. Note: scheduled_in is a "
       "Group 4 timetable fact, not a Group 6 fact."),
    _rule("R11", "eligible_in_slot", "eligible_in_slot", ["?R", "?C", "?S"], [
        _atom("eligible_room", "?R", "?C"),
        _atom("available_at", "?R", "?S"),
    ], "A room is eligible for a course in a given slot if it is an "
       "eligible room and Group 6 records it as available at that "
       "slot (available_at, Group 6 RULE08 Timeslot)."),
]

# Opposite predicates: proving the opposite makes the query FALSE
# (rather than merely unknown). Only these pairs are used.
OPPOSITES = {
    "eligible_room": "ineligible_room",
    "sufficient_capacity": "ineligible_room",
}


# ---------------------------------------------------------------------------
# Fact loading — the Group 6 boundary
# ---------------------------------------------------------------------------

def parse_fact(value: Any) -> Atom:
    """Accept one fact in any format Group 6 / the data files use."""
    if isinstance(value, (list, tuple)) and len(value) == 2 and isinstance(value[0], str):
        pred, args = value
        return (pred, tuple(_parse_value(str(a)) if isinstance(a, str) else a for a in args))
    if isinstance(value, dict):
        if "fact" in value:
            return parse_atom(str(value["fact"]))
        if "predicate" in value:
            pred = str(value["predicate"])
            args = value.get("args", value.get("arguments", []))
            neg = value.get("negated", False)
            if neg and not pred.startswith("not_"):
                pred = "not_" + pred
            return (pred, tuple(_parse_value(str(a)) if isinstance(a, str) else a for a in args))
        raise ValueError(f"Unrecognised fact dict: {value!r}")
    if isinstance(value, str):
        return parse_atom(value)
    raise ValueError(f"Unrecognised fact: {value!r}")


def load_facts(raw: Any) -> List[Atom]:
    """Accept a list of facts, a Group 6 run() response, or a dict
    with a 'facts' key. Returns a de-duplicated list, in input order."""
    if raw is None:
        return []
    if isinstance(raw, dict):
        if "result" in raw and isinstance(raw["result"], dict):
            res = raw["result"]
            raw = res.get("facts", res.get("matching_facts", res.get("relationships", [])))
        elif "facts" in raw:
            raw = raw["facts"]
        elif "matching_facts" in raw:
            raw = raw["matching_facts"]
        else:
            raise ValueError("Fact dict must contain 'facts' or a Group 6 'result'")
    if isinstance(raw, str):
        raw = [raw]
    facts: List[Atom] = []
    seen: Set[Atom] = set()
    for item in raw:
        f = parse_fact(item)
        if f not in seen:
            seen.add(f)
            facts.append(f)
    return facts


def load_rules(raw: Any) -> List[dict]:
    """Accept a list of rule dicts, or a string in Horn-clause form
    'head :- body1, body2.' (one rule per line)."""
    if raw is None:
        return copy.deepcopy(DEFAULT_RULES)
    if isinstance(raw, str):
        rules = []
        for i, line in enumerate(raw.strip().splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            head_s, _, body_s = line.rstrip(".").partition(":-")
            head = parse_atom(head_s.strip())
            body = []
            if body_s.strip():
                for part in _split_args(body_s.strip()):
                    body.append({"predicate": part.strip().split("(")[0],
                                 "args": list(parse_atom(part.strip())[1])})
            rules.append({"rule_id": f"R{i}", "name": head[0],
                          "description": "", "head": {"predicate": head[0],
                          "args": list(head[1])}, "body": body})
        return rules
    return copy.deepcopy(raw)


def load_facts_from_data(rooms=None, courses=None, lecturers=None) -> List[Atom]:
    """Convert shared JSON entities (Section 5) into Group 6-style facts.

    This is the fallback the project document prescribes when a group's
    module is not yet available: derive the same facts Group 6 would
    store, from the same shared entity files, with the same IDs.
    Equipment is closed-world here: rooms.json lists every item a room
    has, so lacks_equipment(R, E) is materialised for every item some
    course requires that the room does not list.
    """
    rooms = rooms or []
    courses = courses or []
    lecturers = lecturers or []
    facts: List[Atom] = []
    seen: Set[Atom] = set()

    def add(pred, *args):
        f = (pred, tuple(args))
        if f not in seen:
            seen.add(f)
            facts.append(f)

    required_equipment: Set[str] = set()
    for c in courses:
        for e in c.get("required_equipment", []) or []:
            required_equipment.add(e)
    def _eid(entity, *keys):
        for k in keys:
            if entity.get(k):
                return entity[k]
        return None
    for c in courses:
        cid = _eid(c, "course_id", "id")
        if not cid:
            continue
        add("course", cid)
        add("enrollment", cid, int(c.get("enrollment", 0)))
        add("sessions_per_week", cid, int(c.get("sessions_per_week", 1)))
        if c.get("lecturer_id"):
            add("teaches", c["lecturer_id"], cid)
        for e in c.get("required_equipment", []) or []:
            add("requires_equipment", cid, e)
    for lec in lecturers:
        lid = _eid(lec, "lecturer_id", "id")
        if not lid:
            continue
        add("lecturer", lid)
        if lec.get("name"):
            add("lecturer_name", lid, lec["name"])
    for r in rooms:
        rid = _eid(r, "room_id", "id")
        if not rid:
            continue
        add("room", rid)
        # Group 6 predicates (see module header): has_capacity,
        # room_status(R, status), accessible(R, bool).
        add("has_capacity", rid, int(r.get("capacity", 0)))
        add("located_in", rid, r.get("building_id", r.get("building", "B1")))
        for e in r.get("equipment", []) or []:
            add("has_equipment", rid, e)
        add("accessible", rid, bool(r.get("accessible", False)))
        add("room_status", rid, str(r.get("status", "available")).lower())
        for e in sorted(required_equipment):
            if e not in (r.get("equipment", []) or []):
                add("lacks_equipment", rid, e)
    return facts


def load_default_dataset(base: Optional[Path] = None) -> Tuple[List[Atom], List[dict]]:
    """Load data/*.json next to this module (or in the project root)."""
    root = base or Path(__file__).resolve().parent.parent
    data_dir = root / "data"
    if not data_dir.exists():
        data_dir = Path(__file__).resolve().parent / "data"
    def _read(name):
        p = data_dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    rooms = _read("rooms.json")
    courses = _read("courses.json")
    lecturers = _read("lecturers.json")
    facts = load_facts_from_data(rooms, courses, lecturers)
    facts += load_facts(_read("facts.json"))
    rules_path = data_dir / "rules.json"
    rules = copy.deepcopy(DEFAULT_RULES)
    if rules_path.exists():
        try:
            candidate = json.loads(rules_path.read_text(encoding="utf-8"))
            # Accept only Horn-clause rules (dicts with head+body).
            # The shared repo's data/rules.json holds descriptive
            # RULE01–RULE10 policy records instead — those are NOT
            # Horn rules and must not replace the engine's rules.
            if (isinstance(candidate, list) and candidate
                    and all(isinstance(r, dict) and "head" in r and "body" in r
                            for r in candidate)):
                rules = candidate
        except Exception:
            pass
    return facts, rules


def load_g6_facts() -> Optional[List[Atom]]:
    """Try Group 6's real module (modules/group06_knowledge.py).

    Returns None when it is not present / not importable, so callers
    fall back to the sample facts. Never raises for a missing G6.
    """
    try:
        import importlib.util
        candidates = [
            Path(__file__).resolve().parent / "group06_knowledge.py",
            Path(__file__).resolve().parent.parent / "modules" / "group06_knowledge.py",
        ]
        for path in candidates:
            if path.exists():
                spec = importlib.util.spec_from_file_location("group06_knowledge", path)
                mod = importlib.util.module_from_spec(spec)  # type: ignore
                spec.loader.exec_module(mod)  # type: ignore
                if hasattr(mod, "run"):
                    # Group 6 run(): task query_knowledge, payload
                    # {"facts": [], "query": {"predicate", "arguments"}},
                    # result["relationships"] = all exported facts.
                    out = mod.run({"request_id": "G7-G6-PROBE", "task": "query_knowledge",
                                   "payload": {"facts": [], "query": {"predicate": "teaches", "arguments": ["?lecturer", "?course"]}},
                                   "context": {}})
                    facts = load_facts(out)
                    if facts:
                        return facts
                if hasattr(mod, "get_all_facts"):
                    return load_facts(mod.get_all_facts())
        return None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Knowledge base + inference
# ---------------------------------------------------------------------------

class KnowledgeBase:
    def __init__(self, facts: Optional[List[Atom]] = None, rules: Optional[List[dict]] = None):
        self.base_facts: List[Atom] = list(facts or [])
        self.facts: Set[Atom] = set(self.base_facts)
        self.rules: List[dict] = copy.deepcopy(rules) if rules is not None else copy.deepcopy(DEFAULT_RULES)
        self.proof_trace: List[dict] = []
        self.forward_iterations = 0
        self.contradictions: List[str] = []
        self._detect_contradictions()

    # -- contradictions -------------------------------------------------
    def _detect_contradictions(self):
        self.contradictions = []
        for pred, args in list(self.facts):
            if pred.startswith("not_"):
                positive = (pred[4:], args)
                if positive in self.facts:
                    self.contradictions.append(
                        f"Contradiction: both {format_atom(positive)} and {format_atom((pred, args))} are present.")

    def known_entities(self) -> Set[Any]:
        ents: Set[Any] = set()
        for _, args in self.facts:
            for a in args:
                if isinstance(a, str):
                    ents.add(a)
        return ents

    # -- premise satisfaction (shared by forward and backward) ---------
    def _match_facts(self, pattern: Atom, subst: Dict[str, Any]) -> List[Dict[str, Any]]:
        pat = apply_subst_atom(pattern, subst)
        out = []
        for fact in sorted(self.facts):
            if fact[0] != pat[0]:
                continue
            s = unify(pat[1], fact[1], subst)
            if s is not None:
                out.append(s)
        return out

    def _satisfy_body(self, body: List[dict], subst: Dict[str, Any],
                      facts: Optional[Set[Atom]] = None):
        """Yield every substitution satisfying the whole body, in order.

        `facts` lets backward chaining use base facts only (so its proof
        is independent of forward chaining's derived facts).
        """
        if not body:
            yield dict(subst)
            return
        first, rest = body[0], body[1:]
        if "builtin" in first:
            args = apply_subst(tuple(first["args"]), subst)
            if eval_builtin(first["builtin"], args) is True:
                yield from self._satisfy_body(rest, subst, facts)
            return
        if "forall" in first:
            fa = first["forall"]
            in_atom = premise_to_atom(fa["in"])
            check_atom = premise_to_atom(fa["check"])
            var = fa["var"]
            # All values the 'in' pattern can take, under current subst.
            pool = facts if facts is not None else self.facts
            in_matches = []
            in_pat = apply_subst_atom(in_atom, subst)
            for fact in sorted(f for f in pool if f[0] == in_pat[0]):
                s = unify(in_pat[1], fact[1], subst)
                if s is not None:
                    in_matches.append(s)
            if not in_matches:
                # Vacuously true: the course requires nothing (of this kind).
                yield from self._satisfy_body(rest, subst, facts)
                return
            # Group matches by the binding of every variable in the
            # 'in' pattern *except* the forall variable. Without this,
            # equipment for different courses would be mixed into one
            # impossible requirement (and the search would explode).
            other_vars = [a for a in in_atom[1] if is_var(a) and a != var]
            groups: Dict[tuple, List[Dict[str, Any]]] = {}
            for s in in_matches:
                key = tuple(s.get(v) for v in other_vars)
                groups.setdefault(key, []).append(s)
            for group in groups.values():
                def _check_all(idx, cur_subst, _group=group):
                    if idx >= len(_group):
                        yield from self._satisfy_body(rest, cur_subst, facts)
                        return
                    s = _group[idx]
                    check_pat = apply_subst_atom(check_atom, s)
                    for fact in sorted(f for f in pool if f[0] == check_pat[0]):
                        s2 = unify(check_pat[1], fact[1], s)
                        if s2 is not None:
                            yield from _check_all(idx + 1, s2)
                yield from _check_all(0, dict(subst))
            return
        # ordinary (possibly negated) atom premise
        atom = premise_to_atom(first)
        if first.get("negated"):
            neg = ("not_" + atom[0], apply_subst(atom[1], subst))
            pool = facts if facts is not None else self.facts
            found = False
            for fact in sorted(f for f in pool if f[0] == neg[0]):
                s = unify(neg[1], fact[1], subst)
                if s is not None:
                    found = True
                    yield from self._satisfy_body(rest, s, facts)
            if not found:
                return
            return
        atom = apply_subst_atom(atom, subst)
        pool = facts if facts is not None else self.facts
        for fact in sorted(f for f in pool if f[0] == atom[0]):
            s = unify(atom[1], fact[1], subst)
            if s is not None:
                yield from self._satisfy_body(rest, s, facts)

    # -- forward chaining ------------------------------------------------
    def forward_chain(self, max_iterations: int = 200) -> List[dict]:
        """Apply rules until no new fact is derived (fixpoint)."""
        self.proof_trace = []
        step = 0
        for iteration in range(1, max_iterations + 1):
            self.forward_iterations = iteration
            new_facts: List[Tuple[Atom, dict]] = []
            for rule in self.rules:
                head = rule_head_atom(rule)
                for subst in self._satisfy_body(rule["body"], {}):
                    derived = apply_subst_atom(head, subst)
                    if any(is_var(a) for a in derived[1]):
                        continue  # head still has an unbound variable: skip
                    if derived not in self.facts and derived not in [f for f, _ in new_facts]:
                        premises = []
                        for prem in rule["body"]:
                            if "builtin" in prem:
                                premises.append(f"{prem['builtin']}({', '.join(str(a) for a in apply_subst(tuple(prem['args']), subst))})")
                            elif "forall" in prem:
                                premises.append(f"forall {prem['forall']['var']}: "
                                                f"{format_atom(apply_subst_atom(premise_to_atom(prem['forall']['in']), subst))} "
                                                f"=> {format_atom(apply_subst_atom(premise_to_atom(prem['forall']['check']), subst))}")
                            else:
                                premises.append(format_atom(apply_subst_atom(premise_to_atom(prem), subst)))
                        new_facts.append((derived, {
                            "step": step + 1,
                            "rule_id": rule["rule_id"],
                            "rule_name": rule.get("name", ""),
                            "conclusion": format_atom(derived),
                            "premises": premises,
                            "substitution": subst_to_str(subst),
                        }))
            if not new_facts:
                break
            for fact, trace in new_facts:
                step += 1
                trace["step"] = step
                self.facts.add(fact)
                self.proof_trace.append(trace)
            self._detect_contradictions()
        return self.proof_trace

    # -- backward chaining ----------------------------------------------
    # Backward chaining is implemented as a *generator* search with
    # backtracking: _prove_atom_gen yields every way to prove an atom
    # (every matching fact, every applicable rule), and _prove_body_gen
    # tries each of them in turn for the remaining premises. An earlier
    # version returned only the first matching fact, which made
    # backward chaining incomplete — e.g. it could prove
    # lecturer_conflict only if the first teaches() fact happened to
    # be one of the conflicting pair. That bug was found by the demo
    # (forward==backward: False) and fixed here.
    def backward_chain(self, goal: Atom, _visited: Optional[Set[Atom]] = None,
                       _depth: int = 0, max_depth: int = 50) -> Tuple[bool, List[dict]]:
        """Try to prove `goal`. Returns (proved, proof_steps).

        Proof is attempted from base facts + rules only (not from
        forward-chaining's derived facts), so forward and backward
        results are genuinely independent checks of each other.
        """
        if _depth > max_depth:
            return False, []
        for steps, _ in self._prove_atom_gen(goal, _visited or set(), _depth, {}):
            return True, steps
        return False, []

    def _prove_atom_gen(self, goal, visited, depth, subst):
        """Yield (steps, merged_subst) for every way to prove `goal`."""
        if depth > 50:
            return
        subst = dict(subst or {})
        goal = apply_subst_atom(goal, subst)
        if any(is_var(a) for a in goal[1]):
            for fact in sorted(f for f in self.base_facts if f[0] == goal[0]):
                s = unify(goal[1], fact[1], {})
                if s is not None:
                    merged = dict(subst)
                    merged.update(s)
                    yield ([{"step": 1, "rule_id": "FACT", "rule_name": "known fact",
                             "conclusion": format_atom(apply_subst_atom(goal, s)),
                             "premises": [format_atom(fact)],
                             "substitution": subst_to_str(merged)}], merged)
            for rule in self.rules:
                head = rule_head_atom(rule)
                if head[0] != goal[0]:
                    continue
                s = unify(head[1], goal[1], {})
                if s is None:
                    continue
                merged = dict(subst)
                merged.update(s)
                for steps, final in self._prove_body_gen(rule["body"], merged, visited, depth + 1):
                    yield steps, final
            return
        # Ground goal.
        if goal in visited:
            return
        for fact in sorted(f for f in self.base_facts if f[0] == goal[0]):
            if fact == goal:
                yield ([{"step": 1, "rule_id": "FACT", "rule_name": "known fact",
                         "conclusion": format_atom(goal),
                         "premises": [format_atom(fact)],
                         "substitution": subst_to_str(subst)}], dict(subst))
                return
        visited = visited | {goal}
        for rule in self.rules:
            head = rule_head_atom(rule)
            if head[0] != goal[0]:
                continue
            s = unify(head[1], goal[1], {})
            if s is None:
                continue
            merged = dict(subst)
            merged.update(s)
            for steps, final in self._prove_body_gen(rule["body"], merged, visited, depth + 1):
                step = {"step": 1, "rule_id": rule["rule_id"],
                        "rule_name": rule.get("name", ""),
                        "conclusion": format_atom(apply_subst_atom(goal, final)),
                        "premises": [st["conclusion"] for st in steps],
                        "substitution": subst_to_str(final)}
                yield [step] + steps, final

    def _prove_body_gen(self, body, subst, visited, depth):
        """Yield (steps, final_subst) for every way to prove `body`."""
        if depth > 50:
            return
        if not body:
            yield [], dict(subst)
            return
        first, rest = body[0], body[1:]
        if "builtin" in first:
            args = apply_subst(tuple(first["args"]), subst)
            if eval_builtin(first["builtin"], args) is True:
                yield from self._prove_body_gen(rest, subst, visited, depth)
            return
        if "forall" in first:
            fa = first["forall"]
            in_atom = apply_subst_atom(premise_to_atom(fa["in"]), subst)
            matches = []
            for fact in sorted(f for f in self.base_facts if f[0] == in_atom[0]):
                s = unify(in_atom[1], fact[1], subst)
                if s is not None:
                    matches.append(s)
            if not matches:
                yield from self._prove_body_gen(rest, subst, visited, depth)
                return
            in_raw = premise_to_atom(fa["in"])
            other_vars = [a for a in in_raw[1] if is_var(a) and a != fa["var"]]
            groups: Dict[tuple, List[Dict[str, Any]]] = {}
            for s in matches:
                groups.setdefault(tuple(s.get(v) for v in other_vars), []).append(s)
            for group in groups.values():
                # Prove every check in the group, threading substitutions.
                def _prove_checks(idx, cur, acc_steps, _group=group):
                    if idx >= len(_group):
                        for steps_rest, final in self._prove_body_gen(rest, cur, visited, depth):
                            yield acc_steps + steps_rest, final
                        return
                    s = _group[idx]
                    merged = dict(cur)
                    merged.update(s)
                    for steps1, subst1 in self._prove_atom_gen(
                            premise_to_atom(fa["check"]), visited, depth, merged):
                        yield from _prove_checks(idx + 1, subst1, acc_steps + steps1)
                yield from _prove_checks(0, dict(subst), [])
            return
        # Ordinary (possibly negated) atom premise.
        atom = premise_to_atom(first)
        if first.get("negated"):
            neg_atom = ("not_" + atom[0], atom[1])
            for steps1, subst1 in self._prove_atom_gen(neg_atom, visited, depth, subst):
                for steps_rest, final in self._prove_body_gen(rest, subst1, visited, depth):
                    yield steps1 + steps_rest, final
            return
        for steps1, subst1 in self._prove_atom_gen(atom, visited, depth, subst):
            for steps_rest, final in self._prove_body_gen(rest, subst1, visited, depth):
                yield steps1 + steps_rest, final

    # Compatibility wrappers (used by older helpers / tests).
    def _prove_body(self, body, subst, visited, depth):
        for steps, final in self._prove_body_gen(body, subst, visited, depth):
            return True, steps, final
        return False, [], subst

    def _prove_atom(self, goal, visited, depth, subst=None):
        for steps, final in self._prove_atom_gen(goal, visited, depth, subst or {}):
            return True, steps, final
        return False, [], dict(subst or {})

    # -- query answering ---------------------------------------------------
    def answer_query(self, query: Atom, method: str = "both") -> dict:
        """Answer a query (ground or with ?variables).

        Returns conclusion status true / false / unknown, derived facts,
        proof trace, bindings for variable queries, and a forward-vs-
        backward comparison for ground queries.
        """
        has_vars = any(is_var(a) for a in query[1])
        forward_trace = self.forward_chain()
        derived = sorted(self.facts - set(self.base_facts))
        if has_vars:
            bindings: List[dict] = []
            proofs: List[dict] = []
            for fact in sorted(self.facts):
                if fact[0] != query[0]:
                    continue
                s = unify(query[1], fact[1], {})
                if s is not None:
                    bindings.append(subst_to_str(s))
                    # proof for this binding, if it was derived
                    for tr in forward_trace:
                        if tr["conclusion"] == format_atom(fact):
                            proofs.append(tr)
                            break
            status = "true" if bindings else "unknown"
            return {"query": format_atom(query), "status_of_query": status,
                    "conclusion": None, "bindings": bindings,
                    "derived_facts": [format_atom(f) for f in derived],
                    "proof_trace": proofs, "method": method,
                    "forward": {"proved": bool(bindings), "bindings": bindings},
                    "backward": {"proved": None, "note": "Variable queries are answered from the forward-chaining fixpoint; backward chaining is used for ground queries."},
                    "agree": None}
        # Ground query.
        forward_proved = query in self.facts
        backward_proved, backward_steps = self.backward_chain(query)
        if forward_proved and backward_proved:
            status, conclusion = "true", format_atom(query)
        elif not forward_proved and not backward_proved:
            # False only with explicit evidence; otherwise unknown.
            neg = ("not_" + query[0], query[1])
            if neg in self.facts:
                status, conclusion = "false", format_atom(neg)
            else:
                opp_pred = OPPOSITES.get(query[0])
                opp = (opp_pred, query[1]) if opp_pred else None
                if opp and opp in self.facts:
                    status, conclusion = "false", format_atom(opp)
                else:
                    status, conclusion = "unknown", None
        else:
            # The two methods disagree — report it honestly, do not hide it.
            status = "true" if (forward_proved or backward_proved) else "unknown"
            conclusion = format_atom(query) if status == "true" else None
        forward_steps = [t for t in forward_trace if t["conclusion"] == format_atom(query)]
        trace = forward_steps + [s for s in backward_steps if s not in forward_steps]
        return {"query": format_atom(query), "status_of_query": status,
                "conclusion": conclusion, "bindings": [],
                "derived_facts": [format_atom(f) for f in derived],
                "proof_trace": trace, "method": method,
                "forward": {"proved": forward_proved},
                "backward": {"proved": backward_proved},
                "agree": forward_proved == backward_proved,
                "contradictions": self.contradictions}


# ---------------------------------------------------------------------------
# Shared interface: run(input_data)
# ---------------------------------------------------------------------------

def _error_response(request_id, message):
    return {"request_id": request_id, "module": MODULE_NAME, "status": "error",
            "result": {}, "explanation": message, "metrics": {"runtime_ms": 0.0},
            "error": message}


def run(input_data: dict) -> dict:
    """Shared module entry point (Section 6 of the project document)."""
    started = time.perf_counter()
    if not isinstance(input_data, dict):
        return _error_response("UNKNOWN", "input_data must be a dict")
    request_id = str(input_data.get("request_id", "REQ-G7-001"))
    task = input_data.get("task", "infer_rules")
    if task not in ("infer_rules", "infer", "check_rules"):
        return {"request_id": request_id, "module": MODULE_NAME, "status": "invalid_input",
                "result": {}, "explanation": f"Unsupported task {task!r} for {MODULE_NAME}. Supported task: infer_rules.",
                "metrics": {"runtime_ms": round((time.perf_counter() - started) * 1000, 2)},
                "error": f"Unsupported task {task!r}"}
    payload = input_data.get("payload") or {}
    if not isinstance(payload, dict):
        return {"request_id": request_id, "module": MODULE_NAME, "status": "invalid_input",
                "result": {}, "explanation": "payload must be a dict.",
                "metrics": {"runtime_ms": round((time.perf_counter() - started) * 1000, 2)},
                "error": "payload must be a dict"}
    try:
        # --- rules ------------------------------------------------------
        rules = load_rules(payload.get("rules")) if payload.get("rules") is not None else None
        if rules is None:
            # Try data/rules.json next to the project; fall back to defaults.
            try:
                _, rules = load_default_dataset()
            except Exception:
                rules = copy.deepcopy(DEFAULT_RULES)
        # --- facts ------------------------------------------------------
        facts: List[Atom] = []
        if payload.get("facts") is not None:
            facts = load_facts(payload.get("facts"))
        elif payload.get("rooms") is not None or payload.get("courses") is not None:
            facts = load_facts_from_data(payload.get("rooms") or [],
                                         payload.get("courses") or [],
                                         payload.get("lecturers") or [])
            if payload.get("extra_facts"):
                facts += load_facts(payload["extra_facts"])
        elif payload.get("knowledge") is not None:
            facts = load_facts(payload["knowledge"])
        else:
            # No facts supplied: use Group 6 if present, else sample data.
            g6 = load_g6_facts()
            if g6:
                facts = g6
            else:
                try:
                    facts, _ = load_default_dataset()
                except Exception:
                    facts = []
        # --- query ------------------------------------------------------
        if "query" not in payload or payload["query"] in (None, ""):
            return {"request_id": request_id, "module": MODULE_NAME, "status": "invalid_input",
                    "result": {}, "explanation": "payload.query is required, e.g. 'eligible_room(R101, AI501)'.",
                    "metrics": {"runtime_ms": round((time.perf_counter() - started) * 1000, 2)},
                    "error": "Missing query"}
        q = payload["query"]
        if isinstance(q, str):
            query = parse_atom(q)
        elif isinstance(q, dict):
            query = (str(q["predicate"]),
                     tuple(q.get("args", q.get("arguments", []))))
        else:
            raise ValueError("query must be a string or {predicate, args}")
        method = str(payload.get("method", "both")).lower()
        if method not in ("forward", "backward", "both"):
            method = "both"
        kb = KnowledgeBase(facts, rules)
        answer = kb.answer_query(query, method=method)
        # Unknown entities: warn, do not fail the inference.
        known = kb.known_entities()
        unknown_entities = [str(a) for a in query[1]
                            if isinstance(a, str) and not is_var(a) and a not in known]
        runtime_ms = round((time.perf_counter() - started) * 1000, 2)
        if answer["status_of_query"] == "true":
            explanation = (f"Proved: {answer['query']}. "
                           f"Forward and backward chaining agree: {answer['agree']}.")
            status = "success"
        elif answer["status_of_query"] == "false":
            explanation = (f"Disproved: {answer['query']} — {answer['conclusion']} was proved. "
                           f"This is a proven violation, not missing information.")
            status = "success"
        else:
            explanation = (f"Not provable from the known facts: {answer['query']}. "
                           f"Status is UNKNOWN (insufficient information), not false.")
            if unknown_entities:
                explanation += f" Unknown entities: {', '.join(unknown_entities)}."
            status = "no_solution"
        result = dict(answer)
        result["unknown_entities"] = unknown_entities
        result["facts_count"] = len(kb.base_facts)
        result["rules_count"] = len(kb.rules)
        result["forward_iterations"] = kb.forward_iterations
        return {"request_id": request_id, "module": MODULE_NAME, "status": status,
                "result": result, "explanation": explanation,
                "metrics": {"runtime_ms": runtime_ms,
                            "facts": len(kb.base_facts),
                            "derived_facts": len(answer["derived_facts"]),
                            "forward_iterations": kb.forward_iterations},
                "error": None}
    except Exception as exc:  # noqa: BLE001 — contract requires an error wrapper
        return {"request_id": request_id, "module": MODULE_NAME, "status": "error",
                "result": {}, "explanation": f"Inference failed: {exc}",
                "metrics": {"runtime_ms": round((time.perf_counter() - started) * 1000, 2)},
                "error": str(exc)}


# ---------------------------------------------------------------------------
# Helpers for Groups 4, 5 and 10 (same run() contract underneath)
# ---------------------------------------------------------------------------

def eligible_rooms_for_course(course_id: str, facts: Optional[List[Atom]] = None,
                              rules: Optional[List[dict]] = None) -> List[str]:
    """Rooms Group 4 may use for `course_id`, via run() — not a shortcut."""
    if facts is None:
        facts, _ = load_default_dataset()
    out = run({"request_id": f"G7-ELIG-{course_id}", "task": "infer_rules",
               "payload": {"facts": [format_atom(f) for f in facts],
                           "query": f"eligible_room(?R, {course_id})", "method": "both"}})
    return sorted({b["?R"] for b in out["result"].get("bindings", []) if "?R" in b})


def check_assignment(course_id: str, room_id: str, slot_id: str,
                     facts: Optional[List[Atom]] = None) -> dict:
    """One assignment as Group 4 would ask it: eligibility + conflicts.

    Returns a plain dict (not the run() wrapper) for convenience; every
    conclusion inside it was produced by run().
    """
    if facts is None:
        facts, _ = load_default_dataset()
    fact_strs = [format_atom(f) for f in facts]
    elig = run({"request_id": "G7-CHECK", "task": "infer_rules",
                "payload": {"facts": fact_strs,
                            "query": f"eligible_room({room_id}, {course_id})"}})
    # Lecturer conflict in this slot: ask for any lecturer in conflict.
    conflict = run({"request_id": "G7-CHECK2", "task": "infer_rules",
                    "payload": {"facts": fact_strs + [f"scheduled({course_id}, {slot_id})"],
                                "query": f"lecturer_conflict(?L, {slot_id})"}})
    return {"course_id": course_id, "room_id": room_id, "slot_id": slot_id,
            "eligible": elig["result"].get("status_of_query"),
            "eligibility_proof": elig["result"].get("proof_trace", []),
            "lecturer_conflict": conflict["result"].get("bindings", []),
            "explanation": elig["explanation"]}


if __name__ == "__main__":
    import sys
    query = sys.argv[1] if len(sys.argv) > 1 else "eligible_room(R101, AI501)"
    facts, rules = load_default_dataset()
    print(json.dumps(run({"request_id": "REQ-DEMO", "task": "infer_rules",
                          "payload": {"facts": [format_atom(f) for f in facts],
                                      "query": query}}), indent=2, ensure_ascii=False))

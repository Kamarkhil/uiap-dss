"""Explicit university predicates and limited first-order query matching."""
import json
from pathlib import Path
from time import perf_counter

DATA_FILE = Path(__file__).resolve().parents[1] / "data/knowledge_facts.json"
TYPES = ("rooms", "courses", "lecturers", "buildings", "timeslots")
SIGNATURES = {
    "teaches": ("lecturers", "courses"),
    "located_in": ("rooms", "buildings"),
    "has_equipment": ("rooms", None),
    "requires_equipment": ("courses", None),
    "has_capacity": ("rooms", None),
    "enrollment": ("courses", None),
    "accessible": ("rooms", None),
    "room_status": ("rooms", None),
    "available_at": ("rooms", "timeslots"),
}


class KnowledgeError(ValueError):
    pass


class KnowledgeBase:
    def __init__(self, entities, facts=()):
        if not isinstance(entities, dict) or set(entities) != set(TYPES):
            raise KnowledgeError("entities must contain rooms, courses, lecturers, buildings and timeslots")
        self.entities = entities
        self.ids = {}
        all_ids = []
        for kind in TYPES:
            rows = entities[kind]
            if not isinstance(rows, list) or any(not isinstance(r, dict) or not isinstance(r.get("id"), str) or not r["id"] for r in rows):
                raise KnowledgeError(f"invalid {kind} entities")
            self.ids[kind] = {r["id"] for r in rows}
            if len(self.ids[kind]) != len(rows):
                raise KnowledgeError(f"duplicate {kind} ID")
            all_ids.extend(self.ids[kind])
        if len(all_ids) != len(set(all_ids)):
            raise KnowledgeError("entity IDs must be unique across types")
        self.facts = []
        self._seen = set()
        for fact in facts:
            self.add_fact(fact)

    @staticmethod
    def _shape(item, label):
        if not isinstance(item, dict) or set(item) != {"predicate", "arguments"}:
            raise KnowledgeError(f"{label} needs predicate and arguments")
        pred, args = item["predicate"], item["arguments"]
        if pred not in SIGNATURES or not isinstance(args, list) or len(args) != len(SIGNATURES[pred]):
            raise KnowledgeError("unsupported predicate or incorrect arity")
        if any(type(a) not in (str, int, bool) or type(a) is str and not a for a in args):
            raise KnowledgeError("invalid argument")
        return pred, args

    def add_fact(self, fact):
        """Return False when an identical explicit fact already exists."""
        pred, args = self._shape(fact, "fact")
        if any(type(a) is str and a.startswith("?") for a in args):
            raise KnowledgeError("facts cannot contain variables")
        for arg, kind in zip(args, SIGNATURES[pred]):
            if kind and arg not in self.ids[kind]:
                raise KnowledgeError(f"unknown {kind} entity: {arg}")
        if pred in ("has_capacity", "enrollment") and (type(args[1]) is not int or args[1] < 0):
            raise KnowledgeError("capacity and enrollment require nonnegative integers")
        if pred == "accessible" and type(args[1]) is not bool:
            raise KnowledgeError("accessible requires a boolean")
        if pred == "room_status" and args[1] not in ("available", "occupied", "unavailable"):
            raise KnowledgeError("invalid room status")
        fields = {"teaches": ("courses", 1, "lecturer_id", 0),
                  "located_in": ("rooms", 0, "building_id", 1),
                  "has_capacity": ("rooms", 0, "capacity", 1),
                  "enrollment": ("courses", 0, "enrollment", 1),
                  "accessible": ("rooms", 0, "accessible", 1),
                  "room_status": ("rooms", 0, "status", 1)}
        if pred in fields:
            kind, entity_pos, field, value_pos = fields[pred]
            record = next(r for r in self.entities[kind] if r["id"] == args[entity_pos])
            if field in record and record[field] != args[value_pos]:
                raise KnowledgeError(f"{pred} contradicts {kind}.{field}")
        lists = {"has_equipment": ("rooms", "equipment"),
                 "requires_equipment": ("courses", "required_equipment")}
        if pred in lists:
            kind, field = lists[pred]
            record = next(r for r in self.entities[kind] if r["id"] == args[0])
            if field in record and args[1] not in record[field]:
                raise KnowledgeError(f"{pred} contradicts {kind}.{field}")
        key = (pred, tuple(args))
        if key in self._seen:
            return False
        self._seen.add(key)
        self.facts.append({"predicate": pred, "arguments": args.copy()})
        return True

    def query_facts(self, query):
        pred, args = self._shape(query, "query")
        if any(type(arg) is str and arg == "?" for arg in args):
            raise KnowledgeError("variable needs a name")
        matches = []
        for fact in self.facts:
            if fact["predicate"] != pred:
                continue
            bindings = {}
            for pattern, value in zip(args, fact["arguments"]):
                if type(pattern) is str and pattern.startswith("?"):
                    if len(pattern) == 1:
                        raise KnowledgeError("variable needs a name")
                    if pattern in bindings and bindings[pattern] != value:
                        break
                    bindings[pattern] = value
                elif pattern != value:
                    break
            else:
                matches.append({"fact": fact.copy(), "bindings": bindings})
        return matches

    def export_facts(self, predicates=None):
        selected = set(predicates) if predicates is not None else set(SIGNATURES)
        if not selected <= set(SIGNATURES):
            raise KnowledgeError("unknown export predicate")
        return [{"predicate": f["predicate"], "arguments": f["arguments"].copy()}
                for f in self.facts if f["predicate"] in selected]


def load_facts(path=DATA_FILE):
    with open(path, encoding="utf-8") as stream:
        document = json.load(stream)
    if not isinstance(document, dict) or set(document) != {"entities", "facts"} or not isinstance(document["facts"], list):
        raise KnowledgeError("knowledge document requires entities and facts")
    return KnowledgeBase(document["entities"], document["facts"])


def run(input_data: dict) -> dict:
    start = perf_counter()
    response = {"request_id": input_data.get("request_id") if isinstance(input_data, dict) else None,
                "module": "group06_knowledge", "status": "invalid_input", "result": {},
                "explanation": "", "metrics": {}, "error": None}
    try:
        if not isinstance(input_data, dict) or input_data.get("task") != "query_knowledge":
            raise KnowledgeError("task must be query_knowledge")
        payload = input_data.get("payload")
        if not isinstance(payload, dict) or "facts" not in payload or "query" not in payload or not isinstance(payload["facts"], list):
            raise KnowledgeError("payload requires facts list and query")
        kb = load_facts()
        for fact in payload["facts"]:
            kb.add_fact(fact)
        matches = kb.query_facts(payload["query"])
        response.update(status="success", result={
            "matching_facts": [m["fact"] for m in matches], "bindings": [m["bindings"] for m in matches],
            "entities": kb.entities, "relationships": kb.export_facts(), "matches": matches,
        }, explanation=f"Found {len(matches)} explicit matching fact(s); no inference performed.")
    except (KnowledgeError, OSError, json.JSONDecodeError) as exc:
        response.update(error=str(exc), explanation="Knowledge request could not be validated.")
    finally:
        response["metrics"] = {"runtime_ms": round((perf_counter() - start) * 1000, 3)}
    return response

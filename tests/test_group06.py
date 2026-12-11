import pytest
import json
from pathlib import Path

from modules.group06_knowledge import KnowledgeBase, KnowledgeError, load_facts, run


def request(query, facts=None):
    return {"request_id": "G6-1", "task": "query_knowledge", "payload": {"facts": facts or [], "query": query}, "context": {"dataset_version": "1.0", "simulation": True}}


def test_known_fact_and_contract():
    result = run(request({"predicate": "teaches", "arguments": ["L01", "AI501"]}))
    assert set(result) == {"request_id", "module", "status", "result", "explanation", "metrics", "error"}
    assert result["status"] == "success"
    assert result["result"]["matching_facts"] == [{"predicate": "teaches", "arguments": ["L01", "AI501"]}]


def test_variable_binding_and_multiple_queries():
    kb = load_facts()
    assert kb.query_facts({"predicate": "teaches", "arguments": ["?lecturer", "AI501"]})[0]["bindings"] == {"?lecturer": "L01"}
    assert len(kb.query_facts({"predicate": "located_in", "arguments": ["?room", "B1"]})) == 2


def test_unknown_entity_query_is_empty_and_unknown_fact_rejected():
    assert run(request({"predicate": "teaches", "arguments": ["L99", "AI501"]}))["result"]["matches"] == []
    result = run(request({"predicate": "teaches", "arguments": ["?x", "AI501"]}, [{"predicate": "teaches", "arguments": ["L99", "AI501"]}]))
    assert result["status"] == "invalid_input"
    assert "unknown lecturers" in result["error"]


def test_duplicate_insertion():
    kb = load_facts()
    before = len(kb.facts)
    assert kb.add_fact({"predicate": "teaches", "arguments": ["L01", "AI501"]}) is False
    assert len(kb.facts) == before


def test_contradictory_entity_attribute_rejected():
    with pytest.raises(KnowledgeError, match="contradicts"):
        load_facts().add_fact({"predicate": "has_capacity", "arguments": ["R101", 10]})


def test_group7_export_is_plain_explicit_facts():
    kb = load_facts()
    exported = kb.export_facts(["teaches", "requires_equipment"])
    assert exported and all(set(f) == {"predicate", "arguments"} for f in exported)
    assert all(f["predicate"] in ("teaches", "requires_equipment") for f in exported)


def test_synthetic_files_share_identifiers():
    data = Path(__file__).resolve().parents[1] / "data"
    read = lambda name: json.loads((data / name).read_text(encoding="utf-8"))
    kb = load_facts()
    rooms, courses, lecturers = read("rooms.json"), read("courses.json"), read("lecturers.json")
    requests, observations, rules = read("requests.json"), read("observations.json"), read("rules.json")
    graph = read("campus_graph.json")
    assert (len(rooms), len(courses), len(lecturers), len(requests), len(observations), len(rules)) == (12, 15, 10, 20, 100, 10)
    assert len(kb.entities["timeslots"]) == 8 and len(kb.entities["buildings"]) == 6
    assert {r["room_id"] for r in rooms} == kb.ids["rooms"]
    assert {c["course_id"] for c in courses} == kb.ids["courses"]
    assert {l["lecturer_id"] for l in lecturers} == kb.ids["lecturers"]
    assert all(c["lecturer_id"] in kb.ids["lecturers"] for c in courses)
    assert all(r["building_id"] in kb.ids["buildings"] for r in rooms)
    assert all(o["room_id"] in kb.ids["rooms"] and o["slot_id"] in kb.ids["timeslots"] for o in observations)
    assert all(q["payload"]["course_id"] in kb.ids["courses"] and q["payload"]["preferred_slot"] in kb.ids["timeslots"] for q in requests)
    assert {b["id"] for b in kb.entities["buildings"]} <= {n["id"] for n in graph["locations"]}


def test_repeated_variable_unification():
    kb = KnowledgeBase({"rooms": [{"id": "R1"}], "courses": [], "lecturers": [], "buildings": [{"id": "B1"}], "timeslots": []}, [{"predicate": "located_in", "arguments": ["R1", "B1"]}])
    assert kb.query_facts({"predicate": "located_in", "arguments": ["?x", "?x"]}) == []


@pytest.mark.parametrize("query", [{"predicate": "unknown", "arguments": []}, {"predicate": "teaches", "arguments": ["?x"]}])
def test_unsupported_queries_are_rejected(query):
    assert run(request(query))["status"] == "invalid_input"

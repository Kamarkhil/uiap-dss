"""Run from the repository root: python -m reports.group06_demo"""
import json
from modules.group06_knowledge import load_facts, run


def show(label, query, facts=None):
    response = run({"request_id": label, "task": "query_knowledge",
                    "payload": {"facts": facts or [], "query": query},
                    "context": {"dataset_version": "1.0", "simulation": True}})
    print(label, json.dumps({"status": response["status"], "matching_facts": response["result"].get("matching_facts"),
                             "bindings": response["result"].get("bindings"), "error": response["error"]}, sort_keys=True))


show("known", {"predicate": "teaches", "arguments": ["L01", "AI501"]})
show("variable", {"predicate": "teaches", "arguments": ["?lecturer", "AI501"]})
show("unknown", {"predicate": "teaches", "arguments": ["L99", "AI501"]})
show("bad-reference", {"predicate": "teaches", "arguments": ["?lecturer", "AI501"]},
     [{"predicate": "teaches", "arguments": ["L99", "AI501"]}])
kb = load_facts()
print("duplicate", json.dumps({"inserted": kb.add_fact({"predicate": "teaches", "arguments": ["L01", "AI501"]}),
                               "fact_count": len(kb.facts)}, sort_keys=True))
print("group7-export", json.dumps({"teaches_facts": len(kb.export_facts(["teaches"]))}, sort_keys=True))

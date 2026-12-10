"""Group 8 demonstration. Run from the repository root: python -m reports.group08_demo"""
import json
from pathlib import Path

from modules.group08_bayesian import DEFAULT_MODEL, run, sensitivity_analysis
from modules.group10_utility import run as group10_run
from shared.contracts import build_request
from shared.contract_validation import validate_response


def estimate(label, room_id, evidence, **extra):
    request = build_request("estimate_availability",
                            {"room_id": room_id, "evidence": evidence, **extra}, request_id=label)
    response = run(request)
    result = response["result"]
    print(label, json.dumps({
        "status": response["status"],
        "room_id": room_id,
        "evidence": result.get("evidence", evidence),
        "probability_available": result.get("probability_available"),
        "prior": result.get("prior_probability_available"),
        "contract_errors": validate_response(response, label, "group08_bayesian"),
    }))
    return response


print("1. Prior and posterior for room R101 (worked example)")
estimate("no-evidence", "R101", {})
estimate("maintenance-reported", "R101", {"maintenance_reported": True})
estimate("no-maintenance-report", "R101", {"maintenance_reported": False})
estimate("sensor-busy", "R101", {"sensor_occupied": True})
estimate("not-scheduled-sensor-free", "R101", {"scheduled_use": False, "sensor_occupied": False})

print("\n2. Room profiles and the room status in data/rooms.json")
estimate("laboratory", "LAB1", {})
estimate("status-unavailable", "R303", {})

print("\n3. Exact enumeration against likelihood weighting (optional extension)")
response = run(build_request("estimate_availability", {
    "room_id": "R101", "evidence": {"maintenance_reported": True},
    "method": "both", "num_samples": 20000, "seed": 42}, request_id="compare"))
print("compare", json.dumps({"exact": response["result"]["probability_available"],
                             **response["result"]["approximate_inference"]}))

print("\n4. Impossible and contradictory evidence")
for label, evidence in (("impossible", {"maintenance": True, "unexpected_event": True,
                                        "available": True}),
                        ("contradictory", {"maintenance_reported": True,
                                           "MaintenanceReported": False})):
    response = run(build_request("estimate_availability",
                                 {"room_id": "R101", "evidence": evidence}, request_id=label))
    print(label, json.dumps({"status": response["status"], "error": response["error"],
                             "explanation": response["explanation"]}))

print("\n5. Sensitivity: the five CPT entries that move P(Available | maintenance_reported) most")
for row in sensitivity_analysis(DEFAULT_MODEL, {"MaintenanceReported": True})[:5]:
    print(json.dumps(row))

print("\n6. Group 10 uses the estimate as availability_probability")
p = run(build_request("estimate_availability",
                      {"room_id": "R101", "evidence": {"maintenance_reported": True}},
                      request_id="for-g10"))["result"]["availability_probability"]
ranking = group10_run(build_request("rank_options", {
    "options": [{"option_id": "R101", "attributes": {"suitability": 0.9},
                 "facts": {"capacity": 40}, "rule_evaluations": {"eligible_room": True},
                 "availability_probability": p, "unavailable_utility": 0}],
    "weights": {"suitability": 1.0},
    "hard_constraints": {"capacity": {"min": 30}}}, request_id="G10-from-G8"))
print("group10", json.dumps({"status": ranking["status"],
                             "expected_utility": ranking["result"]["ranked_options"][0]["expected_utility"],
                             "probability_source": ranking["result"]["ranked_options"][0]["probability_source"]}))

print("\n7. The saved sample request data/group08_request.json")
saved = json.loads(Path("data/group08_request.json").read_text(encoding="utf-8"))
response = run(saved)
print("sample-request", json.dumps({"status": response["status"],
                                    "probability_available": response["result"]["probability_available"],
                                    "explanation": response["explanation"]}))

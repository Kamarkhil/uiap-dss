"""Group 8 - tests for Bayesian reasoning about room availability.

T1-T5 are the five mandatory tests from the assignment (section J). The other
tests check the model, the inference methods and the shared contract. Two
optional tests compare the results with NumPy and pgmpy; they are skipped when
those libraries are not installed.

Run from the project root:   python -m pytest -v tests/test_group08.py
"""
import copy
import itertools
import json
from pathlib import Path

import pytest

from modules.group08_bayesian import (
    DEFAULT_MODEL,
    MODULE_NAME,
    BayesianNetwork,
    InvalidModelError,
    model_document,
    run,
    sensitivity_analysis,
)
from modules.group10_utility import run as group10_run
from shared.contract_validation import validate_response
from shared.contracts import build_request
from shared.loader import load_json

ROOT = Path(__file__).resolve().parents[1]

EVIDENCE_SETS = [
    {},
    {"MaintenanceReported": True},
    {"SensorOccupied": True},
    {"ScheduledUse": False, "SensorOccupied": False},
    {"EquipmentFault": True, "UnexpectedEvent": True},
]


def request(room_id="R101", evidence=None, request_id="G8-TEST", **extra):
    payload = {"room_id": room_id, "evidence": {} if evidence is None else evidence, **extra}
    return build_request("estimate_availability", payload, request_id=request_id)


def check_contract(response, request_id="G8-TEST"):
    assert validate_response(response, expected_request_id=request_id,
                             expected_module=MODULE_NAME) == []
    assert response["metrics"]["runtime_ms"] >= 0


@pytest.fixture(scope="module")
def network():
    return BayesianNetwork(DEFAULT_MODEL)


@pytest.fixture(scope="module")
def rooms():
    return load_json("rooms.json")


# ==========================================
# The five mandatory tests (assignment section J)
# ==========================================

def test_t1_no_evidence_gives_valid_prior(network):
    response = run(request("R101", {}))
    check_contract(response)
    assert response["status"] == "success"
    result = response["result"]
    assert 0 < result["probability_available"] < 1
    assert result["probability_available"] == pytest.approx(
        network.enumeration_ask("Available")[True], abs=1e-6)
    assert result["prior_probability_available"] == result["probability_available"]
    assert result["evidence"] == {}
    assert result["model_version"] == "1.0"
    assert "prior" in response["explanation"]


def test_t2_maintenance_evidence_updates_posterior(network):
    prior = run(request("R101", {}))["result"]["probability_available"]
    response = run(request("R101", {"maintenance_reported": True}))
    check_contract(response)
    result = response["result"]
    assert response["status"] == "success"
    assert result["evidence"] == {"maintenance_reported": True}
    assert result["probability_available"] < prior
    assert result["change_from_prior"] == pytest.approx(
        result["probability_available"] - prior, abs=1e-6)
    # Bayes' rule: P(A | MR) = P(MR | A) P(A) / P(MR), each term found separately.
    p_a = network.brute_force_ask("Available")[True]
    p_mr = network.brute_force_ask("MaintenanceReported")[True]
    p_mr_given_a = network.brute_force_ask("MaintenanceReported", {"Available": True})[True]
    assert result["probability_available"] == pytest.approx(p_mr_given_a * p_a / p_mr, abs=1e-6)
    # Without a maintenance report the room is a little more likely to be free.
    no_report = run(request("R101", {"maintenance_reported": False}))["result"]
    assert no_report["probability_available"] > prior


def test_t3_contradictory_or_impossible_evidence_is_handled():
    contradictory = run(request("R101", {"maintenance_reported": True,
                                         "MaintenanceReported": False}))
    check_contract(contradictory)
    assert contradictory["status"] == "invalid_input"
    assert "CONTRADICTORY_EVIDENCE" in contradictory["error"]

    # Maintenance plus an unexpected event makes Available = true impossible (CPT 0.00).
    impossible = run(request("R101", {"maintenance": True, "unexpected_event": True,
                                      "available": True}))
    check_contract(impossible)
    assert impossible["status"] == "no_solution"
    assert impossible["result"]["code"] == "ZERO_PROBABILITY_EVIDENCE"
    assert "P(evidence) = 0" in impossible["explanation"]

    for bad in ({"no_such_variable": True}, {"maintenance_reported": "yes"},
                ["maintenance_reported"]):
        response = run(request("R101", bad))
        check_contract(response)
        assert response["status"] == "invalid_input"


def test_t4_complete_probability_distribution_sums_to_one(network):
    assert network.total_probability() == pytest.approx(1.0, abs=1e-12)
    for evidence in EVIDENCE_SETS:
        posterior = network.enumeration_ask("Available", evidence)
        assert posterior[True] + posterior[False] == pytest.approx(1.0, abs=1e-12)
    result = run(request("LAB1", {"sensor_occupied": True}))["result"]
    assert result["probability_available"] + result["probability_unavailable"] == \
        pytest.approx(1.0, abs=1e-6)


def test_t5_group10_can_use_the_probability():
    result = run(request("R101", {"maintenance_reported": True}))["result"]
    assert result["probability_source"] == "group08_bayesian"
    assert result["estimate_type"] == "static_evidence_conditioned"
    assert "multiply" in result["integration_note"]
    p = result["availability_probability"]
    assert p == result["probability_available"]

    option = {"option_id": "R101", "attributes": {"suitability": 0.9},
              "facts": {"capacity": 40}, "rule_evaluations": {"eligible_room": True},
              "availability_probability": p, "unavailable_utility": 0}
    response = group10_run(build_request("rank_options", {
        "options": [option],
        "weights": {"suitability": 1.0},
        "hard_constraints": {"capacity": {"min": 30}},
    }, request_id="G8-G10"))
    assert response["status"] == "success"
    ranked = response["result"]["ranked_options"][0]
    assert ranked["probability_source"] == "group08_bayesian"
    assert ranked["expected_utility"] == pytest.approx(p * 0.9, abs=1e-9)


# ==========================================
# Further checks
# ==========================================

def test_hand_calculation_of_a_maintenance_report(network):
    p_maintenance = 0.05 * 0.60 + 0.95 * 0.03                         # 0.0585
    p_report = p_maintenance * 0.85 + (1 - p_maintenance) * 0.02       # 0.068555
    assert network.evidence_probability({"MaintenanceReported": True}) == \
        pytest.approx(p_report, abs=1e-12)
    assert network.enumeration_ask("Maintenance", {"MaintenanceReported": True})[True] == \
        pytest.approx(p_maintenance * 0.85 / p_report, abs=1e-12)


def test_enumeration_matches_brute_force_for_every_evidence_combination(network):
    observable = ["MaintenanceReported", "SensorOccupied", "ScheduledUse"]
    for values in itertools.product((True, False, None), repeat=len(observable)):
        evidence = {v: x for v, x in zip(observable, values) if x is not None}
        assert network.enumeration_ask("Available", evidence)[True] == pytest.approx(
            network.brute_force_ask("Available", evidence)[True], abs=1e-12)


def test_likelihood_weighting_is_close_to_exact_and_reproducible():
    payload = {"method": "both", "num_samples": 20000, "seed": 7}
    first = run(request("R101", {"maintenance_reported": True}, **payload))["result"]
    second = run(request("R101", {"maintenance_reported": True}, **payload))["result"]
    approx = first["approximate_inference"]
    assert approx["absolute_error_vs_exact"] < 0.02
    assert approx == second["approximate_inference"]


def test_room_status_in_the_shared_dataset_is_used_as_evidence(rooms):
    closed = [r["room_id"] for r in rooms if r["status"] == "unavailable"]
    if not closed:
        pytest.skip("The shared dataset has no room with status 'unavailable'.")
    result = run(request(closed[0], {}))["result"]
    assert result["probability_available"] == 0.0
    assert result["evidence_from_room_record"] == {"available": False}
    ignored = run(request(closed[0], {}, use_room_status=False))["result"]
    assert ignored["probability_available"] > 0
    overridden = run(request(closed[0], {"available": True}))["result"]
    assert overridden["probability_available"] == 1.0
    assert overridden["warnings"]


def test_laboratory_profile_has_a_lower_prior_than_a_classroom(rooms):
    free = [r for r in rooms if r["status"] == "available"]
    lab = next(r["room_id"] for r in free if "computers" in r["equipment"])
    classroom = next(r["room_id"] for r in free if "computers" not in r["equipment"])
    lab_result = run(request(lab, {}))["result"]
    class_result = run(request(classroom, {}))["result"]
    assert lab_result["room_profile"] == "laboratory"
    assert class_result["room_profile"] == "classroom"
    assert lab_result["probability_available"] < class_result["probability_available"]


def test_bad_requests_are_rejected_with_details():
    unknown = run(request("NO_SUCH_ROOM", {}))
    check_contract(unknown)
    assert unknown["status"] == "invalid_input" and "UNKNOWN_ROOM" in unknown["error"]

    missing = build_request("estimate_availability", {"room_id": "R101"}, request_id="G8-TEST")
    assert run(missing)["status"] == "invalid_input"

    wrong_task = build_request("predict_status", {"room_id": "R101", "evidence": {}},
                               request_id="G8-TEST")
    assert run(wrong_task)["status"] == "invalid_input"

    old_dataset = request("R101", {})
    old_dataset["context"]["dataset_version"] = "0.9"
    assert run(old_dataset)["status"] == "invalid_input"

    for extra in ({"method": "magic"}, {"method": "both", "num_samples": 0}):
        response = run(request("R101", {}, **extra))
        check_contract(response)
        assert response["status"] == "invalid_input"

    not_a_dict = run(["R101"])
    assert not_a_dict["status"] == "invalid_input" and not_a_dict["request_id"] is None


def test_invalid_models_are_rejected():
    bad_sum = copy.deepcopy(DEFAULT_MODEL)
    bad_sum["variables"]["ScheduledUse"]["cpt"][0]["false"] = 0.70      # 0.35 + 0.70
    missing_row = copy.deepcopy(DEFAULT_MODEL)
    missing_row["variables"]["Maintenance"]["cpt"].pop()
    unknown_parent = copy.deepcopy(DEFAULT_MODEL)
    unknown_parent["variables"]["SensorOccupied"]["parents"] = ["Ghost"]
    cycle = copy.deepcopy(DEFAULT_MODEL)
    cycle["variables"]["EquipmentFault"]["parents"] = ["SensorOccupied"]
    cycle["variables"]["EquipmentFault"]["cpt"] = [
        {"given": {"SensorOccupied": True}, "true": 0.1, "false": 0.9},
        {"given": {"SensorOccupied": False}, "true": 0.1, "false": 0.9},
    ]
    for spec in (bad_sum, missing_row, unknown_parent, cycle):
        with pytest.raises(InvalidModelError):
            BayesianNetwork(spec)


def test_model_file_matches_the_code():
    saved = json.loads((ROOT / "data" / "group08_bayes_model.json").read_text(encoding="utf-8"))
    assert saved == json.loads(json.dumps(model_document()))


def test_sensitivity_analysis_covers_every_cpt_entry():
    rows = sensitivity_analysis(DEFAULT_MODEL, {"MaintenanceReported": True})
    entries = sum(len(node["cpt"]) for node in DEFAULT_MODEL["variables"].values())
    assert len(rows) == entries
    swings = [row["swing"] for row in rows]
    assert swings == sorted(swings, reverse=True)
    assert all(0 <= row["low"] <= 1 and 0 <= row["high"] <= 1 for row in rows)


# ==========================================
# Optional comparisons with libraries (skipped when not installed)
# ==========================================

def test_optional_comparison_with_numpy(network):
    np = pytest.importorskip("numpy")
    axis = {var: i for i, var in enumerate(network.order)}
    table = np.ones((2,) * len(network.order))            # index 0 = true, 1 = false
    for var in network.order:
        scope = list(network.parents[var]) + [var]
        factor = np.empty((2,) * len(scope))
        for combo in itertools.product((0, 1), repeat=len(scope)):
            values = [c == 0 for c in combo]
            p_true = network.cpt[var][tuple(values[:-1])]
            factor[combo] = p_true if values[-1] else 1 - p_true
        shape = [1] * len(network.order)
        for v in scope:
            shape[axis[v]] = 2
        order = sorted(range(len(scope)), key=lambda i: axis[scope[i]])
        table = table * factor.transpose(order).reshape(shape)
    assert float(table.sum()) == pytest.approx(1.0, abs=1e-12)
    for evidence in EVIDENCE_SETS:
        index = [slice(None)] * len(network.order)
        for var, value in evidence.items():
            index[axis[var]] = 0 if value else 1
        sub = table[tuple(index)]
        kept = [v for v in network.order if v not in evidence]
        p_true = float(sub.take(0, axis=kept.index("Available")).sum()) / float(sub.sum())
        assert p_true == pytest.approx(
            network.enumeration_ask("Available", evidence)[True], abs=1e-12)


def test_optional_comparison_with_pgmpy(network):
    pytest.importorskip("pgmpy")
    from pgmpy.factors.discrete import TabularCPD
    from pgmpy.inference import VariableElimination
    try:
        from pgmpy.models import DiscreteBayesianNetwork as Model
    except ImportError:
        from pgmpy.models import BayesianNetwork as Model

    model = Model([tuple(edge) for edge in network.edges])
    for var in network.order:
        parents = list(network.parents[var])
        columns = list(itertools.product((True, False), repeat=len(parents)))
        p_true = [network.cpt[var][combo] for combo in columns]
        model.add_cpds(TabularCPD(
            var, 2, [p_true, [1 - p for p in p_true]],
            evidence=parents or None, evidence_card=[2] * len(parents) or None,
            state_names={v: [True, False] for v in [var] + parents}))
    assert model.check_model()
    engine = VariableElimination(model)
    for evidence in EVIDENCE_SETS:
        factor = engine.query(["Available"], evidence=evidence or None, show_progress=False)
        assert float(factor.get_value(Available=True)) == pytest.approx(
            network.enumeration_ask("Available", evidence)[True], abs=1e-9)

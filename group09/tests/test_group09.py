import itertools
import json

import numpy as np
import pytest

from main import DATASET, evaluate, generate, make_request
from modules import group09_temporal as g9


@pytest.fixture
def model():
    return g9._load_model()


def test_t1_filter_agrees_with_exact_enumeration(model):
    history = ["ReportedFree", "ReportedBusy", "FaultReported"]
    response = g9.run(make_request("R101", history, model.transition.tolist()))
    assert response["status"] == "success"
    result = response["result"]
    exact = np.zeros(3)
    for s0, s1, s2 in itertools.product(range(3), repeat=3):
        exact[s2] += (model.initial[s0] * model.emission[s0, 0]
                      * model.transition[s0, s1] * model.emission[s1, 1]
                      * model.transition[s1, s2] * model.emission[s2, 2])
    exact /= exact.sum()
    assert list(result["filtered_probabilities"].values()) == pytest.approx(exact)
    assert list(result["next_state_probabilities"].values()) == pytest.approx(exact @ model.transition)
    assert sum(result["next_state_probabilities"].values()) == pytest.approx(1)


def test_t2_empty_history_uses_prior(model):
    result = g9.run(make_request("R101", [], model.transition.tolist()))["result"]
    assert list(result["filtered_probabilities"].values()) == pytest.approx(model.initial)
    assert list(result["next_state_probabilities"].values()) == pytest.approx(
        [0.5435, 0.383, 0.0735])
    assert result["observation_history_length"] == 0


def test_t3_fault_evidence_raises_unavailability(model):
    result = g9.run(make_request("R101", ["FaultReported"] * 3, model.transition.tolist()))["result"]
    assert result["filtered_probabilities"]["Unavailable"] > 0.99
    assert result["next_state_probabilities"]["Unavailable"] > 0.85


@pytest.mark.parametrize("matrix", [None, [[1]], [[1, 1, 0]] * 3,
                           [[1.1, -0.1, 0]] * 3, [[float("nan"), 1, 0]] * 3,
                           [[True, 0, 0]] * 3])
def test_t4_invalid_transition_matrix_is_rejected(matrix):
    response = g9.run(make_request("R101", [], matrix))
    assert response["status"] == "invalid_input"
    assert "transition_model" in response["error"]


def test_t5_group10_reads_forecast_from_shared_envelope(model):
    request = make_request("LAB1", ["ReportedFree"], model.transition.tolist(), "SCENARIO-B")
    wire_response = json.loads(json.dumps(g9.run(request), allow_nan=False))
    assert set(wire_response) == {
        "request_id", "module", "status", "result", "explanation", "metrics", "error"
    }
    assert wire_response["request_id"] == "SCENARIO-B"
    assert wire_response["module"] == "group09_temporal"
    assert wire_response["status"] == "success"
    result = wire_response["result"]
    assert result["room_id"] == "LAB1"
    assert result["model_version"] == model.version
    assert result["forecast_horizon_slots"] == 1
    assert result["next_state_probabilities"]["Available"] == pytest.approx(0.6888777219430485)


def test_unknown_observation_is_rejected(model):
    result = g9.run(make_request("R101", ["Available"], model.transition.tolist()))
    assert result["status"] == "invalid_input"


def test_long_sequence_stays_normalized(model):
    history = list(g9.OBSERVATIONS) * 1000
    response = g9.run(make_request("R101", history, model.transition.tolist()))
    assert response["status"] == "success"
    assert sum(response["result"]["filtered_probabilities"].values()) == pytest.approx(1)


def test_dataset_and_evaluation_are_reproducible(model):
    records = json.loads(DATASET.read_text(encoding="utf-8"))
    assert records == generate()
    assert [row["slot_index"] for row in records] == list(range(240))
    scores = evaluate(records, model)
    assert scores["held_out_slots"] == 120
    assert scores["hmm"]["mean_brier_score"] < scores["baseline"]["mean_brier_score"]


"""Group 9: infer current room status and forecast one timeslot ahead."""

import json
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np

STATES = ("Available", "Occupied", "Unavailable")
OBSERVATIONS = ("ReportedFree", "ReportedBusy", "FaultReported")
MODEL_PATH = Path(__file__).resolve().parents[1] / "data" / "group09_hmm.json"


def _distribution(value, shape, name):
    try:
        raw = np.asarray(value, dtype=object)
        if raw.shape != shape or any(type(x) not in (int, float) for x in raw.flat):
            raise ValueError
        probabilities = raw.astype(float)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must contain numeric probabilities with shape {shape}.") from None
    if (not np.isfinite(probabilities).all()
            or ((probabilities < 0) | (probabilities > 1)).any()
            or not np.allclose(probabilities.sum(axis=-1), 1, atol=1e-9, rtol=0)):
        raise ValueError(f"{name} must have finite probabilities in [0, 1] and rows summing to 1.")
    return probabilities


@dataclass(frozen=True)
class _Model:
    version: str
    initial: np.ndarray
    transition: np.ndarray
    emission: np.ndarray

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("The model must be a JSON object.")
        version = data.get("model_version")
        if not isinstance(version, str) or not version.strip():
            raise ValueError("model_version must be a non-empty string.")
        return cls(
            version,
            _distribution(data.get("initial"), (3,), "initial"),
            _distribution(data.get("transition"), (3, 3), "transition"),
            _distribution(data.get("emission"), (3, 3), "emission"),
        )


def _load_model():
    return _Model.from_dict(json.loads(MODEL_PATH.read_text(encoding="utf-8")))


def _observe(prior, emission, symbol):
    weighted = prior * emission[:, OBSERVATIONS.index(symbol)]
    total = weighted.sum()
    if total == 0:
        raise ValueError(f"Observation {symbol} has zero likelihood under the model.")
    return weighted / total


def _filter(model, history):
    belief = model.initial.copy()
    for slot, symbol in enumerate(history):
        prior = belief @ model.transition if slot else belief
        belief = _observe(prior, model.emission, symbol)
    return belief


def _by_state(probabilities):
    return dict(zip(STATES, map(float, probabilities)))


def run(input_data: dict) -> dict:
    """Serve the shared predict_status request and response contract."""
    started = perf_counter()
    request_id = input_data.get("request_id") if isinstance(input_data, dict) else None
    response = {
        "request_id": request_id,
        "module": "group09_temporal",
        "status": "invalid_input",
        "result": {},
        "explanation": "",
        "metrics": {},
        "error": None,
    }
    try:
        if not isinstance(request_id, str) or not request_id.strip():
            raise ValueError("request_id must be a non-empty string.")
        if input_data.get("task") != "predict_status":
            raise ValueError("task must be predict_status.")
        if not isinstance(input_data.get("context"), dict):
            raise ValueError("context must be an object.")
        payload = input_data.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("payload must be an object.")
        room_id = payload.get("room_id")
        if not isinstance(room_id, str) or not room_id.strip():
            raise ValueError("room_id must be a non-empty string.")
        history = payload.get("observations")
        if not isinstance(history, list) or any(symbol not in OBSERVATIONS for symbol in history):
            raise ValueError("observations must be an ordered list of known observation symbols.")
        try:
            default_model = _load_model()
        except (OSError, ValueError) as exc:
            raise RuntimeError("Could not load the default Group 9 model.") from exc
        transition = _distribution(payload.get("transition_model"), (3, 3), "transition_model")
        model = _Model(default_model.version, default_model.initial, transition, default_model.emission)
        filtered = _filter(model, history)
        predicted = filtered @ transition
        likely_state = STATES[int(predicted.argmax())]
        response.update(
            status="success",
            result={
                "room_id": room_id,
                "filtered_probabilities": _by_state(filtered),
                "next_state_probabilities": _by_state(predicted),
                "observation_history_length": len(history),
                "model_version": model.version,
                "transition_source": "request",
                "forecast_horizon_slots": 1,
            },
            explanation=f"Used {len(history)} observations for {room_id}. "
                        f"The most likely state one slot ahead is {likely_state} "
                        f"({predicted.max():.1%}).",
        )
    except ValueError as exc:
        response.update(error=str(exc), explanation=str(exc))
    except Exception as exc:
        message = str(exc) if isinstance(exc, RuntimeError) else "Unexpected forecast failure."
        response.update(status="error", error=message, explanation=message)
    response["metrics"]["runtime_ms"] = (perf_counter() - started) * 1000
    return response

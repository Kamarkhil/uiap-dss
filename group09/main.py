"""Offline demonstration, dataset generation and reproducible evaluation."""

import argparse
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np

from modules import group09_temporal as temporal

DATASET = Path(__file__).resolve().parent / "data" / "observations.json"


def make_request(room_id, observations, transition, request_id="G09-DEMO"):
    return {
        "request_id": request_id,
        "task": "predict_status",
        "payload": {
            "room_id": room_id,
            "observations": observations,
            "transition_model": transition,
        },
        "context": {"dataset_version": "1.0", "simulation": True},
    }


def generate():
    model = temporal._load_model()
    rng = random.Random(109)
    records = []
    state = rng.choices(range(3), weights=model.initial)[0]
    for slot in range(240):
        observation = rng.choices(temporal.OBSERVATIONS, weights=model.emission[state])[0]
        records.append({
            "room_id": "R101",
            "slot_index": slot,
            "observation": observation,
            "true_state": temporal.STATES[state],
        })
        state = rng.choices(range(3), weights=model.transition[state])[0]
    return records


def evaluate(records, model):
    """Predict each held-out state using reports strictly before its slot."""
    split = len(records) // 2
    counts = Counter(row["true_state"] for row in records[:split])
    baseline = max(temporal.STATES, key=counts.__getitem__)
    baseline_probabilities = np.array([float(state == baseline) for state in temporal.STATES])
    history = [row["observation"] for row in records[:split]]
    belief = temporal._filter(model, history)
    correct = [0, 0]
    brier = [0.0, 0.0]
    for row in records[split:]:
        forecast = belief @ model.transition
        actual = temporal.STATES.index(row["true_state"])
        target = np.eye(len(temporal.STATES))[actual]
        for index, probabilities in enumerate((forecast, baseline_probabilities)):
            correct[index] += int(probabilities.argmax() == actual)
            brier[index] += float(np.square(probabilities - target).sum())
        belief = temporal._observe(forecast, model.emission, row["observation"])
    test_size = len(records) - split
    return {
        "seed": 109,
        "training_prefix_slots": split,
        "held_out_slots": test_size,
        "baseline_most_frequent_state": baseline,
        "hmm": {"accuracy": correct[0] / test_size, "mean_brier_score": brier[0] / test_size},
        "baseline": {"accuracy": correct[1] / test_size, "mean_brier_score": brier[1] / test_size},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--request", type=Path, help="Run a predict_status JSON request.")
    modes.add_argument("--evaluate", action="store_true", help="Compare against the majority baseline.")
    modes.add_argument("--generate", action="store_true", help="Regenerate the bundled synthetic sequence.")
    args = parser.parse_args()
    if args.generate:
        DATASET.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
        print(f"Saved 240 observations to {DATASET}")
        return 0
    if args.request:
        try:
            request = json.loads(args.request.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        result = temporal.run(request)
    elif args.evaluate:
        records = json.loads(DATASET.read_text(encoding="utf-8"))
        result = evaluate(records, temporal._load_model())
    else:
        model = temporal._load_model()
        request = make_request("R101", ["ReportedFree", "ReportedBusy", "FaultReported"],
                               model.transition.tolist())
        result = temporal.run(request)
    print(json.dumps(result, indent=2, allow_nan=False))
    return int("status" in result and result["status"] != "success")


if __name__ == "__main__":
    raise SystemExit(main())

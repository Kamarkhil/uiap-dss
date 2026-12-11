from copy import deepcopy
import json
import unittest
from pathlib import Path

from modules.group10_utility import run
from shared.contracts import build_request
from shared.contract_validation import validate_response


def option(option_id, suitability=0.9, preference=0.9, capacity=40, **extra):
    return {
        "option_id": option_id,
        "attributes": {"suitability": suitability, "preference": preference},
        "facts": {"capacity": capacity, "equipment": ["projector"]},
        "rule_evaluations": {"eligible_room": True},
        **extra,
    }


def request(options):
    return build_request("rank_options", {
        "options": options,
        "weights": {"suitability": 0.6, "preference": 0.4},
        "hard_constraints": {
            "capacity": {"min": 30},
            "equipment": {"contains_all": ["projector"]},
        },
    }, request_id="G10-TEST")


class Group10Tests(unittest.TestCase):
    def check_contract(self, response):
        self.assertEqual(validate_response(response, expected_module="group10_utility"), [])
        self.assertGreaterEqual(response["metrics"]["runtime_ms"], 0)

    def test_t1_two_feasible_allocations(self):
        response = run(request([option("R101", 0.7, 0.8), option("R102", 0.9, 0.9)]))
        self.check_contract(response)
        self.assertEqual(response["status"], "success")
        self.assertEqual(response["request_id"], "G10-TEST")
        result = response["result"]
        self.assertEqual(result["recommendation"], "R102")
        self.assertEqual([row["option_id"] for row in result["ranked_options"]], ["R102", "R101"])
        row = result["ranked_options"][0]
        self.assertAlmostEqual(row["utility"], 0.9)
        self.assertAlmostEqual(sum(row["attribute_contributions"].values()), row["utility"])
        self.assertIn("suitability", response["explanation"])

    def test_t2_infeasible_high_score_excluded_before_scoring(self):
        bad = option("R101", 1, 1, capacity=20)
        bad["attributes"] = None
        response = run(request([bad, option("R102", 0.5, 0.5)]))
        self.assertEqual(response["status"], "success")
        self.assertEqual(response["result"]["recommendation"], "R102")
        self.assertIn("capacity", response["result"]["rejected_options"][0]["reasons"][0])

    def test_t3_equal_utilities_break_ties_by_id(self):
        for candidates in ([option("B"), option("A")], [option("A"), option("B")]):
            self.assertEqual(run(request(candidates))["result"]["recommendation"], "A")

    def test_t4_invalid_weights(self):
        for weights in ({}, [], {"suitability": -1, "preference": 2},
                        {"suitability": 0.2, "preference": 0.2},
                        {"suitability": float("nan")}, {"suitability": float("inf")},
                        {"suitability": True}, {"suitability": 10**400}):
            with self.subTest(weights=weights):
                req = request([option("A")])
                req["payload"]["weights"] = weights
                response = run(req)
                self.assertEqual(response["status"], "invalid_input")
                self.check_contract(response)

    def test_t5_g8_and_g9_expected_utilities(self):
        response = run(request([
            option("R101", availability_probability=0.6, unavailable_utility=0),
            option("R102", 0.8, 0.8, next_availability_probability=0.9, unavailable_utility=0),
        ]))
        self.assertEqual(response["status"], "success")
        rows = {row["option_id"]: row for row in response["result"]["ranked_options"]}
        self.assertAlmostEqual(rows["R101"]["expected_utility"], 0.54)
        self.assertAlmostEqual(rows["R102"]["expected_utility"], 0.72)
        self.assertEqual(response["result"]["recommendation"], "R102")

    def test_explicit_outcomes(self):
        response = run(request([option("A", outcomes=[
            {"probability": 0.25, "attributes": {"suitability": 1, "preference": 1}},
            {"probability": 0.75, "attributes": {"suitability": 0.2, "preference": 0.2}},
        ])]))
        row = response["result"]["ranked_options"][0]
        self.assertAlmostEqual(row["expected_utility"], 0.4)
        self.assertEqual(row["probability_source"], "explicit_outcomes")
        self.assertAlmostEqual(sum(o["probability"] * sum(o["attribute_contributions"].values())
                                   for o in row["outcomes"]), 0.4)

    def test_both_probability_models_require_selection_and_are_not_multiplied(self):
        candidate = option("A", availability_probability=0.2,
                           next_availability_probability=0.8, unavailable_utility=0)
        self.assertEqual(run(request([candidate]))["status"], "invalid_input")
        candidate["probability_source"] = "group09_temporal"
        response = run(request([candidate]))
        self.assertAlmostEqual(response["result"]["ranked_options"][0]["expected_utility"], 0.72)

    def test_missing_probability_and_failure_utility_rejected(self):
        for extra in ({"probability_source": "group08_bayesian"},
                      {"availability_probability": 0.9},
                      {"availability_probability": None, "unavailable_utility": 0}):
            with self.subTest(extra=extra):
                self.assertEqual(run(request([option("A", **extra)]))["status"], "invalid_input")

    def test_invalid_outcome_probabilities_and_ambiguous_models(self):
        outcome = {"probability": 0.5, "attributes": {"suitability": 1, "preference": 1}}
        for extra in ({"outcomes": [outcome]}, {"outcomes": []},
                      {"outcomes": [outcome], "availability_probability": 0.5},
                      {"availability_probability": 1.1, "unavailable_utility": 0}):
            with self.subTest(extra=extra):
                self.assertEqual(run(request([option("A", **extra)]))["status"], "invalid_input")

    def test_probability_endpoints_and_nonzero_failure_utility(self):
        for p, expected in ((0, 0.2), (1, 0.9), (0.5, 0.55)):
            row = run(request([option("A", availability_probability=p,
                                      unavailable_utility=0.2)]))["result"]["ranked_options"][0]
            self.assertAlmostEqual(row["expected_utility"], expected)

    def test_normalization_benefits_and_costs(self):
        req = request([option("A", 80, 2), option("B", 70, 8)])
        req["payload"]["attribute_ranges"] = {
            "suitability": {"min": 0, "max": 100, "direction": "benefit"},
            "preference": {"min": 0, "max": 10, "direction": "cost"},
        }
        response = run(req)
        self.assertEqual(response["result"]["recommendation"], "A")
        self.assertAlmostEqual(response["result"]["ranked_options"][0]["utility"], 0.8)

    def test_invalid_attributes_and_ranges(self):
        for attributes in (None, {}, {"suitability": 2, "preference": 0.5},
                           {"suitability": float("nan"), "preference": 0.5}):
            candidate = option("A")
            candidate["attributes"] = attributes
            self.assertEqual(run(request([candidate]))["status"], "invalid_input")
        req = request([option("A")])
        req["payload"]["attribute_ranges"] = {
            "suitability": {"min": 1, "max": 1, "direction": "benefit"}}
        self.assertEqual(run(req)["status"], "invalid_input")

    def test_violated_unknown_rules_and_missing_facts(self):
        for candidate in (option("A", rule_evaluations={"eligible": False}),
                          option("A", rule_evaluations={"eligible": None}),
                          option("A", facts={}),
                          option("A", facts={"capacity": 40, "equipment": []})):
            response = run(request([candidate]))
            self.assertEqual(response["status"], "no_solution")
            self.check_contract(response)
            self.assertIsNone(response["result"]["recommendation"])

    def test_equals_and_max_constraints(self):
        req = request([option("A", facts={"accessible": False, "movement": 20}),
                       option("B", facts={"accessible": True, "movement": 5})])
        req["payload"]["hard_constraints"] = {
            "accessible": {"equals": True}, "movement": {"max": 10}}
        self.assertEqual(run(req)["result"]["recommendation"], "B")

    def test_invalid_constraints(self):
        for checks in ({"capacity": {"unknown": 30}}, {"capacity": {}},
                       {"capacity": {"min": 40, "max": 20}}):
            req = request([option("A")])
            req["payload"]["hard_constraints"] = checks
            self.assertEqual(run(req)["status"], "invalid_input")

    def test_empty_options(self):
        response = run(request([]))
        self.assertEqual(response["status"], "no_solution")
        self.assertEqual(response["result"]["ranked_options"], [])
        self.check_contract(response)

    def test_invalid_wrapper_task_payload_and_duplicate_ids(self):
        wrong_task = request([])
        wrong_task["task"] = "schedule_class"
        missing = request([])
        del missing["payload"]["weights"]
        for req in (None, {}, wrong_task, missing, request([option("A"), option("A")])):
            response = run(req)
            self.assertEqual(response["status"], "invalid_input")
            self.check_contract(response)

    def test_input_is_not_modified_and_output_keeps_allocation(self):
        req = request([option("A", assignment={"room_id": "R101", "slot_id": "MON_09"})])
        before = deepcopy(req)
        response = run(req)
        self.assertEqual(req, before)
        returned = response["result"]["ranked_options"][0]["option"]
        self.assertEqual(returned["assignment"]["room_id"], "R101")
        returned["assignment"]["room_id"] = "changed"
        self.assertEqual(req, before)

    def test_saved_demonstration_request(self):
        path = Path(__file__).resolve().parents[1] / "data" / "group10_request.json"
        response = run(json.loads(path.read_text(encoding="utf-8")))
        self.assertEqual(response["status"], "success")
        self.assertEqual(response["result"]["recommendation"], "R102")
        self.check_contract(response)


if __name__ == "__main__":
    unittest.main()

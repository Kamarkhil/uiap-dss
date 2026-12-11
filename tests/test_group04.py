"""Required Group 4 tests and scheduling contract regressions."""

import json
from pathlib import Path
from unittest import TestCase

from modules.group01_controller import run as dispatch
from modules.group04_scheduler import run, validate_timetable


def demo_request():
    path = Path(__file__).resolve().parents[1] / "data" / "group04_demo.json"
    return json.loads(path.read_text(encoding="utf-8"))


class TestScheduler(TestCase):
    def test_course_availability_and_curriculum_conflict(self):
        request = demo_request()
        payload = request["payload"]
        payload["courses"] = [payload["courses"][0], payload["courses"][2]]
        for course in payload["courses"]:
            course["curriculum_ids"] = ["shared-program"]
        payload["rooms"].append({"room_id": "R103", "capacity": 40, "equipment": ["projector"]})
        first = {"course_id": "AI501", "room_id": "R103", "slot_id": "MON_09"}
        second = {"course_id": "AI503", "room_id": "R101", "slot_id": "MON_09"}
        payload["fixed_assignments"] = [first, second]
        self.assertIn(
            "Curriculum shared-program is double-booked in MON_09.",
            validate_timetable(payload, [first, second]),
        )
        for algorithm in ("basic", "mrv_forward_checking"):
            with self.subTest(algorithm=algorithm):
                payload["algorithm"] = algorithm
                self.assertEqual(run(request)["status"], "no_solution")

        payload["fixed_assignments"] = [first]
        payload["courses"][0]["available_slots"] = ["MON_10"]
        self.assertEqual(run(request)["status"], "no_solution")
        self.assertTrue(any(
            "course is unavailable" in error
            for error in validate_timetable(payload, [first, second])
        ))

    def test_feasible_dataset_through_controller(self):
        request = demo_request()
        response = dispatch(request)
        self.assertEqual(response["status"], "success")
        self.assertEqual(response["request_id"], request["request_id"])
        self.assertEqual(response["module"], "group04_scheduler")
        assignments = response["result"]["assignments"]
        self.assertEqual(len(assignments), 4)
        self.assertEqual(validate_timetable(request["payload"], assignments), [])
        self.assertEqual(assignments[-1]["slot_id"], "MON_09")

    def test_two_courses_fixed_to_same_room_and_slot(self):
        request = demo_request()
        request["payload"]["fixed_assignments"].append(
            {"course_id": "AI501", "room_id": "R101", "slot_id": "MON_09"}
        )
        for algorithm in ("basic", "mrv_forward_checking"):
            with self.subTest(algorithm=algorithm):
                request["payload"]["algorithm"] = algorithm
                response = run(request)
                self.assertEqual(response["status"], "no_solution")
                self.assertEqual(response["result"]["assignments"], [])
                self.assertIn("conflict", response["explanation"])

    def test_undersized_room_is_excluded(self):
        request = demo_request()
        payload = request["payload"]
        payload["courses"] = payload["courses"][:1]
        payload["fixed_assignments"] = []
        payload["rooms"].reverse()
        response = run(request)
        self.assertEqual(response["result"]["assignments"][0]["room_id"], "R101")
        payload["rooms"] = payload["rooms"][:2]
        self.assertEqual(run(request)["status"], "no_solution")

    def test_lecturer_double_booking_is_rejected(self):
        request = demo_request()
        payload = request["payload"]
        payload["fixed_assignments"] = [
            {"course_id": "AI501", "room_id": "R101", "slot_id": "MON_10"},
            {"course_id": "AI502", "session_number": 1, "room_id": "LAB1", "slot_id": "MON_10"},
        ]
        self.assertEqual(run(request)["status"], "no_solution")
        violations = validate_timetable(payload, payload["fixed_assignments"])
        self.assertIn("Lecturer L01 is double-booked in MON_10.", violations)
        self.assertTrue(any(error.startswith("Missing session") for error in violations))

    def test_both_solvers_produce_valid_timetables_and_report_search_effort(self):
        request = demo_request()
        attempted = {}
        for algorithm in ("basic", "mrv_forward_checking"):
            request["payload"]["algorithm"] = algorithm
            response = run(request)
            self.assertEqual(response["status"], "success")
            self.assertEqual(validate_timetable(request["payload"], response["result"]["assignments"]), [])
            self.assertGreaterEqual(response["metrics"]["runtime_ms"], 0)
            attempted[algorithm] = response["metrics"]["attempted_values"]
        self.assertLess(attempted["mrv_forward_checking"], attempted["basic"])

    def test_forward_checking_restores_domains_after_failed_branch(self):
        request = demo_request()
        request["payload"] = {
            "courses": [
                {"course_id": "A", "lecturer_id": "L1", "enrollment": 15, "required_equipment": ["screen"]},
                {"course_id": "B", "lecturer_id": "L1", "enrollment": 15, "required_equipment": ["computers"],
                 "sessions_per_week": 2},
            ],
            "rooms": [
                {"room_id": "R1", "capacity": 20, "equipment": ["screen"], "available_slots": ["X", "Z"]},
                {"room_id": "R2", "capacity": 20, "equipment": ["computers"], "available_slots": ["X", "Y"]},
            ],
            "slots": ["X", "Y", "Z"],
            "fixed_assignments": [],
        }
        response = run(request)
        self.assertEqual(response["status"], "success")
        self.assertGreater(response["metrics"]["backtracks"], 0)
        assignments = response["result"]["assignments"]
        self.assertEqual(assignments[0]["slot_id"], "Z")
        self.assertEqual(validate_timetable(request["payload"], assignments), [])

    def test_group7_exclusion_and_lecturer_availability(self):
        request = demo_request()
        payload = request["payload"]
        payload["ineligible_room_pairs"] = [{"course_id": "AI501", "room_id": "R101"}]
        self.assertEqual(run(request)["status"], "no_solution")
        payload["ineligible_room_pairs"].clear()
        payload["lecturers"][0]["available_slots"].remove("MON_11")
        self.assertEqual(run(request)["status"], "no_solution")

    def test_invalid_fixed_session_is_distinct_from_infeasibility(self):
        request = demo_request()
        request["payload"]["fixed_assignments"] = [{"course_id": "AI502", "slot_id": "MON_09"}]
        self.assertEqual(run(request)["status"], "invalid_input")

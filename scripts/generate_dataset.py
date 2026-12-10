import json
import random
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

DATASET_VERSION = "1.0"
RANDOM_SEED = 42

rng = random.Random(RANDOM_SEED)

def generate_rooms():
    room_specs = [
        ("R101", "B1", 40, ["projector", "whiteboard"], True),
        ("R102", "B1", 30, ["projector", "whiteboard"], True),
        ("R103", "B1", 60, ["projector", "whiteboard"], True),
        ("R104", "B1", 25, ["whiteboard"], False),

        ("R201", "B2", 45, ["projector", "whiteboard"], True),
        ("R202", "B2", 35, ["projector", "whiteboard"], True),
        ("LAB1", "B2", 25, ["computers", "projector"], True),
        ("LAB2", "B2", 35, ["computers", "projector"], True),

        ("R301", "B3", 50, ["projector", "whiteboard"], True),
        ("R302", "B3", 30, ["projector", "whiteboard"], True),
        ("LAB3", "B3", 30, ["computers", "projector"], True),
        ("R303", "B3", 20, ["whiteboard"], False),
    ]

    rooms = []

    for room_id, building, capacity, equipment, accessible in room_specs:
        rooms.append({
            "room_id": room_id,
            "building": building,
            "capacity": capacity,
            "equipment": equipment,
            "accessible": accessible,
            "status": (
                "unavailable"
                if room_id == "R303"
                else "available"
            )
        })

    return rooms

def generate_timeslots():
    days = [
        ("MON", "Monday"),
        ("TUE", "Tuesday"),
        ("WED", "Wednesday"),
        ("THU", "Thursday"),
    ]

    slots = []

    for short_day, day in days:
        slots.append({
            "slot_id": f"{short_day}_09",
            "day": day,
            "start": "09:00",
            "end": "10:30"
        })

        slots.append({
            "slot_id": f"{short_day}_11",
            "day": day,
            "start": "11:00",
            "end": "12:30"
        })

    return slots


def generate_lecturers(timeslots):
    names = [
        "Lecturer 01",
        "Lecturer 02",
        "Lecturer 03",
        "Lecturer 04",
        "Lecturer 05",
        "Lecturer 06",
        "Lecturer 07",
        "Lecturer 08",
        "Lecturer 09",
        "Lecturer 10",
    ]

    slot_ids = [
        slot["slot_id"]
        for slot in timeslots
    ]

    lecturers = []

    for i, name in enumerate(names, start=1):
        lecturers.append({
            "lecturer_id": f"L{i:02d}",
            "name": name,
            "department": "Computer Science",
            "available_slots": sorted(
                rng.sample(slot_ids, 6)
            )
        })

    return lecturers

def generate_courses():
    course_specs = [
        ("AI501", "AI Techniques", "L01", 30, ["projector"]),
        ("AI502", "Machine Learning", "L02", 35, ["projector"]),
        ("AI503", "Deep Learning", "L03", 30, ["projector"]),
        ("AI504", "Data Mining", "L04", 25, ["projector"]),
        ("AI505", "Natural Language Processing", "L05", 28, ["projector"]),

        ("CS501", "Database Systems", "L06", 40, ["projector"]),
        ("CS502", "Computer Networks", "L07", 35, ["projector"]),
        ("CS503", "Software Engineering", "L08", 45, ["projector"]),
        ("CS504", "Operating Systems", "L09", 30, ["projector"]),
        ("CS505", "Research Methodology", "L10", 25, ["whiteboard"]),

        ("LAB501", "Machine Learning Lab", "L02", 25, ["computers"]),
        ("LAB502", "Deep Learning Lab", "L03", 30, ["computers"]),
        ("LAB503", "Python Programming Lab", "L01", 20, ["computers"]),
        ("LAB504", "Database Lab", "L06", 25, ["computers"]),
        ("LAB505", "Networks Lab", "L07", 20, ["computers"]),
    ]

    courses = []

    for i, spec in enumerate(course_specs):
        course_id, name, lecturer_id, enrollment, equipment = spec

        courses.append({
            "course_id": course_id,
            "name": name,
            "lecturer_id": lecturer_id,
            "enrollment": enrollment,
            "required_equipment": equipment,
            "sessions_per_week": 2 if i < 5 else 1
        })

    return courses

def generate_requests(courses, lecturers):
    lecturer_map = {
        lecturer["lecturer_id"]: lecturer
        for lecturer in lecturers
    }

    requests = []
    request_number = 1

    for course in courses:
        lecturer = lecturer_map[course["lecturer_id"]]

        preferred_slots = rng.sample(
            lecturer["available_slots"],
            course["sessions_per_week"]
        )

        for session_number, slot in enumerate(
            preferred_slots, start=1
        ):
            requests.append({
                "request_id": f"REQ{request_number:03d}",
                "task": "schedule_class",
                "payload": {
                    "course_id": course["course_id"],
                    "session_number": session_number,
                    "preferred_slot": slot
                },
                "context": {
                    "dataset_version": DATASET_VERSION,
                    "simulation": True
                }
            })

            request_number += 1

    return requests

def generate_rules():
    rule_specs = [
        (
            "Room capacity",
            "Room capacity must be at least course enrollment.",
            "hard"
        ),
        (
            "Equipment requirement",
            "The room must contain all required course equipment.",
            "hard"
        ),
        (
            "Room conflict",
            "A room cannot host two classes in the same timeslot.",
            "hard"
        ),
        (
            "Lecturer conflict",
            "A lecturer cannot teach two classes simultaneously.",
            "hard"
        ),
        (
            "Room availability",
            "Unavailable rooms must not be allocated.",
            "hard"
        ),
        (
            "Lecturer availability",
            "A class must use a timeslot available to its lecturer.",
            "hard"
        ),
        (
            "Accessibility",
            "Accessibility requirements must be satisfied.",
            "hard"
        ),
        (
            "Fixed assignments",
            "Fixed academic assignments must be preserved.",
            "hard"
        ),
        (
            "Room utilisation",
            "Prefer rooms with fewer unused seats.",
            "soft"
        ),
        (
            "Movement preference",
            "Prefer allocations with lower lecturer travel costs.",
            "soft"
        )
    ]

    rules = []

    for i, (name, description, constraint_type) in enumerate(
        rule_specs, start=1
    ):
        rules.append({
            "rule_id": f"RULE{i:03d}",
            "name": name,
            "description": description,
            "constraint_type": constraint_type
        })

    return rules

def generate_campus_graph():
    nodes = [
        {"node_id": "Gate", "name": "Main Gate", "x": 30, "y": 0},
        {"node_id": "B1", "name": "Academic Building 1", "x": 0, "y": 40},
        {"node_id": "B2", "name": "Academic Building 2", "x": 60, "y": 40},
        {"node_id": "B3", "name": "Academic Building 3", "x": 60, "y": 90},
        {"node_id": "Library", "name": "University Library", "x": 30, "y": 40},
        {"node_id": "Admin", "name": "Administration", "x": 0, "y": 90},
    ]

    edge_specs = [
        ("Gate", "B1", 50),
        ("Gate", "B2", 80),
        ("B1", "Library", 40),
        ("Library", "B2", 60),
        ("B1", "Admin", 70),
        ("Library", "B3", 70),
        ("Admin", "B3", 90),
        ("B2", "B3", 50),
    ]

    edges = []

    for source, target, cost in edge_specs:
        edges.append({
            "source": source,
            "target": target,
            "cost": cost,
            "accessible": True
        })

    return {
        "directed": False,
        "cost_unit": "metres",
        "coordinate_unit": "metres",
        "nodes": nodes,
        "edges": edges
    }

def generate_observations():
    states = [
        "Available",
        "Occupied",
        "Unavailable"
    ]

    observations = [
        "ReportedFree",
        "ReportedBusy",
        "FaultReported"
    ]

    transition_model = {
        "Available": [0.75, 0.20, 0.05],
        "Occupied": [0.30, 0.65, 0.05],
        "Unavailable": [0.20, 0.05, 0.75]
    }

    emission_model = {
        "Available": [0.90, 0.08, 0.02],
        "Occupied": [0.10, 0.85, 0.05],
        "Unavailable": [0.05, 0.10, 0.85]
    }

    monitored_rooms = [
        "R101",
        "R102",
        "LAB1",
        "LAB2"
    ]

    records = []
    observation_number = 1

    for room_id in monitored_rooms:
        current_state = rng.choice(states)

        for time_index in range(1, 31):
            observed_status = rng.choices(
                observations,
                weights=emission_model[current_state],
                k=1
            )[0]

            records.append({
                "observation_id": f"OBS{observation_number:03d}",
                "room_id": room_id,
                "time_index": time_index,
                "observation": observed_status,
                "actual_state": current_state
            })

            current_state = rng.choices(
                states,
                weights=transition_model[current_state],
                k=1
            )[0]

            observation_number += 1

    return records

def save_json(filename, data):
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    file_path = DATA_DIR / filename

    with file_path.open("w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    count = len(data) if isinstance(data, list) else "object"

    print(f"Created {filename}: {count}")


def main():
    rng.seed(RANDOM_SEED)

    timeslots = generate_timeslots()
    lecturers = generate_lecturers(timeslots)
    rooms = generate_rooms()
    courses = generate_courses()

    requests = generate_requests(
        courses,
        lecturers
    )

    rules = generate_rules()
    campus_graph = generate_campus_graph()
    observations = generate_observations()

    metadata = {
        "project": "UIAP-DSS",
        "dataset_version": DATASET_VERSION,
        "random_seed": RANDOM_SEED,
        "synthetic": True,
        "approval_status": "proposed",
        "counts": {
            "rooms": len(rooms),
            "courses": len(courses),
            "lecturers": len(lecturers),
            "requests": len(requests),
            "timeslots": len(timeslots),
            "campus_locations": len(campus_graph["nodes"]),
            "rules": len(rules),
            "observations": len(observations)
        }
    }

    save_json("rooms.json", rooms)
    save_json("courses.json", courses)
    save_json("lecturers.json", lecturers)
    save_json("requests.json", requests)
    save_json("timeslots.json", timeslots)
    save_json("rules.json", rules)
    save_json("campus_graph.json", campus_graph)
    save_json("observations.json", observations)
    save_json("metadata.json", metadata)

    print("\nDataset generated successfully.")


if __name__ == "__main__":
    main()

    
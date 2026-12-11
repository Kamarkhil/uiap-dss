"""Regenerate the deterministic, fictional UIAP-DSS sample dataset.

Run from the repository root: python data/generate_synthetic.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def write(name, value):
    (HERE / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


buildings = [
    {"id": "B1", "name": "Main Building"},
    {"id": "B2", "name": "Science Building"},
    {"id": "B3", "name": "North Building"},
    {"id": "B4", "name": "West Building"},
    {"id": "B5", "name": "East Building"},
    {"id": "B6", "name": "South Building"},
]
timeslots = [{"id": f"{day}_{hour:02d}", "day": day, "start_hour": hour,
              "end_hour": hour + 2} for day in ("MON", "TUE") for hour in (9, 11, 13, 15)]
rooms = [
    {"id": "R101", "building_id": "B1", "capacity": 40, "equipment": ["projector", "whiteboard"], "accessible": True, "status": "available"},
    {"id": "R102", "building_id": "B1", "capacity": 25, "equipment": ["whiteboard"], "accessible": True, "status": "available"},
    {"id": "LAB1", "building_id": "B2", "capacity": 35, "equipment": ["computers", "projector"], "accessible": True, "status": "available"},
    {"id": "LAB2", "building_id": "B2", "capacity": 20, "equipment": ["computers"], "accessible": False, "status": "unavailable"},
]
for n in range(3, 9):
    rooms.append({"id": f"R{100+n}", "building_id": f"B{(n % 4) + 3}",
                  "capacity": 20 + 5 * n, "equipment": ["projector", "whiteboard"] if n % 2 else ["whiteboard"],
                  "accessible": True, "status": "available"})
rooms.extend([
    {"id": "LAB3", "building_id": "B3", "capacity": 30, "equipment": ["computers", "projector"], "accessible": True, "status": "available"},
    {"id": "LAB4", "building_id": "B5", "capacity": 28, "equipment": ["computers", "projector"], "accessible": True, "status": "occupied"},
])
lecturers = [{"id": f"L{n:02d}", "name": f"Lecturer {n:02d}"} for n in range(1, 11)]
courses = [
    {"id": "AI501", "name": "AI Techniques", "lecturer_id": "L01", "enrollment": 30, "required_equipment": ["projector"], "sessions_per_week": 2},
    {"id": "CS502", "name": "Data Structures", "lecturer_id": "L02", "enrollment": 24, "required_equipment": ["whiteboard"], "sessions_per_week": 2},
    {"id": "AI503", "name": "Machine Learning Lab", "lecturer_id": "L01", "enrollment": 20, "required_equipment": ["computers"], "sessions_per_week": 1},
]
names = ["Algorithms", "Database Systems", "Computer Networks", "Software Engineering", "Statistics",
         "Linear Algebra", "Knowledge Representation", "Natural Language Processing", "Computer Vision",
         "Research Methods", "Operating Systems", "Data Mining"]
for i, name in enumerate(names, start=4):
    lab = name in ("Computer Vision", "Data Mining")
    courses.append({"id": f"CS{500+i}", "name": name, "lecturer_id": f"L{((i-1) % 10)+1:02d}",
                    "enrollment": 18 + (i * 3) % 28,
                    "required_equipment": ["computers"] if lab else ["projector"] if i % 2 else ["whiteboard"],
                    "sessions_per_week": 1 + i % 2})

facts = []
def fact(predicate, *arguments):
    facts.append({"predicate": predicate, "arguments": list(arguments)})

for course in courses:
    fact("teaches", course["lecturer_id"], course["id"])
    fact("enrollment", course["id"], course["enrollment"])
    for equipment in course["required_equipment"]:
        fact("requires_equipment", course["id"], equipment)
for room in rooms:
    fact("located_in", room["id"], room["building_id"])
    fact("has_capacity", room["id"], room["capacity"])
    fact("accessible", room["id"], room["accessible"])
    fact("room_status", room["id"], room["status"])
    for equipment in room["equipment"]:
        fact("has_equipment", room["id"], equipment)
for room_id, slot_id in [("R101", "MON_09"), ("R102", "MON_11"), ("LAB1", "MON_09"),
                         ("LAB3", "TUE_09"), ("R103", "TUE_11"), ("R105", "MON_13")]:
    fact("available_at", room_id, slot_id)

requests = [{"request_id": f"REQ{n:03d}", "task": "schedule_class",
             "payload": {"course_id": courses[(n-1) % len(courses)]["id"],
                         "preferred_slot": timeslots[(n-1) % len(timeslots)]["id"]},
             "context": {"dataset_version": "1.0", "simulation": True}} for n in range(1, 21)]

rules = [
    {"rule_id": "RULE01", "name": "Capacity", "description": "Room capacity must be at least course enrollment.", "hard": True},
    {"rule_id": "RULE02", "name": "Equipment", "description": "Room equipment must include every course requirement.", "hard": True},
    {"rule_id": "RULE03", "name": "Room availability", "description": "An unavailable room cannot be assigned.", "hard": True},
    {"rule_id": "RULE04", "name": "Room conflict", "description": "A room may host at most one course per timeslot.", "hard": True},
    {"rule_id": "RULE05", "name": "Lecturer conflict", "description": "A lecturer may teach at most one course per timeslot.", "hard": True},
    {"rule_id": "RULE06", "name": "Accessibility", "description": "An accessibility request needs an accessible room.", "hard": True},
    {"rule_id": "RULE07", "name": "Laboratory", "description": "Courses requiring computers must use a room with computers.", "hard": True},
    {"rule_id": "RULE08", "name": "Timeslot", "description": "Assignments must use a defined timeslot.", "hard": True},
    {"rule_id": "RULE09", "name": "Preference", "description": "Prefer the requested timeslot when hard constraints permit.", "hard": False},
    {"rule_id": "RULE10", "name": "Movement", "description": "Prefer lower travel cost between consecutive classes.", "hard": False},
]

locations = [{"id": b["id"], "name": b["name"]} for b in buildings]
locations.extend([{"id": "Gate", "name": "Main Gate"}, {"id": "Library", "name": "Library"}])
edge_specs = [("Gate", "B1", 2), ("B1", "B2", 3), ("B1", "B3", 4),
              ("B2", "B4", 3), ("B3", "B5", 2), ("B4", "B6", 4),
              ("B5", "B6", 3), ("B2", "Library", 2), ("B5", "Library", 5)]
campus_graph = {"locations": locations,
                "edges": [{"from": a, "to": b, "cost": cost, "bidirectional": True}
                          for a, b, cost in edge_specs], "cost_unit": "walking_minutes"}

observations = []
available_rooms = [r for r in rooms if r["status"] == "available"]
for i in range(100):
    room = available_rooms[i % len(available_rooms)]
    actual = "occupied" if i % 9 == 0 else "unavailable" if i % 17 == 0 else "available"
    reported = "available" if i % 13 == 0 else actual
    observations.append({"observation_id": f"OBS{i+1:03d}", "room_id": room["id"],
                         "slot_id": timeslots[i % len(timeslots)]["id"], "sequence": i + 1,
                         "actual_status": actual, "reported_status": reported,
                         "maintenance_reported": actual == "unavailable"})

write("rooms.json", [{"room_id": r["id"], **{k: v for k, v in r.items() if k != "id"}} for r in rooms])
write("courses.json", [{"course_id": c["id"], **{k: v for k, v in c.items() if k != "id"}} for c in courses])
write("lecturers.json", [{"lecturer_id": l["id"], "name": l["name"]} for l in lecturers])
write("requests.json", requests)
write("rules.json", rules)
write("campus_graph.json", campus_graph)
write("observations.json", observations)
write("knowledge_facts.json", {"entities": {"rooms": rooms, "courses": courses, "lecturers": lecturers,
                                            "buildings": buildings, "timeslots": timeslots}, "facts": facts})

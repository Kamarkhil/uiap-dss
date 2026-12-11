"""Group 4 classroom scheduling with backtracking and forward checking."""

from dataclasses import dataclass
from time import perf_counter


@dataclass(frozen=True)
class Problem:
    sessions: dict
    rooms: dict
    slots: tuple
    room_slots: dict
    lecturer_slots: dict
    course_slots: dict
    curricula: dict
    fixed: dict
    ineligible_pairs: set


def _index(rows, key):
    indexed = {}
    for row in _records(rows, f"{key} records"):
        identifier = row[key]
        if not isinstance(identifier, str) or not identifier.strip() or identifier in indexed:
            raise ValueError(f"Expected a unique nonempty {key}: {identifier!r}.")
        indexed[identifier] = row
    return indexed


def _string_set(values, field):
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise ValueError(f"{field} must be a list of strings.")
    return set(values)


def _load_problem(payload):
    courses = _index(payload["courses"], "course_id")
    rooms = _index(payload["rooms"], "room_id")
    slot_rows = payload["slots"]
    if isinstance(slot_rows, list):
        slot_rows = [{"slot_id": row} if isinstance(row, str) else row for row in slot_rows]
    slots = tuple(_index(slot_rows, "slot_id"))
    lecturers = _index(payload.get("lecturers", []), "lecturer_id")
    room_slots = _availability(rooms, slots)
    lecturer_slots = _availability(lecturers, slots)
    course_slots = _availability(courses, slots)
    curricula = {
        course_id: _string_set(course.get("curriculum_ids", []), "curriculum_ids")
        for course_id, course in courses.items()
    }

    room_data = {}
    for room_id, room in rooms.items():
        capacity = room["capacity"]
        if type(capacity) is not int or capacity < 0:
            raise ValueError(f"Invalid capacity for {room_id}.")
        room_data[room_id] = (capacity, _string_set(room.get("equipment", []), "equipment"))

    sessions = {}
    for course_id, course in courses.items():
        lecturer = course["lecturer_id"]
        enrollment = course["enrollment"]
        count = course.get("sessions_per_week", 1)
        if not isinstance(lecturer, str) or not lecturer.strip():
            raise ValueError(f"Missing lecturer ID for {course_id}.")
        if "lecturers" in payload and lecturer not in lecturers:
            raise ValueError(f"Unknown lecturer {lecturer} for {course_id}.")
        if type(enrollment) is not int or enrollment < 0 or type(count) is not int or count < 1:
            raise ValueError(f"Invalid enrollment or session count for {course_id}.")
        equipment = _string_set(course.get("required_equipment", []), "required_equipment")
        for number in range(1, count + 1):
            sessions[(course_id, number)] = (lecturer, enrollment, equipment)

    fixed = {}
    for record in _records(payload["fixed_assignments"], "fixed_assignments"):
        course_id = record["course_id"]
        count = courses[course_id].get("sessions_per_week", 1)
        number = record.get("session_number", 1 if count == 1 else None)
        session = (course_id, number)
        room, slot = record.get("room_id"), record.get("slot_id")
        if type(number) is not int or session not in sessions or session in fixed:
            raise ValueError(f"Invalid or duplicate fixed session for {course_id}.")
        if (room is None and slot is None) or (room is not None and room not in rooms) or (
            slot is not None and slot not in slots
        ):
            raise ValueError(f"Invalid fixed room or slot for {course_id}.")
        fixed[session] = (room, slot)

    denied = set()
    for record in _records(payload.get("ineligible_room_pairs", []), "ineligible_room_pairs"):
        pair = (record["course_id"], record["room_id"])
        if pair[0] not in courses or pair[1] not in rooms:
            raise ValueError(f"Unknown course or room in eligibility rule: {pair}.")
        denied.add(pair)

    for room_id, room in rooms.items():
        if room.get("status", "available") != "available":
            room_slots[room_id].clear()
    return Problem(sessions, room_data, slots, room_slots, lecturer_slots, course_slots, curricula, fixed, denied)


def _records(values, field):
    if not isinstance(values, list) or any(not isinstance(record, dict) for record in values):
        raise ValueError(f"{field} must be a list of objects.")
    return values


def _availability(records, slots):
    availability = {}
    for identifier, record in records.items():
        values = _string_set(record.get("available_slots", list(slots)), "available_slots")
        if values.difference(slots):
            raise ValueError(f"{identifier} lists an unknown available slot.")
        availability[identifier] = values
    return availability


def _eligibility_problem(problem, session, room, slot):
    lecturer, enrollment, equipment = problem.sessions[session]
    capacity, supplied_equipment = problem.rooms[room]
    fixed_room, fixed_slot = problem.fixed.get(session, (None, None))
    if capacity < enrollment:
        return "room capacity is insufficient"
    if not equipment.issubset(supplied_equipment):
        return "required equipment is missing"
    if slot not in problem.room_slots[room] or slot not in problem.lecturer_slots.get(lecturer, problem.slots):
        return "room or lecturer is unavailable"
    if slot not in problem.course_slots[session[0]]:
        return "the course is unavailable in this slot"
    if (session[0], room) in problem.ineligible_pairs:
        return "an eligibility rule excludes the room"
    if (fixed_room is not None and room != fixed_room) or (fixed_slot is not None and slot != fixed_slot):
        return "the fixed assignment is violated"
    return None


def _validate(problem, assignments):
    """Check completeness, each assignment, and collisions without running search."""
    if not isinstance(assignments, list):
        return ["Assignments must be a list of objects."]
    errors = []
    seen, occupied_rooms, occupied_lecturers = set(), set(), set()
    occupied_curricula = set()
    for record in assignments:
        if not isinstance(record, dict):
            errors.append(f"Expected an assignment object, received {record!r}.")
            continue
        course = record.get("course_id")
        number = record.get("session_number", 1)
        room, slot = record.get("room_id"), record.get("slot_id")
        if not all(isinstance(value, str) for value in (course, room, slot)) or type(number) is not int:
            errors.append(f"Invalid course, session number, room, or slot in {record!r}.")
            continue
        session = (course, number)
        if session not in problem.sessions or room not in problem.rooms or slot not in problem.slots:
            errors.append(f"Unknown session, room, or slot in {record!r}.")
            continue
        if session in seen:
            errors.append(f"Repeated session {session}.")
        seen.add(session)
        violation = _eligibility_problem(problem, session, room, slot)
        if violation:
            errors.append(f"{session}: {violation}.")
        lecturer = problem.sessions[session][0]
        if (room, slot) in occupied_rooms:
            errors.append(f"Room {room} is double-booked in {slot}.")
        if (lecturer, slot) in occupied_lecturers:
            errors.append(f"Lecturer {lecturer} is double-booked in {slot}.")
        for curriculum in sorted(problem.curricula[course]):
            if (curriculum, slot) in occupied_curricula:
                errors.append(f"Curriculum {curriculum} is double-booked in {slot}.")
            occupied_curricula.add((curriculum, slot))
        occupied_rooms.add((room, slot))
        occupied_lecturers.add((lecturer, slot))
    for session in sorted(problem.sessions.keys() - seen):
        errors.append(f"Missing session {session}.")
    return errors


def validate_timetable(payload, assignments):
    """Return violations for a proposed timetable under the supplied scheduling data."""
    return _validate(_load_problem(payload), assignments)


def _search(conflicts, domains, current, enhanced, metrics):
    if not domains:
        return True

    session = min(domains, key=lambda item: len(domains[item])) if enhanced else next(iter(domains))
    remaining = {other: values for other, values in domains.items() if other != session}
    conflicting_sessions = conflicts[session]

    for room, slot in domains[session]:
        metrics["attempted_values"] += 1
        if any(
            slot == used_slot and (room == used_room or other in conflicting_sessions)
            for other, (used_room, used_slot) in current.items()
        ):
            continue

        next_domains = remaining
        if enhanced:
            # Keep parent domains intact so a failed branch cannot affect its siblings.
            next_domains = {
                other: [
                    (other_room, other_slot) for other_room, other_slot in values
                    if other_slot != slot or (other_room != room and other not in conflicting_sessions)
                ]
                for other, values in remaining.items()
            }
            metrics["pruned_values"] += sum(
                len(remaining[other]) - len(values) for other, values in next_domains.items()
            )
            if any(not values for values in next_domains.values()):
                metrics["backtracks"] += 1
                continue

        current[session] = (room, slot)
        if _search(conflicts, next_domains, current, enhanced, metrics):
            return True
        del current[session]
        metrics["backtracks"] += 1
    return False


def run(input_data: dict) -> dict:
    """Handle the shared schedule_class request and response contract."""
    start = perf_counter()
    metrics = {"attempted_values": 0, "pruned_values": 0, "backtracks": 0}

    def response(status, explanation, assignments=None, error=None):
        return {
            "request_id": input_data.get("request_id") if isinstance(input_data, dict) else None,
            "module": "group04_scheduler",
            "status": status,
            "result": {"assignments": assignments if assignments is not None else []},
            "explanation": explanation,
            "metrics": {**metrics, "runtime_ms": (perf_counter() - start) * 1000},
            "error": error,
        }

    try:
        if not isinstance(input_data, dict) or input_data.get("task") != "schedule_class":
            raise ValueError("Expected a schedule_class request.")
        payload = input_data["payload"]
        algorithm = payload.get("algorithm", "mrv_forward_checking")
        if algorithm not in ("basic", "mrv_forward_checking"):
            raise ValueError("algorithm must be basic or mrv_forward_checking.")
        problem = _load_problem(payload)
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        return response("invalid_input", "The scheduling request is invalid.", error=str(exc))

    metrics["algorithm"] = algorithm
    domains = {
        session: [
            (room, slot) for room in problem.rooms for slot in problem.slots
            if _eligibility_problem(problem, session, room, slot) is None
        ]
        for session in problem.sessions
    }
    empty = [f"{course} session {number}" for (course, number), values in domains.items() if not values]
    if empty:
        return response("no_solution", f"No eligible room and slot for {', '.join(empty)}.")
    current = {}
    conflicts = {
        session: {
            other for other, (other_lecturer, _, _) in problem.sessions.items()
            if lecturer == other_lecturer or not problem.curricula[session[0]].isdisjoint(problem.curricula[other[0]])
        }
        for session, (lecturer, _, _) in problem.sessions.items()
    }
    try:
        found = _search(conflicts, domains, current, algorithm == "mrv_forward_checking", metrics)
    except RecursionError:
        return response("error", "Search exceeded Python's recursion limit.", error="RecursionError")
    if not found:
        return response("no_solution", "Eligible choices cannot be combined without a room, lecturer, or curriculum conflict.")

    assignments = [
        {"course_id": course, "session_number": number, "room_id": room, "slot_id": slot}
        for (course, number), (room, slot) in sorted(current.items())
    ]
    violations = _validate(problem, assignments)
    if violations:
        return response("error", "The proposed timetable failed independent validation.", error=violations)
    return response("success", f"All {len(assignments)} sessions satisfy the scheduling constraints.", assignments)

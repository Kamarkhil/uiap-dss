"""
Shared university environment validation.

Checks dataset structure, entity identifiers
and references between university entities.
"""

from math import hypot


ENTITY_ID_FIELDS = {
    "rooms": "room_id",
    "courses": "course_id",
    "lecturers": "lecturer_id",
    "timeslots": "slot_id",
    "requests": "request_id",
    "rules": "rule_id",
    "observations": "observation_id"
}


def validate_unique_ids(records, id_field, entity_name):
    errors = []
    seen = set()

    for record in records:
        if not isinstance(record, dict):
            errors.append(
                f"Invalid record in {entity_name}."
            )
            continue

        entity_id = record.get(id_field)

        if not isinstance(entity_id, str) or not entity_id.strip():
            errors.append(
                f"Missing or invalid {id_field} in {entity_name}."
            )
            continue

        if entity_id in seen:
            errors.append(
                f"Duplicate {id_field}: {entity_id}"
            )

        seen.add(entity_id)

    return errors


def validate_environment(environment: dict) -> list:
    """
    Return a list of validation errors.

    An empty list indicates that the dataset
    passed the implemented validation checks.
    """

    errors = []

    # 1. Validate dataset structure and unique IDs.

    for entity_name, id_field in ENTITY_ID_FIELDS.items():
        records = environment.get(entity_name)

        if not isinstance(records, list):
            errors.append(
                f"{entity_name} must be a list."
            )
            continue

        errors.extend(
            validate_unique_ids(
                records,
                id_field,
                entity_name
            )
        )

    graph = environment.get("campus_graph")

    if not isinstance(graph, dict):
        errors.append("campus_graph must be an object.")

    metadata = environment.get("metadata")

    if not isinstance(metadata, dict):
        errors.append("metadata must be an object.")

    if errors:
        return errors

    # 2. Collect entity identifiers.

    room_ids = {
        room["room_id"]
        for room in environment["rooms"]
    }

    course_ids = {
        course["course_id"]
        for course in environment["courses"]
    }

    lecturer_ids = {
        lecturer["lecturer_id"]
        for lecturer in environment["lecturers"]
    }

    slot_ids = {
        slot["slot_id"]
        for slot in environment["timeslots"]
    }

    # 3. Validate campus graph nodes.

    nodes = graph.get("nodes")
    edges = graph.get("edges")

    if not isinstance(nodes, list):
        return errors + ["Campus nodes must be a list."]

    if not isinstance(edges, list):
        return errors + ["Campus edges must be a list."]

    node_errors = validate_unique_ids(
        nodes,
        "node_id",
        "campus nodes"
    )

    if node_errors:
        return errors + node_errors

    node_map = {
        node["node_id"]: node
        for node in nodes
    }

    # 4. Validate rooms.

    for room in environment["rooms"]:
        room_id = room["room_id"]
        capacity = room.get("capacity")

        if type(capacity) is not int or capacity <= 0:
            errors.append(
                f"Invalid capacity for room {room_id}."
            )

        if room.get("building") not in node_map:
            errors.append(
                f"Unknown building for room {room_id}."
            )

        if not isinstance(room.get("equipment"), list):
            errors.append(
                f"Invalid equipment list for room {room_id}."
            )

        if room.get("status") not in {
            "available", "occupied", "unavailable"
        }:
            errors.append(
                f"Invalid status for room {room_id}."
            )

        if type(room.get("accessible")) is not bool:
            errors.append(
                f"Invalid accessibility for room {room_id}."
            )

    # 5. Validate courses.

    for course in environment["courses"]:
        course_id = course["course_id"]
        enrollment = course.get("enrollment")
        sessions = course.get("sessions_per_week")

        if course.get("lecturer_id") not in lecturer_ids:
            errors.append(
                f"Unknown lecturer for course {course_id}."
            )

        if type(enrollment) is not int or enrollment <= 0:
            errors.append(
                f"Invalid enrollment for course {course_id}."
            )

        if type(sessions) is not int or sessions <= 0:
            errors.append(
                f"Invalid session count for course {course_id}."
            )

        if not isinstance(
            course.get("required_equipment"), list
        ):
            errors.append(
                f"Invalid equipment requirements for {course_id}."
            )

    # 6. Validate lecturer availability.

    for lecturer in environment["lecturers"]:
        available_slots = lecturer.get("available_slots")

        if not isinstance(available_slots, list):
            errors.append(
                f"Invalid availability for "
                f"{lecturer['lecturer_id']}."
            )
            continue

        for slot in available_slots:
            if slot not in slot_ids:
                errors.append(
                    f"Unknown lecturer timeslot: {slot}"
                )

    # 7. Validate scheduling requests.

    for request in environment["requests"]:
        request_id = request["request_id"]
        payload = request.get("payload")
        context = request.get("context")

        if not isinstance(payload, dict):
            errors.append(
                f"Invalid payload in {request_id}."
            )
            continue

        if request.get("task") != "schedule_class":
            errors.append(
                f"Invalid dataset task in {request_id}."
            )

        if payload.get("course_id") not in course_ids:
            errors.append(
                f"Unknown course in request {request_id}."
            )

        if payload.get("preferred_slot") not in slot_ids:
            errors.append(
                f"Unknown timeslot in request {request_id}."
            )

        if not isinstance(context, dict):
            errors.append(
                f"Invalid context in {request_id}."
            )

        elif context.get("dataset_version") != metadata.get(
            "dataset_version"
        ):
            errors.append(
                f"Dataset version mismatch in {request_id}."
            )

    # 8. Validate graph edges.

    for edge in edges:
        if not isinstance(edge, dict):
            errors.append("Invalid campus edge.")
            continue

        source = edge.get("source")
        target = edge.get("target")
        cost = edge.get("cost")

        if source not in node_map or target not in node_map:
            errors.append(
                f"Invalid graph edge: {source} -> {target}"
            )
            continue

        if type(cost) not in (int, float) or cost <= 0:
            errors.append(
                f"Invalid route cost: {source} -> {target}"
            )
            continue

        try:
            a = node_map[source]
            b = node_map[target]

            straight_line = hypot(
                a["x"] - b["x"],
                a["y"] - b["y"]
            )

            if cost < straight_line:
                errors.append(
                    f"Edge cost below straight-line distance: "
                    f"{source} -> {target}"
                )

        except (KeyError, TypeError):
            errors.append(
                f"Invalid coordinates: {source} or {target}"
            )

    # 9. Validate observations.

    seen_observation_times = set()

    for record in environment["observations"]:
        room_id = record.get("room_id")
        time_index = record.get("time_index")

        if room_id not in room_ids:
            errors.append(
                f"Unknown room in observation "
                f"{record['observation_id']}."
            )

        if type(time_index) is not int or time_index <= 0:
            errors.append(
                f"Invalid observation time in "
                f"{record['observation_id']}."
            )
            continue

        observation_key = (room_id, time_index)

        if observation_key in seen_observation_times:
            errors.append(
                f"Duplicate room observation time: "
                f"{observation_key}"
            )

        seen_observation_times.add(observation_key)

        if record.get("observation") not in {
            "ReportedFree",
            "ReportedBusy",
            "FaultReported"
        }:
            errors.append(
                f"Invalid observation value in "
                f"{record['observation_id']}."
            )

        if record.get("actual_state") not in {
            "Available",
            "Occupied",
            "Unavailable"
        }:
            errors.append(
                f"Invalid actual room state in "
                f"{record['observation_id']}."
            )

    # 10. Validate constraint categories.

    for rule in environment["rules"]:
        if rule.get("constraint_type") not in {"hard", "soft"}:
            errors.append(
                f"Invalid constraint type in {rule['rule_id']}."
            )

    return errors
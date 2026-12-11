import json
from copy import deepcopy

import pytest

from shared.loader import (
    load_environment,
    load_json,
    get_course,
    get_room,
    get_lecturer,
    get_timeslot,
    get_available_rooms,
    DataLoadingError
)

from shared.validation import validate_environment


@pytest.fixture
def environment():
    return load_environment()


def test_dataset_loads_successfully(environment):
    assert isinstance(environment, dict)
    assert "rooms" in environment
    assert "courses" in environment
    assert "lecturers" in environment


def test_dataset_minimum_sizes(environment):
    assert len(environment["rooms"]) >= 12
    assert len(environment["courses"]) >= 15
    assert len(environment["lecturers"]) >= 10
    assert len(environment["requests"]) >= 20
    assert len(environment["timeslots"]) >= 8
    assert len(environment["rules"]) >= 10
    assert len(environment["observations"]) >= 100

    assert len(
        environment["campus_graph"]["nodes"]
    ) >= 6


def test_valid_environment(environment):
    errors = validate_environment(environment)

    assert errors == []


def test_get_existing_course(environment):
    course = get_course("AI501", environment)

    assert course is not None
    assert course["course_id"] == "AI501"
    assert course["enrollment"] == 30


def test_get_unknown_course(environment):
    course = get_course("UNKNOWN", environment)

    assert course is None


def test_get_existing_room(environment):
    room = get_room("R101", environment)

    assert room is not None
    assert room["capacity"] == 40


def test_get_existing_lecturer(environment):
    lecturer = get_lecturer("L01", environment)

    assert lecturer is not None


def test_get_existing_timeslot(environment):
    slot = get_timeslot("MON_09", environment)

    assert slot is not None


def test_available_rooms(environment):
    rooms = get_available_rooms(environment)

    assert len(rooms) == 11

    assert all(
        room["status"] == "available"
        for room in rooms
    )


def test_duplicate_room_detected(environment):
    invalid_environment = deepcopy(environment)

    invalid_environment["rooms"].append(
        invalid_environment["rooms"][0].copy()
    )

    errors = validate_environment(
        invalid_environment
    )

    assert any(
        "Duplicate room_id" in error
        for error in errors
    )


def test_unknown_lecturer_detected(environment):
    invalid_environment = deepcopy(environment)

    invalid_environment["courses"][0][
        "lecturer_id"
    ] = "L999"

    errors = validate_environment(
        invalid_environment
    )

    assert any(
        "Unknown lecturer" in error
        for error in errors
    )


def test_invalid_room_capacity(environment):
    invalid_environment = deepcopy(environment)

    invalid_environment["rooms"][0][
        "capacity"
    ] = -10

    errors = validate_environment(
        invalid_environment
    )

    assert any(
        "Invalid capacity" in error
        for error in errors
    )


def test_unknown_request_course(environment):
    invalid_environment = deepcopy(environment)

    invalid_environment["requests"][0][
        "payload"
    ]["course_id"] = "AI999"

    errors = validate_environment(
        invalid_environment
    )

    assert any(
        "Unknown course" in error
        for error in errors
    )


def test_missing_json_file(tmp_path):
    with pytest.raises(DataLoadingError):
        load_json(
            "missing_file.json",
            tmp_path
        )


def test_invalid_json_file(tmp_path):
    file_path = tmp_path / "invalid.json"

    file_path.write_text(
        "{ invalid json }",
        encoding="utf-8"
    )

    with pytest.raises(DataLoadingError):
        load_json(
            "invalid.json",
            tmp_path
        )


def test_observation_sequences(environment):
    grouped = {}

    for record in environment["observations"]:
        grouped.setdefault(
            record["room_id"], []
        ).append(record["time_index"])

    for times in grouped.values():
        assert sorted(times) == list(
            range(1, len(times) + 1)
        )
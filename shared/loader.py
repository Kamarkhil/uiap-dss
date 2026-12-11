"""
Shared university dataset loader.

Provides reusable functions for loading university
environment data from JSON files.
"""

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"


DATA_FILES = {
    "rooms": "rooms.json",
    "courses": "courses.json",
    "lecturers": "lecturers.json",
    "requests": "requests.json",
    "timeslots": "timeslots.json",
    "rules": "rules.json",
    "campus_graph": "campus_graph.json",
    "observations": "observations.json",
    "metadata": "metadata.json"
}


class DataLoadingError(Exception):
    """Raised when university data cannot be loaded."""
    pass


def load_json(filename: str, data_dir: Path = DATA_DIR):
    """
    Load one JSON file from the university dataset.
    """

    file_path = Path(data_dir) / filename

    try:
        with file_path.open(
            "r",
            encoding="utf-8"
        ) as file:
            return json.load(file)

    except FileNotFoundError as error:
        raise DataLoadingError(
            f"Data file not found: {filename}"
        ) from error

    except json.JSONDecodeError as error:
        raise DataLoadingError(
            f"Invalid JSON format in {filename}: {error}"
        ) from error

    except OSError as error:
        raise DataLoadingError(
            f"Cannot read {filename}: {error}"
        ) from error


def load_environment(data_dir: Path = DATA_DIR) -> dict:
    """
    Load the complete university environment.
    """

    environment = {}

    for key, filename in DATA_FILES.items():
        environment[key] = load_json(
            filename,
            data_dir
        )

    return environment


def get_room(room_id: str, environment: dict):
    """Find a room by its unique identifier."""

    for room in environment["rooms"]:
        if room["room_id"] == room_id:
            return room

    return None


def get_course(course_id: str, environment: dict):
    """Find a course by its unique identifier."""

    for course in environment["courses"]:
        if course["course_id"] == course_id:
            return course

    return None


def get_lecturer(lecturer_id: str, environment: dict):
    """Find a lecturer by their unique identifier."""

    for lecturer in environment["lecturers"]:
        if lecturer["lecturer_id"] == lecturer_id:
            return lecturer

    return None


def get_timeslot(slot_id: str, environment: dict):
    """Find a timeslot by its unique identifier."""

    for slot in environment["timeslots"]:
        if slot["slot_id"] == slot_id:
            return slot

    return None


def get_available_rooms(environment: dict) -> list:
    """Return all rooms marked as available."""

    return [
        room
        for room in environment["rooms"]
        if room["status"] == "available"
    ]
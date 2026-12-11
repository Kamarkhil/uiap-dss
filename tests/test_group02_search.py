
from pathlib import Path

import pytest

from modules.group02_search import (
    load_graph,
    bfs,
    ucs,
    astar
)


# Find the actual campus graph JSON file
ROOT = Path(__file__).resolve().parents[1]

GRAPH_CANDIDATES = [
    ROOT / "campus_graph.json",
    ROOT / "data" / "campus_graph.json"
]

GRAPH_FILE = next(
    (path for path in GRAPH_CANDIDATES if path.exists()),
    None
)


@pytest.fixture
def campus_data():
    """Load the real campus graph for testing."""

    if GRAPH_FILE is None:
        pytest.fail("campus_graph.json was not found.")

    graph, coordinates, names = load_graph(str(GRAPH_FILE))

    return graph, coordinates, names


# TEST 1: A valid route exists
def test_connected_route(campus_data):

    graph, coordinates, names = campus_data

    result = bfs(graph, "Gate", "B3")

    assert result["status"] == "success"
    assert result["path"][0] == "Gate"
    assert result["path"][-1] == "B3"
    assert result["total_cost"] > 0

    print("\nTest 1 passed: A valid route was found.")


# TEST 2: UCS and A* find the same optimal cost
def test_ucs_astar_same_optimal_cost(campus_data):

    graph, coordinates, names = campus_data

    ucs_result = ucs(graph, "Gate", "B3")

    astar_result = astar(
        graph,
        coordinates,
        "Gate",
        "B3"
    )

    assert ucs_result["status"] == "success"
    assert astar_result["status"] == "success"

    assert ucs_result["total_cost"] == astar_result["total_cost"]

    assert ucs_result["total_cost"] == 130

    print("\nTest 2 passed: UCS and A* found the same optimal cost.")


# TEST 3: Blocked route and alternative route
def test_blocked_route_uses_alternative(campus_data):

    graph, coordinates, names = campus_data

    blocked_edges = {
        frozenset(("Gate", "B2"))
    }

    result = ucs(
        graph,
        "Gate",
        "B3",
        blocked_edges
    )

    assert result["status"] == "success"

    assert "B2" not in result["path"]

    assert result["total_cost"] == 160

    print("\nTest 3 passed: An alternative route was found.")


# TEST 4: Destination is unreachable
def test_unreachable_destination(campus_data):

    graph, coordinates, names = campus_data

    # Add a disconnected location
    graph["Remote"] = []

    result = ucs(graph, "Gate", "Remote")

    assert result["status"] == "no_solution"
    assert result["path"] == []
    assert result["total_cost"] is None

    print("\nTest 4 passed: Unreachable destination detected.")


# TEST 5: Start and goal are the same
def test_start_equals_goal(campus_data):

    graph, coordinates, names = campus_data

    result = ucs(graph, "Gate", "Gate")

    assert result["status"] == "success"
    assert result["path"] == ["Gate"]
    assert result["total_cost"] == 0

    print("\nTest 5 passed: Same start and destination.")



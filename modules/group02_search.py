
import json
import math
import heapq

from collections import deque
from itertools import count

#Implement the graph representation


import json

def load_graph(filename):
    with open(filename, "r", encoding="utf-8") as file:
        data = json.load(file)

    graph = {}
    coordinates = {}
    names = {}

    # Read locations
    for node in data["nodes"]:
        node_id = node["node_id"]

        graph[node_id] = []
        coordinates[node_id] = (node["x"], node["y"])
        names[node_id] = node["name"]

    # Read connections
    for edge in data["edges"]:
        source = edge["source"]
        target = edge["target"]
        cost = edge["cost"]

        if source not in graph or target not in graph:
            raise ValueError("Edge refers to an unknown location")

        if not isinstance(cost, (int, float)) or cost <= 0:
            raise ValueError("Edge cost must be positive")

        graph[source].append((target, cost))

        if not data["directed"]:
            graph[target].append((source, cost))

    return graph, coordinates, names

# Implement common helper functions

def reconstruct_path(parent, goal):
    path = []
    current = goal

    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path


def path_cost(graph, path):
    total = 0

    for i in range(len(path) - 1):
        current = path[i]
        next_node = path[i + 1]

        for neighbor, cost in graph[current]:
            if neighbor == next_node:
                total += cost
                break

    return total

# Implement BFS

def bfs(graph, start, goal, blocked_edges=None):

    blocked_edges = blocked_edges or set()

    if start not in graph or goal not in graph:
        raise ValueError("Unknown start or goal")

    queue = deque([start])

    visited = {start}
    parent = {start: None}

    expanded_nodes = 0

    while queue:

        current = queue.popleft()
        expanded_nodes += 1

        if current == goal:
            path = reconstruct_path(parent, goal)

            return {
                "status": "success",
                "path": path,
                "total_cost": path_cost(graph, path),
                "expanded_nodes": expanded_nodes
            }

        for neighbor, cost in graph[current]:

            edge = frozenset((current, neighbor))

            if edge in blocked_edges:
                continue

            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] = current
                queue.append(neighbor)

    return {
        "status": "no_solution",
        "path": [],
        "total_cost": None,
        "expanded_nodes": expanded_nodes
    }

# Implement UCS

def ucs(graph, start, goal, blocked_edges=None):

    blocked_edges = blocked_edges or set()

    if start not in graph or goal not in graph:
        raise ValueError("Unknown start or goal")

    tie = count()

    frontier = [(0, next(tie), start)]

    best_cost = {start: 0}
    parent = {start: None}

    expanded_nodes = 0

    while frontier:

        current_cost, _, current = heapq.heappop(frontier)

        # Ignore outdated priority-queue entries
        if current_cost != best_cost[current]:
            continue

        expanded_nodes += 1

        if current == goal:
            path = reconstruct_path(parent, goal)

            return {
                "status": "success",
                "path": path,
                "total_cost": current_cost,
                "expanded_nodes": expanded_nodes
            }

        for neighbor, edge_cost in graph[current]:

            edge = frozenset((current, neighbor))

            if edge in blocked_edges:
                continue

            new_cost = current_cost + edge_cost

            if new_cost < best_cost.get(neighbor, float("inf")):

                best_cost[neighbor] = new_cost
                parent[neighbor] = current

                heapq.heappush(
                    frontier,
                    (new_cost, next(tie), neighbor)
                )

    return {
        "status": "no_solution",
        "path": [],
        "total_cost": None,
        "expanded_nodes": expanded_nodes
    }

# Implement A*

def heuristic(coordinates, current, goal):

    x1, y1 = coordinates[current]
    x2, y2 = coordinates[goal]

    return math.sqrt(
        (x2 - x1) ** 2 +
        (y2 - y1) ** 2
    )


def astar(graph, coordinates, start, goal, blocked_edges=None):

    blocked_edges = blocked_edges or set()

    if start not in graph or goal not in graph:
        raise ValueError("Unknown start or goal")

    if start not in coordinates or goal not in coordinates:
        raise ValueError("Missing coordinates")

    tie = count()

    frontier = [
        (heuristic(coordinates, start, goal),
         next(tie), 0, start)
    ]

    best_cost = {start: 0}
    parent = {start: None}

    expanded_nodes = 0

    while frontier:

        f, _, current_cost, current = heapq.heappop(frontier)

        # Ignore outdated entries
        if current_cost != best_cost[current]:
            continue

        expanded_nodes += 1

        if current == goal:
            path = reconstruct_path(parent, goal)

            return {
                "status": "success",
                "path": path,
                "total_cost": current_cost,
                "expanded_nodes": expanded_nodes
            }

        for neighbor, edge_cost in graph[current]:

            edge = frozenset((current, neighbor))

            if edge in blocked_edges:
                continue

            new_cost = current_cost + edge_cost

            if new_cost < best_cost.get(neighbor, float("inf")):

                best_cost[neighbor] = new_cost
                parent[neighbor] = current

                h = heuristic(coordinates, neighbor, goal)

                new_f = new_cost + h

                heapq.heappush(
                    frontier,
                    (new_f, next(tie), new_cost, neighbor)
                )

    return {
        "status": "no_solution",
        "path": [],
        "total_cost": None,
        "expanded_nodes": expanded_nodes
    }



if __name__ == "__main__":

    graph, coordinates, names = load_graph("data/campus_graph.json")

    print(graph)
    print(coordinates)

    start = "Gate"
    goal = "B3"

    results = {
        "BFS": bfs(graph, start, goal),
        "UCS": ucs(graph, start, goal),
        "A*": astar(graph, coordinates, start, goal)
    }

    for algorithm, result in results.items():

        print("\nAlgorithm:", algorithm)
        print("Status:", result["status"])
        print("Path:", result["path"])
        print("Total cost:", result["total_cost"])
        print("Expanded nodes:", result["expanded_nodes"])

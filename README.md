# University Intelligent Academic Planning and Decision Support System

## UIAP-DSS

**University:** Afghan International Islamic University  
**Faculty:** Computer Science  
**Department:** Artificial Intelligence  
**Course:** AI Techniques  
**Lecturer:** Assistant Professor Dr. Rohani Rohan  
**Group:** Group 1

## Project Overview

The University Intelligent Academic Planning and Decision Support System is an integrated AI application consisting of two cooperating intelligent agents and ten interconnected AI modules.

## Group 1 Responsibilities

- Goal-based intelligent agent controller
- Request validation and task identification
- Agent state management
- Dynamic module dispatch
- Multi-step workflow coordination
- Execution tracing and error handling
- System integration

## Technologies

- Python 3.11+
- JSON
- Pytest
- Git

## Installation

Create and activate a Python virtual environment, then install the required dependencies using:

`python -m pip install -r requirements.txt`

## Running the Application

`python main.py`

## Running Tests

`python -m pytest -v`

## Development Status

Phase 1: Development environment setup.

Phase 2: Project foundation and modular architecture.

The project is currently under development. Actual AI algorithms and integrated workflows will be implemented in subsequent phases.

## Group 6 Knowledge Representation

Group 6's symbolic knowledge module is implemented independently in `modules/group06_knowledge.py`. It uses `data/knowledge_facts.json` and exposes the shared `run(input_data: dict) -> dict` interface. For a working demonstration, run `python -m reports.group06_demo`. Run its tests with `python -m pytest -q tests/test_group06.py`. The schema, query syntax, integration contract, limitations, and contribution record are documented in `reports/group06_technical_report.md`.

The seven shared JSON files now contain a deterministic fictional dataset. Run `python data/generate_synthetic.py` to regenerate them and the corresponding Group 6 facts. The ten rules in `data/rules.json` are descriptive policy records for the still-unimplemented Group 7 engine.

Example payload:

```json
{"request_id":"G6-1","task":"query_knowledge","payload":{"facts":[],"query":{"predicate":"teaches","arguments":["?lecturer","AI501"]}},"context":{"dataset_version":"1.0","simulation":true}}
```

## Group 5: Automated Academic Contingency Planner

The planner responds to a disrupted class by simulating approved recovery actions.
It uses breadth-first search (BFS) for deterministic actions and AND–OR search when
an approved action has several possible outcomes. Both algorithms are implemented
in `modules/group05_planner.py` and use only the Python standard library.

### Run the demo and tests

```sh
python -m pip install -r requirements.txt
python -m reports.group05_demo
python -m reports.group05_demo --json
python -m pytest -v tests/test_group05.py
```

The example uses the current Group 7 inference engine and synthetic room and course
records. Group 4 candidate rows and the Group 10 preference order are stored in the
offline fixture `data/group05_room_closure.json`. The demo replays both possible
reservation outcomes and checks each transition and final state. A separate
cross-branch check passed real Group 4 scheduler rows to Group 5 in the same
scenario. Group 1's current controller still needs to connect the workflow, and
Group 10's module is pending.

### Request format

Call `modules.group05_planner.run(request)` using the shared request wrapper with
`task: "plan_contingency"`. The demo's `build_demo_request()` provides a complete
example with populated rule replies.

| Payload key | Format |
| --- | --- |
| `initial_state`, `goal` | Objects of flat facts with string, integer or Boolean values. The goal is a nonempty conjunction of required facts. |
| `actions` | List of objects with unique `id`, `preconditions`, `effects` and a nonempty list of canonical Group 7 `rule_queries`. For an action that reserves or moves to a scheduled option, provide its `option_id`. |
| `possible_outcomes` | Object keyed by action ID. Each entry has two or more named outcome objects whose effects override the common effects. Use `{}` for a deterministic problem. |
| `feasible_options` | Optional object keyed by local option ID. Each value is a Group 4 assignment row with course, room and slot IDs. Session number defaults to 1 when omitted. |
| `ranked_option_ids` | Optional list of known option IDs in decreasing preference order. The integration caller maps the Group 10 ranking into these IDs. |
| `rule_checks` | Object keyed by action ID. Each value is a list of shared Group 7 replies for the declared ground queries. Missing, disputed, negative or unrelated judgments disqualify the action. |

A precondition requires an exact, type-sensitive match. An effect replaces a fact
value or adds a new fact. State-dependent eligibility within the simulation belongs
in the action preconditions. The caller supplies the appropriate Group 7 checks
for each action and refreshes those checks when real-world facts change. The planner
does not contact other modules during search.

### Response and execution

- BFS returns `result.plan` in execution order. Each step includes its
  preconditions, checked rule queries, outcome, effects and resulting state.
- AND–OR returns `result.conditional_policy` with an `initial_node` ID and a
  `nodes` object. After checking a step's preconditions, observe its outcome
  and follow that outcome's `next_node` until `goal_reached` is true.
- `goal_verified` records whether the model reaches the goal. The planner
  returns `no_solution` if no approved action sequence or bounded policy can
  guarantee it. The response also reports rejected actions and search metrics.
- BFS minimizes the number of actions. AND–OR minimizes the maximum number
  of actions across modeled branches. Ranked options break ties between actions
  at the same search priority. A ranking never authorizes an ineligible action.

The planner targets small finite problems. The conditional search stores the
reachable graph and requires every outcome to make progress under the returned
policy. A retry that could fail indefinitely is therefore insufficient.
Unexpected observations require updated facts and a new planning request.

The Group 5 suite includes all five assignment cases. The full repository suite
also has pre-existing Group 6/shared dataset failures on this baseline. The
Group 5 test and demonstration output is in `reports/group05_run_log.txt`.

# UIAP-DSS — Shared Communication Contracts

**Contract Version:** 1.0 (Proposed)  
**Dataset Version:** 1.0  
**Integration Coordinator:** Group 1  
**Status:** Pending group review and approval

## 1. Purpose

This document defines the common communication interface for all ten AI modules of the University Intelligent Academic Planning and Decision Support System.

All groups must preserve the agreed public interface to ensure successful system integration.

## 2. Public Module Interface

Every module must expose:

`run(input_data: dict) -> dict`

The function must accept a standard request dictionary and return a standard response dictionary.

## 3. Request Contract

Required fields:

| Field      | Type       |
| ---------- | ---------- |
| request_id | String     |
| task       | String     |
| payload    | Dictionary |
| context    | Dictionary |

The context must include:

- dataset_version: String
- simulation: Boolean

Request identifiers must be preserved throughout module execution.

## 4. Response Contract

Required fields:

| Field       | Type                                                               |
| ----------- | ------------------------------------------------------------------ |
| request_id  | String, or null for malformed requests without a usable identifier |
| module      | String                                                             |
| status      | String                                                             |
| result      | Dictionary                                                         |
| explanation | String                                                             |
| metrics     | Dictionary                                                         |
| error       | String or null                                                     |

All seven fields must be returned.

## 5. Execution Statuses

- success: A valid result was produced.
- no_solution: The request was valid, but no feasible solution exists.
- invalid_input: Required information was missing or invalid.
- error: An unexpected execution failure occurred.

Successful responses must not contain error information. Invalid-input and execution-error responses must provide meaningful error details.

## 6. Shared Python Functions

All groups are encouraged to use the shared functions in `shared/contracts.py`:

- build_request()
- build_response()
- success_response()
- no_solution_response()
- invalid_input_response()
- error_response()

The common request and response validators are located in `shared/contract_validation.py`.

## 7. Module Tasks and Required Payloads

| Group | Task                  | Required payload fields                         |
| ----- | --------------------- | ----------------------------------------------- |
| G1    | dispatch              | Supported task request                          |
| G2    | find_route            | start, goal, algorithm, blocked_edges           |
| G3    | optimize_allocation   | assignments, preferences, seed                  |
| G4    | schedule_class        | courses, rooms, slots, fixed_assignments        |
| G5    | plan_contingency      | initial_state, goal, actions, possible_outcomes |
| G6    | query_knowledge       | facts, query                                    |
| G7    | infer_rules           | facts, rules, query                             |
| G8    | estimate_availability | room_id, evidence                               |
| G9    | predict_status        | room_id, observations, transition_model         |
| G10   | rank_options          | options, weights, hard_constraints              |

## 8. Required Module Results

- G1: Selected module, execution trace and final response.
- G2: Path, total cost and expanded-node count.
- G3: Improved assignments and objective values before and after optimisation.
- G4: Conflict-free assignments or a no-solution response.
- G5: Action plan or conditional policy.
- G6: Matching facts, entities and relationships.
- G7: Derived conclusion and proof trace.
- G8: Availability probability and model details.
- G9: Next-state probabilities.
- G10: Ranked options, utilities and explanation.

Exact nested result schemas must be agreed upon by the relevant groups before integration.

## 9. Dataset Compatibility

All modules must use the agreed, versioned university dataset and preserve common entity identifiers.

No group should independently modify shared dataset schemas or identifiers.

If the lecturer distributes an official dataset, it takes priority over the proposed synthetic dataset.

## 10. Validation Responsibilities

Group 1 maintains the common communication wrapper validation and controller-level precondition checks.

Each group is responsible for validating its own algorithm-specific inputs and producing valid algorithm-specific outputs.

Hard academic constraints must never be bypassed because of high optimisation or utility scores.

## 11. Performance Metrics

Modules should report runtime in milliseconds through the metrics dictionary where applicable.

Additional algorithm-specific measurements may include expanded nodes, iterations, objective values and search effort.

## 12. Testing Requirements

Every group must implement its five mandatory tests from the assignment.

Before submitting a pull request, run:

`python -m pytest -v`

Each module must also demonstrate compatibility with the common request and response contracts.

## 13. Mock Modules

Temporary mock implementations may be used during development. Mock outputs must be clearly identified and must not be presented as actual algorithm results during final evaluation.

## 14. Contract Changes

Any proposed change to a shared request, response, dataset or nested payload schema must be discussed with the affected groups and Group 1.

Changes must be reviewed and tested before merging into the main branch.

## 15. Approval

This document is a proposed implementation of the lecturer's shared technical specifications.

All group representatives should review their required task, payload structure, result structure and dependencies before approving the integration baseline.

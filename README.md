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

```bash
python -m pip install -r requirements.txt
```

## Running the Application

```bash
python main.py
```

## Running Tests

```bash
python -m pytest -v
```

## Development Status

The project is currently under development.

- **Phase 1:** Development environment setup.
- **Phase 2:** Project foundation and modular architecture.
- **Phase 3:** Independent development of AI modules.
- **Phase 4:** Shared communication contract integration and module coordination.

Group 4's scheduler and Group 6's knowledge representation modules have been implemented independently. The remaining project modules and fully integrated multi-module workflows are under development.

---

# Group 4 – Intelligent Academic Scheduler

## Overview

Group 4 implements the `schedule_class` task for Agent A. The shared controller dispatches scheduling requests to `modules.group04_scheduler.run`.

The request and response examples are reproducible using the offline fixture in `data/group04_demo.json`.

## CSP Formulation

- Each variable is a required session identified by `(course_id, session_number)`. Session numbering starts at 1, and each course defaults to one weekly session.
- The domain is a set of eligible `(room_id, slot_id)` pairs. Domain construction checks capacity, equipment, availability, fixed values, and room exclusions supplied by academic rules.
- Two sessions in the same slot may share neither a room nor a lecturer. Basic backtracking uses input order and tests for these conflicts as it tries values. MRV chooses the unassigned session with the smallest remaining domain.
- Forward checking removes conflicting choices from other sessions and abandons a branch as soon as a domain is empty. Each branch holds its own domains, so backtracking restores the parent's choices.
- The independent timetable validator checks session coverage, duplicates, eligibility, and room and lecturer conflicts directly from the submitted assignments.

## Request and Integration

Set `task` to `schedule_class` and include `courses`, `rooms`, `slots`, and `fixed_assignments` in `payload`. Use an empty fixed-assignment list when there are no fixed values.

Slots can be IDs or objects with a `slot_id`. A fixed record can specify a room, a slot, or both. Specify `session_number` for any fixed session of a multi-session course.

The payload accepts Group 6 course and room records and optional lecturer records. Rooms and lecturers can specify `available_slots`.

Group 7 can pass proven room exclusions as `ineligible_room_pairs` records with `course_id` and `room_id`. This field contains explicit exclusions only. Live Group 6 and Group 7 calls await those modules' implementations.

Groups 3 and 10 can consume `result.assignments`, whose rows carry `course_id`, `session_number`, `room_id`, and `slot_id`.

The response uses `no_solution` for valid requests with no feasible timetable and `invalid_input` for malformed scheduling data.

## Demonstration and Results

Run from the repository root:

```bash
python group04_demo.py
python -m unittest discover -s tests -p test_group04.py -v
```

The demonstration loads the same sample request into both algorithms, validates the results, and prints their assignments and metrics.

In the sample, AI503 is fixed to R101 at MON_09 and AI502 needs the computer lab for two sessions. AI501 shares AI502's lecturer and is assigned R101 at MON_11.

| Solver | Valid sessions | Values attempted | Backtracks | Values pruned | Example runtime |
|---|---:|---:|---:|---:|---:|
| Basic backtracking | 4 | 15 | 4 | 0 | 0.116 ms |
| MRV and forward checking | 4 | 6 | 2 | 5 | 0.065 ms |

A value attempt is one candidate considered by search. Backtracks count candidate branches abandoned after propagation or deeper search.

The enhanced solver tried 60% fewer values on this fixture. Runtime is a single illustrative measurement and varies by machine and run.

The eight Group 4 tests cover all five assignment cases plus domain restoration, eligibility and availability, and malformed fixed-session input.

## Sample Academic Week

The fictional computing department in `data/group04_academic_week.json` has 13 course and lab entries, 20 sessions, eight lecturers, six rooms, and ten slots from Saturday through Wednesday.

Slot IDs include the day and start time, so `MON_1030` means Monday at 10:30 a.m.

Run:

```bash
python group04_demo.py data/group04_academic_week.json
```

| Example | What the scheduler checks |
|---|---|
| Introduction to Computer Science | Its 61 students fit only in the 72-seat Main Lecture Hall. Its first session is fixed to Saturday at 9 a.m. |
| AI Techniques and its lab | They share a lecturer and must run at different times. The lab needs computers with Python, and a department rule excludes the Main Lecture Hall from the lecture's room choices. |
| Machine Learning (AI510) | Two lectures for 40 students and one hands-on lab for 28 students using Python and scikit-learn. |
| Deep Learning (AI520) | Two lectures for 32 students and one hands-on lab for 22 students using Python, PyTorch, and GPUs. Machine Learning and Deep Learning share an AI curriculum, so their lectures and labs cannot overlap. |
| Database Systems Lab and Computer Networks Lab | The database lab needs PostgreSQL. The networking lab needs networking kits. Each must use a room with the appropriate equipment at an available time. |
| Capstone Proposal Seminar | It is fixed to Wednesday at 10:30 a.m. and needs a room with video conferencing. |

Both solvers produced valid schedules for all 20 sessions. Basic backtracking considered 50 candidate values, while MRV with forward checking considered 20.

The two valid timetables can assign a session to different rooms or times when multiple choices satisfy the constraints.

## Real University Benchmark

`data/group04_udine_comp01.json` uses historical University of Udine records from ITC-2007 instance `comp01` (`Fis0506-1`).

It contains:

- 24 courses
- 118 lecture sessions
- 20 lecturers
- 6 rooms
- 30 periods

The published IDs are anonymized. For example, `c0001` has 130 students and six sessions, so it needs the 200-seat room `rB`.

`D1_P1` means day 1, period 1.

Run:

```bash
python group04_demo.py data/group04_udine_comp01.json --algorithm mrv_forward_checking
```

The solver produced a validated schedule for all 118 sessions.

The JSON maps published unavailability to course `available_slots`, curriculum membership to `curriculum_ids`, and the extended instance's room exclusions to `ineligible_room_pairs`.

Courses that share a curriculum cannot run simultaneously.

Six courses were omitted to produce a runnable example under Group 4's strict room-capacity rule. The benchmark treats capacity as a soft objective. This adaptation uses Group 4 feasibility checks and omits benchmark scoring fields.

Adapted from the [University of Udine IOLab benchmark repository](https://github.com/iolab-uniud/cb-ctt), © 2026 Sara Ceschia, Francesca Da Ros, Luca Di Gaspero, and Andrea Schaerf, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

See the [original competition description](https://www.eeeecs.qub.ac.uk/itc2007/curriculmcourse/course_curriculm_index.htm).

---

# Group 6 – Knowledge Representation

## Overview

Group 6's symbolic knowledge module is implemented independently in `modules/group06_knowledge.py`.

It uses `data/knowledge_facts.json` and exposes the shared `run(input_data: dict) -> dict` interface.

## Demonstration

For a working demonstration, run:

```bash
python -m reports.group06_demo
```

Run its tests with:

```bash
python -m pytest -q tests/test_group06.py
```

The schema, query syntax, integration contract, limitations, and contribution record are documented in:

`reports/group06_technical_report.md`

## Dataset and Knowledge Base

The seven shared JSON files now contain a deterministic fictional dataset.

Run the following command to regenerate them and the corresponding Group 6 facts:

```bash
python data/generate_synthetic.py
```

The ten rules in `data/rules.json` are descriptive policy records for the still-unimplemented Group 7 engine.

## Example Payload

```json
{
  "request_id": "G6-1",
  "task": "query_knowledge",
  "payload": {
    "facts": [],
    "query": {
      "predicate": "teaches",
      "arguments": ["?lecturer", "AI501"]
    }
  },
  "context": {
    "dataset_version": "1.0",
    "simulation": true
  }
}
```

---

## Future Development

The remaining AI modules, integration between intelligent agents, and multi-step academic planning workflows will be developed in subsequent phases.

The project aims to provide an integrated intelligent decision-support system for university academic planning and management.
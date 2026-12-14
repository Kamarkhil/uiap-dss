
# Group 3 - Intelligent Resource Allocation Optimizer

## University Intelligent Academic Planning and Decision Support System (UIAP-DSS)

- **University:** Afghan International Islamic University (AIIU)
- **Program:** Master of Science in Artificial Intelligence
- **Course:** AI Techniques
- **Lecturer:** Assistant Professor Dr. Rohani Rohan
- **Group:** Group 3
- **Project Year:** 2026

---

## 1. Project Overview

The Intelligent Resource Allocation Optimizer is a component
of the University Intelligent Academic Planning and Decision
Support System (UIAP-DSS).

The module applies Artificial Intelligence search and
optimization techniques to improve academic resource
allocation while preserving timetable feasibility.

It receives a feasible academic timetable, evaluates its
resource allocation quality, generates feasible neighboring
solutions, and applies optimization algorithms to minimize
a weighted objective function.

The implemented algorithms are:

- Hill Climbing (HC)
- Simulated Annealing (SA)
- Comparative optimization and best-solution selection

The module is designed to integrate with the Group 4
constraint-based timetable scheduling module through
the shared UIAP-DSS request and response contracts.

---

## 2. Project Objectives

The main objectives are:

1. Improve classroom capacity utilization.
2. Minimize academic scheduling preference violations.
3. Minimize unnecessary lecturer movement between buildings.
4. Preserve all applicable hard scheduling constraints.
5. Implement Hill Climbing and Simulated Annealing.
6. Compare algorithm performance across random seeds.
7. Identify effective Simulated Annealing parameters.
8. Ensure reproducible experimental evaluation.
9. Support integration with other UIAP-DSS modules.
10. Provide a validated and documented optimization solution.

---

## 3. System Architecture

```mermaid
flowchart TD
    A[Group 4 Feasible Timetable] --> B[Group 3 Optimizer]
    C[Shared Academic Dataset] --> B
    D[Academic Preferences] --> B
    B --> E[Input Validation]
    E --> F[Hard Constraint Validation]
    F --> G[Objective Function]
    G --> H[Feasible Neighbor Generation]
    H --> I[Hill Climbing]
    H --> J[Simulated Annealing]
    I --> K[Algorithm Comparison]
    J --> K
    K --> L[Best Feasible Solution]
    L --> M[Final Validation]
    M --> N[Standardized API Response]
    N --> O[UIAP-DSS Controller]
```

The Group 3 experiment sends the shared week through the controller to
Group 4. It passes the resulting assignments directly to the Group 3
optimizer and checks both timetables with both groups' validators.

---

## 4. Repository Structure

```text
uiap-dss/
|
|-- modules/
|   |-- group03_optimizer.py
|
|-- shared/
|   |-- loader.py
|   |-- validation.py
|   |-- contracts.py
|   |-- contract_validation.py
|
|-- data/
|   |-- rooms.json
|   |-- courses.json
|   |-- lecturers.json
|   |-- timeslots.json
|   |-- campus_graph.json
|   |-- requests.json
|   |-- observations.json
|   |-- rules.json
|   |-- metadata.json
|
|-- scripts/
|   |-- group03_experiment.py
|   |-- group03_export_results.py
|   |-- group03_visualize_results.py
|
|-- tests/
|   |-- test_group03.py
|
|-- results/
|   |-- group03/
|       |-- baseline_results.csv
|       |-- hill_climbing_convergence.csv
|       |-- sa_convergence.csv
|       |-- multiple_seed_results.csv
|       |-- sa_parameter_tuning.csv
|       |-- tuned_sa_results.csv
|       |-- statistical_summary.csv
|       |-- regression_test_results.txt
|       |-- figures/
|
|-- docs/
|   |-- GROUP03_README.md
|
|-- main.py
|-- requirements.txt
|-- README.md
```

Only files relevant to Group 3 are shown.

---

## 5. Academic Dataset

The optimizer uses the shared UIAP-DSS academic dataset.

| Dataset component | Quantity |
|---|---:|
| Academic courses | 15 |
| Rooms and laboratories | 12 |
| Available rooms | 11 |
| Lecturers | 10 |
| Academic timeslots | 8 |
| Required academic sessions | 20 |
| Teaching buildings | 3 |
| Shared JSON files | 9 |

The dataset contains information about classroom capacities,
required equipment, lecturer availability, academic sessions,
campus distances, scheduling requests, and institutional
constraints.

---

## 6. Constraint Handling

### 6.1 Hard Constraints

Hard constraints must remain satisfied throughout
the optimization process.

| Rule | Constraint |
|---|---|
| RULE001 | Room capacity must satisfy course enrollment |
| RULE002 | Required classroom equipment must be available |
| RULE003 | A room cannot host conflicting sessions |
| RULE004 | A lecturer cannot teach conflicting sessions |
| RULE005 | The assigned room must be available |
| RULE006 | The lecturer must be available |
| RULE007 | Applicable accessibility requirements must be satisfied |
| RULE008 | Fixed assignments must remain unchanged |

Invalid neighboring solutions are rejected.

The optimizer preserves assignment identities and
does not modify the original input timetable.

The implemented room reassignment and room swap
operators preserve existing timeslots.

### 6.2 Soft Constraints

Soft constraints represent optimization preferences.

- Classroom capacity utilization
- Preferred academic timeslots
- Preferred teaching buildings
- Lecturer movement between buildings

Soft constraint violations contribute to the objective cost.

---

## 7. Mathematical Objective Function

The optimizer minimizes a weighted combination of
three normalized cost components.

$$
J(S) = w_c C_c(S) + w_p C_p(S) + w_m C_m(S)
$$

Where:

- $S$ represents an academic timetable.
- $C_c$ represents classroom capacity cost.
- $C_p$ represents academic preference cost.
- $C_m$ represents lecturer movement cost.

The selected weights are:

| Cost component | Weight |
|---|---:|
| Capacity cost | 0.50 |
| Preference cost | 0.30 |
| Movement cost | 0.20 |
| Total | 1.00 |

Therefore:

$$
J(S) = 0.5C_c(S) + 0.3C_p(S) + 0.2C_m(S)
$$

A lower objective cost represents a better solution.

### 7.1 Capacity Cost

Capacity cost measures the average proportion of
unused classroom seats.

$$
C_c(S)=\frac{1}{N}\sum_{i=1}^{N}
\frac{R_i-E_i}{R_i}
$$

Where:

- $N$ is the number of assigned sessions.
- $R_i$ is the capacity of the assigned room.
- $E_i$ is the enrollment of the assigned course.

The formula is evaluated for feasible assignments.

### 7.2 Preference Cost

Preference cost measures the proportion of applicable
academic preferences that are violated.

$$
C_p(S)=\frac{V}{P}
$$

Where:

- $V$ is the number of violated preference checks.
- $P$ is the total number of applicable preference checks.

When no preference checks apply, the preference cost is zero.

### 7.3 Movement Cost

Movement cost measures normalized lecturer travel distance
between consecutive teaching sessions on the same day.

$$
C_m(S)=\frac{\sum_{i=1}^{K}d_i}{K D_{\max}}
$$

Where:

- $K$ is the number of applicable session transitions.
- $d_i$ is the shortest travel distance for transition $i$.
- $D_{\max}$ is the maximum distance used for normalization.

Shortest campus distances are calculated using
Dijkstra's shortest path algorithm.

When no applicable transitions exist, movement cost is zero.

### 7.4 Room Capacity Utilization

$$
U(S)=(1-C_c(S))\times100
$$

This metric represents mean per-session seat utilization,
not overall campus occupancy.

### 7.5 Optimization Improvement

$$
I=\frac{J_{\text{initial}}-J_{\text{final}}}
{J_{\text{initial}}}\times100
$$

The improvement percentage is defined as zero when
the initial objective cost is zero.

---

## 8. Neighborhood Generation

Two neighborhood operators are implemented.

### 8.1 Room Reassignment

A session is assigned to another available classroom
while preserving its course identity and timeslot.

The resulting timetable is validated against
all applicable hard constraints.

### 8.2 Room Swap

The assigned rooms of two non-fixed sessions
are exchanged.

The resulting timetable is accepted as a candidate
only when it remains feasible.

Duplicate neighboring solutions are removed.

---

## 9. Hill Climbing Algorithm

Hill Climbing is a local search optimization algorithm.

The implemented version evaluates feasible neighboring
solutions and selects a neighbor with the lowest cost.

### Algorithm Workflow

1. Receive a feasible initial timetable.
2. Calculate the initial objective cost.
3. Generate feasible neighboring solutions.
4. Evaluate candidate objective costs.
5. Select the best improving neighbor.
6. Repeat until no improvement is available
   or the iteration limit is reached.
7. Return the best feasible timetable.

### Pseudocode

```text
current = initial_solution

repeat:
    neighbors = generate_feasible_neighbors(current)

    if neighbors is empty:
        stop

    candidate = lowest_cost_neighbor(neighbors)

    if cost(candidate) >= cost(current):
        stop

    current = candidate

until iteration_limit

return current
```

### Advantages

- Fast execution
- Simple implementation
- Consistent performance in the tested experiments
- Effective local optimization

### Limitation

Hill Climbing can terminate at a local optimum.

---

## 10. Simulated Annealing Algorithm

Simulated Annealing is a probabilistic optimization
algorithm that can accept temporarily worse solutions
to explore additional regions of the search space.

### 10.1 Acceptance Probability

For a candidate solution:

$$
\Delta J=J_{\text{candidate}}-J_{\text{current}}
$$

The acceptance probability is:

$$
P=
\begin{cases}
1, & \Delta J\leq0 \\
e^{-\Delta J/T}, & \Delta J>0
\end{cases}
$$

Where $T$ represents the current temperature.

Worse solutions are rejected when the temperature
is zero or negative.

### 10.2 Cooling Schedule

The implemented exponential cooling schedule is:

$$
T(t)=T_0e^{-\lambda t}
$$

The temperature becomes zero at the configured
iteration limit.

### 10.3 Selected Parameters

| Parameter | Value |
|---|---:|
| Initial temperature | 0.05 |
| Cooling rate | 0.005 |
| Maximum iterations | 1000 |
| Default random seed | 42 |

These parameters were selected through experimental
comparison of five configurations.

### 10.4 Pseudocode

```text
current = initial_solution
best = current

for each iteration:

    temperature = cooling_schedule(iteration)

    neighbors = generate_feasible_neighbors(current)

    if neighbors is empty:
        stop

    candidate = random_neighbor(neighbors)

    delta = cost(candidate) - cost(current)

    if delta <= 0:
        current = candidate

    else if random() < acceptance_probability:
        current = candidate

    if cost(current) < cost(best):
        best = current

return best
```

The algorithm tracks the best solution encountered
during the search instead of returning only
the final visited solution.

---

## 11. Comparative Optimization

The comparative optimization function executes
both Hill Climbing and Simulated Annealing
using independent copies of the initial timetable.

The final solution is selected according to:

1. Lowest objective cost.
2. Lower execution time when objective costs are equal.

Both algorithms must preserve timetable feasibility.

The runtime-based tie-break can vary between executions
because execution time depends on the computing environment.

---

## 12. Installation and Requirements

### 12.1 Requirements

- Python 3
- Git
- pytest for testing
- Matplotlib for performance visualization

The project was tested using:

| Software | Version |
|---|---|
| Python | 3.13.0 |
| pytest | 9.2.0 |
| Matplotlib | 3.11.2 |

### 12.2 Clone the Repository

```powershell
git clone https://github.com/Basit-sta/uiap-dss.git
cd uiap-dss
```

The Group 3 development branch must be available
before switching to it in a newly cloned repository.

```powershell
git switch group03-optimizer
```

### 12.3 Install Dependencies

```powershell
py -m pip install -r requirements.txt
py -m pip install pytest matplotlib
```

On systems without the Windows Python launcher,
replace `py` with `python` or `python3`.

---

## 13. Execution Instructions

Execute the following commands from the repository root.

### 13.1 Schedule and optimize the shared week

```powershell
py -m scripts.group03_experiment
```

The table shows each session's original and optimized room. To inspect
the complete Group 3 request and response, run the JSON version.

```powershell
py -m scripts.group03_experiment --json
```

### 13.2 Export Recorded Experimental Results

```powershell
py -m scripts.group03_export_results
```

This script exports previously recorded experimental
measurements into seven CSV files and one text summary.

It does not rerun all optimization experiments.

### 13.3 Generate Performance Figures

```powershell
py -m scripts.group03_visualize_results
```

The generated figures are saved in:

```text
results/group03/figures/
```

All eight figures are exported as PNG images
at approximately 300 DPI.

---

## 14. Programmatic Usage

The following example generates a feasible timetable
using the shared dataset and compares both algorithms.

```python
from shared.loader import load_environment

from scripts.group03_experiment import generate_feasible_timetable, optimize_timetable

environment = load_environment()
assignments = generate_feasible_timetable(environment)
request, response = optimize_timetable(environment, assignments, seed=42)
result = response["result"]

print("Best algorithm:", result["best_algorithm"])
print("Initial cost:", result["initial_cost"])
print("Final cost:", result["final_cost"])
print("Improvement:", result["improvement_percentage"])
```

---

## 15. Shared API Integration

The optimizer provides a standardized entry point:

```python
run(input_data: dict) -> dict
```

The module uses the shared UIAP-DSS request
and response contracts.

### 15.1 Request Example

```python
from shared.contracts import build_request
from modules.group03_optimizer import run

request = build_request(
    task="optimize_allocation",
    payload={
        "assignments": [
            {
                "course_id": "AI501",
                "session_number": 1,
                "room_id": "R101",
                "slot_id": "MON_09"
            },
            {
                "course_id": "AI501",
                "session_number": 2,
                "room_id": "R201",
                "slot_id": "MON_11"
            }
        ],
        "preferences": {
            "preferred_buildings": {
                "AI501": ["B1"]
            }
        },
        "seed": 42
    }
)

response = run(request)

print(response)
```

This example demonstrates the request structure
using a small feasible set of assignments.

It is not a complete university timetable.

### 15.2 Response Structure

The standardized response contains:

| Field | Description |
|---|---|
| request_id | Original request identifier |
| module | Responding module name |
| status | Execution status |
| result | Optimization results |
| explanation | Human-readable explanation |
| metrics | Algorithm performance measurements |
| error | Error information, when applicable |

Successful optimization results include:

- Optimized assignments
- Best algorithm
- Initial objective cost
- Final objective cost
- Cost reduction
- Improvement percentage

Performance metrics include execution time,
random seed, iteration counts, and algorithm-specific
optimization statistics.

### 15.3 Group 4 Integration Status

The script uses the shared courses, lecturers, rooms and timeslots.
It builds a `schedule_class` request with the standard version and
simulation context. Group 4 uses MRV and forward checking. An infeasible
schedule stops the experiment before optimization.

Group 3 groups preferred slots by course and keeps each session's
timeslot. It changes only room assignments. The experiment checks session
coverage, Group 4 constraints and Group 3 feasibility before reporting
a result. The shared week has no fixed assignments. The Udine benchmark
uses different identifiers and cannot be passed to this shared-data workflow.

With dataset 1.0 and seed 42, all 20 sessions across 15 courses passed
both validators. Simulated annealing reduced the objective from 0.475806
to 0.238333 (49.91%). This run uses the shared slot preferences only.

---

## 16. Testing and Validation

### 16.1 Group 3 Unit Tests

```powershell
py -m pytest tests/test_group03.py -v
```

### 16.2 Full Repository Regression Tests

```powershell
py -m pytest -v
```

If Windows temporary-directory permission problems occur,
use the following alternative:

```powershell
py -m pytest -v --basetemp "$env:TEMP\uiap-dss-pytest-$([guid]::NewGuid())"
```

### 16.3 Mandatory Test Scenarios

| Test | Description | Status |
|---|---|---|
| T1 | Optimization improves or preserves objective cost | PASS |
| T2 | Already optimal solution remains valid | PASS |
| T3 | Invalid neighboring assignments are rejected | PASS |
| T4 | Fixed random seed supports reproducibility | PASS |
| T5 | Group 4 scheduler to Group 3 optimizer | PASS |

Additional tests cover invalid input, infeasible
assignments, fixed assignments, algorithm comparison, full-week session
coverage and a Group 4 no-solution case.

### 16.4 Historical regression results

The figures below and the experiments in sections 17 to 22 predate the
scheduler integration. They used the temporary generator and synthetic
building preferences from commit `01b4a80`. The Group 3 suite now has
14 passing tests.

| Test category | Passed |
|---|---:|
| Shared contract tests | 33 |
| Dataset validation tests | 16 |
| Group 1 tests | 1 |
| Group 3 tests | 12 |
| Total | 62 |

**Regression testing status: PASS**

- Passed: 62
- Failed: 0
- Recorded execution time: 2.60 seconds

---

## 17. Experimental Methodology

The experimental evaluation used the same feasible
initial timetable for all algorithm comparisons.

### Experimental Configuration

| Parameter | Value |
|---|---|
| Initial timetable seed | 42 |
| Algorithm seeds | 42, 123, 2026, 100, 200 |
| Runs per algorithm configuration | 5 |
| Compared configurations | 3 |
| Multiple-seed experimental runs | 15 |
| Parameter tuning configurations | 5 |

The compared approaches were:

- Hill Climbing
- Original Simulated Annealing
- Tuned Simulated Annealing

Performance was evaluated using:

- Objective cost
- Optimization improvement
- Execution time
- Room capacity utilization
- Solution variability
- Timetable feasibility

---

## 18. Baseline Experimental Results

| Metric | Value |
|---|---:|
| Initial objective cost | 0.161062 |
| Capacity cost | 0.202123 |
| Preference cost | 0.200000 |
| Movement cost | 0.000000 |
| Room capacity utilization | 79.79% |
| Hard constraint violations | 0 |
| Session coverage errors | 0 |

The initial timetable satisfied the applicable
hard constraints and complete session coverage checks.

---

## 19. Comparative Experimental Results

| Metric | Hill Climbing | Original SA | Tuned SA |
|---|---:|---:|---:|
| Experimental runs | 5 | 5 | 5 |
| Mean final cost | 0.090933 | 0.131685 | 0.087397 |
| Best final cost | 0.090933 | 0.126022 | 0.074623 |
| Worst final cost | 0.090933 | 0.136528 | 0.096141 |
| Sample standard deviation | 0.000000 | 0.004213 | 0.008774 |
| Mean improvement | 43.54% | 18.24% | 45.74% |
| Mean runtime (seconds) | 0.588 | 42.775 | 46.813 |
| Mean room utilization | 89.31% | 86.56% | 89.42% |
| Mean iterations | 11 | 1000 | 1000 |
| Valid runs | 5/5 | 5/5 | 5/5 |

### Major Findings

- Tuned SA achieved the lowest mean objective cost.
- Tuned SA reduced mean objective cost by 33.63%
  compared with Original SA.
- Tuned SA achieved a 3.89% lower mean cost
  than Hill Climbing.
- Hill Climbing was approximately 79.6 times faster
  than Tuned SA in the recorded experiments.
- Tuned SA outperformed Hill Climbing in three
  of the five tested seeds.
- The best individual objective cost was 0.074623.
- The maximum observed improvement was 53.67%.
- Mean room utilization increased from 79.79%
  to 89.42% using Tuned SA.
- All 15 multiple-seed experimental runs passed
  feasibility validation.

---

## 20. Simulated Annealing Parameter Tuning

| Configuration | Temperature | Cooling rate | Final cost | Improvement |
|---|---:|---:|---:|---:|
| SA-01 | 1.000 | 0.005 | 0.129018 | 19.90% |
| SA-02 | 0.100 | 0.005 | 0.111736 | 30.63% |
| SA-03 | 0.050 | 0.005 | 0.083790 | 47.98% |
| SA-04 | 0.010 | 0.005 | 0.090933 | 43.54% |
| SA-05 | 0.010 | 0.010 | 0.090933 | 43.54% |

SA-03 achieved the lowest objective cost among
the five tested configurations.

The selected temperature of 0.05 was subsequently
implemented as the default SA temperature.

All five parameter tuning experiments passed
feasibility validation.

---

## 21. Performance Visualization

### Figure 1 - Objective Cost Comparison

![Objective Cost Comparison](../results/group03/figures/objective_cost_comparison.png)

### Figure 2 - Optimization Improvement

![Optimization Improvement](../results/group03/figures/optimization_improvement.png)

### Figure 3 - Runtime Comparison

![Runtime Comparison](../results/group03/figures/runtime_comparison.png)

### Figure 4 - Room Capacity Utilization

![Room Utilization](../results/group03/figures/room_utilization.png)

### Figure 5 - Simulated Annealing Parameter Tuning

![Parameter Tuning](../results/group03/figures/parameter_tuning.png)

### Figure 6 - Multiple-Seed Comparison

![Multiple Seed Comparison](../results/group03/figures/multiple_seed_comparison.png)

### Figure 7 - Algorithm Convergence

![Algorithm Convergence](../results/group03/figures/algorithm_convergence.png)

The convergence figure compares Hill Climbing history
indices with sampled Original SA iterations using
separate horizontal axes.

### Figure 8 - Objective Cost Distribution

![Cost Distribution](../results/group03/figures/cost_distribution.png)

---

## 22. Experimental Results and Validation Artifacts

The experimental results are available in:

[Group 3 Results](../results/group03/)

| File | Records |
|---|---:|
| baseline_results.csv | 1 |
| hill_climbing_convergence.csv | 11 |
| sa_convergence.csv | 11 |
| multiple_seed_results.csv | 10 |
| sa_parameter_tuning.csv | 5 |
| tuned_sa_results.csv | 5 |
| statistical_summary.csv | 3 |
| Total CSV records | 46 |

### Validation Summary

| Validation activity | Result |
|---|---|
| Repository regression tests | 62/62 PASS |
| CSV structural verification | 7/7 PASS |
| Statistical validation checks | 55/55 PASS |
| Performance figure generation | 8/8 PASS |
| Technical image verification | 8/8 PASS |
| Visual quality review | PASS |

The regression test text file is a recorded summary,
not the original complete terminal log.

---

## 23. Research Limitations

The following limitations should be considered
when interpreting the experimental findings:

1. Experiments used one shared academic dataset.
2. All algorithm comparisons used one initial timetable.
3. Only five random seeds were evaluated per configuration.
4. Some academic preferences were synthetically defined.
5. The initial movement cost was zero.
6. Movement cost reduction could not be demonstrated.
7. Tuned SA convergence history was not exported.
8. Selected SA parameters are not guaranteed to be
   globally optimal.
9. Execution time depends on hardware and software.
10. The integration run covers only the shared university dataset.
11. Individual room utilization measurements for
    Hill Climbing and Original SA were not included
    in the multiple-seed CSV export.
12. Statistical consistency does not establish
    generalization to other academic datasets.

---

## 24. Future Improvements

Potential future improvements include:

- Evaluation using larger academic datasets.
- Evaluation using multiple initial timetables.
- Collection of real institutional preferences.
- Adaptive Simulated Annealing cooling schedules.
- Additional neighborhood operators.
- Improved computational efficiency.
- Cached campus shortest-path calculations.
- Stronger input and preference validation.
- Deterministic algorithm comparison tie-breaking.
- Test additional Group 4 datasets with matching optimizer environments.
- Additional experimental reproducibility scripts.
- Interactive academic planning dashboards.

---

## 25. Conclusion

The Group 3 Intelligent Resource Allocation Optimizer
demonstrates the application of Artificial Intelligence
local search algorithms to academic resource allocation.

Hill Climbing provides fast and consistent optimization,
while Tuned Simulated Annealing achieves better average
solution quality in the recorded experiments.

The comparative optimization approach combines the
advantages of both algorithms by selecting the best
feasible solution according to the weighted objective
function.

The experimental evaluation achieved a maximum observed
objective cost improvement of 53.67%, with all evaluated
multiple-seed solutions satisfying feasibility checks.

The successful regression testing, statistical validation,
and performance visualization provide evidence of the
module's functionality under the tested conditions.

---

## 26. Group Members

| No. | Group member |
|---:|---|
| 1 | Abdul Basit |
| 2 | Ahmadullah |
| 3 | Anwar |

### Team Contributions

Group 3 project activities include:

- Academic dataset analysis
- Constraint analysis
- Mathematical objective function design
- Neighborhood generation
- Hill Climbing implementation
- Simulated Annealing implementation
- Experimental evaluation
- Software testing
- Statistical analysis
- Performance visualization
- Technical documentation
- System integration

Individual contribution assignments should be
confirmed by the group members before final submission.

---

## 27. References

1. Russell, S. J., & Norvig, P. (2021).
   Artificial Intelligence: A Modern Approach
   (4th ed.). Pearson.

2. Kirkpatrick, S., Gelatt, C. D., & Vecchi, M. P. (1983).
   Optimization by simulated annealing.
   Science, 220(4598), 671-680.
   https://doi.org/10.1126/science.220.4598.671

3. AIMA Python.
   Artificial Intelligence: A Modern Approach
   Python implementations.
   https://github.com/aimacode/aima-python

4. Python Software Foundation.
   Python Documentation.
   https://docs.python.org/3/

5. Matplotlib Development Team.
   Matplotlib Documentation.
   https://matplotlib.org/stable/

6. pytest Development Team.
   pytest Documentation.
   https://docs.pytest.org/

The AIMA Python local search implementations were used
as conceptual references for the Group 3 optimizer.

The algorithms were adapted to support minimization,
academic constraints, feasible neighborhood generation,
best-solution tracking, and shared UIAP-DSS contracts.

---

## 28. Project Status

| Component | Status |
|---|---|
| Optimizer implementation | Completed |
| Hill Climbing | Completed |
| Simulated Annealing | Completed |
| Parameter tuning | Completed |
| Unit testing | Completed |
| Regression testing | Completed |
| Experimental evaluation | Completed |
| CSV export | Completed |
| Statistical validation | Completed |
| Performance visualization | Completed |
| README documentation | Under review |
| Final technical report | Pending |
| Group 4 integration | Verified on the shared week |
| Final GitHub submission | Pending |

---

**Developed by Group 3**

**AI Techniques - Master of Science in Artificial Intelligence**

**Afghan International Islamic University (AIIU), 2026**

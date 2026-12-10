
"""
Group 3 - Experimental Results Export
Resource Allocation Optimizer
University Intelligent Academic Planning
and Decision Support System (UIAP-DSS).

Exports previously recorded experimental results
for documentation, visualization, and analysis.

Values are preserved at the precision reported
in the original experimental terminal outputs.
"""

import csv
from pathlib import Path


# ==========================================================
# OUTPUT DIRECTORY
# ==========================================================

ROOT_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT_DIR / "results" / "group03"


def export_csv(filename, headers, rows):
    """Export experimental records to a CSV file."""

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    file_path = RESULTS_DIR / filename

    with file_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(rows)

    print(f"[PASS] {filename}: {len(rows)} records")

    return len(rows)


# ==========================================================
# 1. BASELINE RESULTS
# ==========================================================

def export_baseline():

    headers = [
        "seed",
        "courses",
        "rooms",
        "lecturers",
        "timeslots",
        "sessions",
        "capacity_cost",
        "preference_cost",
        "movement_cost",
        "objective_cost",
        "room_utilization_pct",
        "hard_constraint_violations",
        "session_coverage_errors",
        "validation"
    ]

    rows = [
        [
            42, 15, 12, 10, 8, 20,
            0.202123,
            0.200000,
            0.000000,
            0.161062,
            79.79,
            0, 0, "PASS"
        ]
    ]

    return export_csv(
        "baseline_results.csv",
        headers,
        rows
    )


# ==========================================================
# 2. HILL CLIMBING CONVERGENCE
# ==========================================================

def export_hill_climbing_convergence():

    headers = [
        "history_index",
        "objective_cost",
        "seed"
    ]

    costs = [
        0.161062,
        0.148562,
        0.136687,
        0.125020,
        0.117877,
        0.112044,
        0.106488,
        0.101766,
        0.095516,
        0.091349,
        0.090933
    ]

    rows = [
        [index, cost, 42]
        for index, cost in enumerate(costs)
    ]

    return export_csv(
        "hill_climbing_convergence.csv",
        headers,
        rows
    )


# ==========================================================
# 3. ORIGINAL SIMULATED ANNEALING CONVERGENCE
# ==========================================================

def export_sa_convergence():

    headers = [
        "iteration",
        "best_objective_cost",
        "seed",
        "initial_temperature",
        "cooling_rate"
    ]

    rows = [
        [0,    0.161062, 42, 1.0, 0.005],
        [100,  0.161062, 42, 1.0, 0.005],
        [200,  0.161062, 42, 1.0, 0.005],
        [300,  0.161062, 42, 1.0, 0.005],
        [400,  0.161062, 42, 1.0, 0.005],
        [500,  0.161062, 42, 1.0, 0.005],
        [600,  0.161062, 42, 1.0, 0.005],
        [700,  0.161062, 42, 1.0, 0.005],
        [800,  0.129018, 42, 1.0, 0.005],
        [900,  0.129018, 42, 1.0, 0.005],
        [1000, 0.129018, 42, 1.0, 0.005]
    ]

    return export_csv(
        "sa_convergence.csv",
        headers,
        rows
    )


# ==========================================================
# 4. ORIGINAL MULTIPLE-SEED EXPERIMENTS
# ==========================================================

def export_multiple_seed_results():

    headers = [
        "algorithm",
        "seed",
        "initial_cost",
        "final_cost",
        "improvement_pct",
        "runtime_ms",
        "iterations",
        "validation"
    ]

    rows = [

        # Hill Climbing

        ["Hill Climbing", 42,
         0.161062, 0.090933, 43.54,
         567.312, 11, "PASS"],

        ["Hill Climbing", 123,
         0.161062, 0.090933, 43.54,
         599.605, 11, "PASS"],

        ["Hill Climbing", 2026,
         0.161062, 0.090933, 43.54,
         583.481, 11, "PASS"],

        ["Hill Climbing", 100,
         0.161062, 0.090933, 43.54,
         601.451, 11, "PASS"],

        ["Hill Climbing", 200,
         0.161062, 0.090933, 43.54,
         587.489, 11, "PASS"],

        # Original Simulated Annealing

        ["Original SA", 42,
         0.161062, 0.129018, 19.90,
         41779.684, 1000, "PASS"],

        ["Original SA", 123,
         0.161062, 0.126022, 21.76,
         42971.902, 1000, "PASS"],

        ["Original SA", 2026,
         0.161062, 0.134494, 16.50,
         45366.646, 1000, "PASS"],

        ["Original SA", 100,
         0.161062, 0.132361, 17.82,
         42073.661, 1000, "PASS"],

        ["Original SA", 200,
         0.161062, 0.136528, 15.23,
         41683.113, 1000, "PASS"]
    ]

    return export_csv(
        "multiple_seed_results.csv",
        headers,
        rows
    )


# ==========================================================
# 5. SIMULATED ANNEALING PARAMETER TUNING
# ==========================================================

def export_parameter_tuning():

    headers = [
        "configuration",
        "seed",
        "initial_temperature",
        "cooling_rate",
        "max_iterations",
        "initial_cost",
        "final_cost",
        "improvement_pct",
        "runtime_ms",
        "acceptance_rate_pct",
        "room_utilization_pct",
        "accepted_worse_moves",
        "validation"
    ]

    rows = [

        ["SA-01", 42, 1.000, 0.005, 1000,
         0.161062, 0.129018, 19.90,
         43218.917, 82.30, 86.20, 361, "PASS"],

        ["SA-02", 42, 0.100, 0.005, 1000,
         0.161062, 0.111736, 30.63,
         47985.964, 50.00, 88.15, 198, "PASS"],

        ["SA-03", 42, 0.050, 0.005, 1000,
         0.161062, 0.083790, 47.98,
         52204.964, 32.90, 90.74, 137, "PASS"],

        ["SA-04", 42, 0.010, 0.005, 1000,
         0.161062, 0.090933, 43.54,
         64508.557, 14.30, 89.31, 47, "PASS"],

        ["SA-05", 42, 0.010, 0.010, 1000,
         0.161062, 0.090933, 43.54,
         55031.128, 10.10, 89.31, 29, "PASS"]
    ]

    return export_csv(
        "sa_parameter_tuning.csv",
        headers,
        rows
    )


# ==========================================================
# 6. TUNED SIMULATED ANNEALING RESULTS
# ==========================================================

def export_tuned_sa_results():

    headers = [
        "seed",
        "initial_temperature",
        "cooling_rate",
        "max_iterations",
        "initial_cost",
        "final_cost",
        "improvement_pct",
        "capacity_cost",
        "preference_cost",
        "movement_cost",
        "runtime_ms",
        "room_utilization_pct",
        "acceptance_rate_pct",
        "accepted_worse_moves",
        "validation"
    ]

    rows = [

        [42, 0.05, 0.005, 1000,
         0.161062, 0.083790, 47.98,
         0.092579, 0.125000, 0.000000,
         48159.500, 90.74, 32.90, 137, "PASS"],

        [123, 0.05, 0.005, 1000,
         0.161062, 0.094831, 41.12,
         0.099663, 0.150000, 0.000000,
         46322.819, 90.03, 36.70, 138, "PASS"],

        [2026, 0.05, 0.005, 1000,
         0.161062, 0.096141, 40.31,
         0.117282, 0.125000, 0.000000,
         46545.102, 88.27, 34.30, 143, "PASS"],

        [100, 0.05, 0.005, 1000,
         0.161062, 0.087599, 45.61,
         0.115198, 0.100000, 0.000000,
         47269.622, 88.48, 37.30, 159, "PASS"],

        [200, 0.05, 0.005, 1000,
         0.161062, 0.074623, 53.67,
         0.104246, 0.075000, 0.000000,
         45767.528, 89.58, 34.90, 148, "PASS"]
    ]

    return export_csv(
        "tuned_sa_results.csv",
        headers,
        rows
    )


# ==========================================================
# 7. STATISTICAL SUMMARY
# ==========================================================

def export_statistical_summary():

    headers = [
        "algorithm",
        "experimental_runs",
        "best_cost",
        "worst_cost",
        "mean_final_cost",
        "cost_standard_deviation",
        "mean_improvement_pct",
        "mean_runtime_ms",
        "mean_room_utilization_pct",
        "mean_iterations",
        "valid_runs",
        "validation_success_pct"
    ]

    rows = [

        ["Hill Climbing", 5,
         0.090933, 0.090933,
         0.090933, 0.000000,
         43.54, 587.868, 89.31,
         11, 5, 100],

        ["Original SA", 5,
         0.126022, 0.136528,
         0.131685, 0.004213,
         18.24, 42775.001, 86.56,
         1000, 5, 100],

        ["Tuned SA", 5,
         0.074623, 0.096141,
         0.087397, 0.008774,
         45.74, 46812.914, 89.42,
         1000, 5, 100]
    ]

    return export_csv(
        "statistical_summary.csv",
        headers,
        rows
    )


# ==========================================================
# 8. REGRESSION TEST SUMMARY
# ==========================================================

def export_regression_summary():

    file_path = (
        RESULTS_DIR / "regression_test_results.txt"
    )

    content = """GROUP 3 - REGRESSION TEST SUMMARY
============================================================

Project: UIAP-DSS
Module: group03_optimizer
Python version: 3.13.0
Pytest version: 9.2.0

UPDATED SIMULATED ANNEALING CONFIGURATION
------------------------------------------------------------
Initial temperature: 0.05
Cooling rate: 0.005
Maximum iterations: 1000
Default seed: 42

TEST RESULTS
------------------------------------------------------------
Contract validation: 33/33 PASSED
Dataset validation: 16/16 PASSED
Group 1 controller: 1/1 PASSED
Group 3 optimizer: 12/12 PASSED

Total tests: 62
Passed: 62
Failed: 0
Success rate: 100%
Execution time: 2.60 seconds

MANDATORY GROUP 3 TESTS
------------------------------------------------------------
T1 - Inefficient timetable: PASS
T2 - Already optimized timetable: PASS
T3 - Invalid room swap: PASS
T4 - Random seed reproducibility: PASS
T5 - Mock Group 4 compatibility: PASS

ADDITIONAL TESTS
------------------------------------------------------------
Invalid input: PASS
Infeasible timetable: PASS
Fixed assignment preservation: PASS
Algorithm comparison: PASS

LIMITATIONS
------------------------------------------------------------
Actual Group 4 integration remains pending.
Experimental building preferences are synthetic.
Experiments use one starting timetable with seed 42.
Original measurements are stored at reported precision.

This file is a summary of the recorded test output,
not the complete original pytest log.

FINAL REGRESSION TEST STATUS: PASS
============================================================
"""

    file_path.write_text(
        content,
        encoding="utf-8"
    )

    print("[PASS] regression_test_results.txt")


# ==========================================================
# 9. MAIN EXPORT FUNCTION
# ==========================================================

def main():

    print("=" * 75)
    print("GROUP 3 - EXPERIMENTAL RESULTS EXPORT")
    print("=" * 75)

    print("\nOutput directory:")
    print(RESULTS_DIR)

    print("\nEXPORTING EXPERIMENTAL RESULTS")
    print("-" * 75)

    total_records = 0

    total_records += export_baseline()
    total_records += export_hill_climbing_convergence()
    total_records += export_sa_convergence()
    total_records += export_multiple_seed_results()
    total_records += export_parameter_tuning()
    total_records += export_tuned_sa_results()
    total_records += export_statistical_summary()

    export_regression_summary()

    print("\n" + "=" * 75)
    print("EXPORT SUMMARY")
    print("=" * 75)

    print("CSV files generated: 7")
    print("Text files generated: 1")
    print("Total files generated: 8")
    print("Total CSV records:", total_records)

    if total_records != 46:
        raise RuntimeError(
            "Unexpected number of exported records."
        )

    print("\nEXPERIMENTAL RESULTS EXPORT: PASS")
    print("=" * 75)


if __name__ == "__main__":
    main()

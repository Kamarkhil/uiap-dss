
"""
Group 3 - Experimental Results Visualization

Resource Allocation Optimizer
University Intelligent Academic Planning
and Decision Support System (UIAP-DSS).

Generates publication-quality performance figures
from previously validated experimental CSV files.
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

RESULTS_DIR = ROOT_DIR / "results" / "group03"

FIGURES_DIR = RESULTS_DIR / "figures"

FIGURES_DIR.mkdir(parents=True, exist_ok=True)

DPI = 300

COLORS = {
    "Baseline": "#94A3B8",
    "Hill Climbing": "#2563EB",
    "Original SA": "#F59E0B",
    "Tuned SA": "#16A34A"
}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 15,
    "axes.titleweight": "bold",
    "axes.labelsize": 12,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "legend.frameon": False
})


# ==========================================================
# 2. HELPER FUNCTIONS
# ==========================================================

def read_csv(filename):
    """Read experimental records."""

    path = RESULTS_DIR / filename

    with path.open(
        encoding="utf-8",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


def save_figure(fig, filename):
    """Save a high-resolution figure."""

    path = FIGURES_DIR / filename

    fig.tight_layout()

    fig.savefig(
        path,
        dpi=DPI,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close(fig)

    print(f"[PASS] {filename}")

    return path


def configure_axis(ax, title, ylabel):

    ax.set_title(title, pad=18)

    ax.set_ylabel(ylabel)

    ax.grid(
        axis="y",
        linestyle="--",
        alpha=0.25
    )

    ax.set_axisbelow(True)


def annotate_bars(ax, bars, decimals=2, suffix=""):

    for bar in bars:

        value = bar.get_height()

        ax.annotate(
            f"{value:.{decimals}f}{suffix}",
            (
                bar.get_x() + bar.get_width() / 2,
                value
            ),
            xytext=(0, 6),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontweight="bold",
            fontsize=10
        )


# ==========================================================
# 3. LOAD VALIDATED EXPERIMENTAL DATA
# ==========================================================

baseline = read_csv("baseline_results.csv")[0]

summary = read_csv("statistical_summary.csv")

multiple_seed = read_csv("multiple_seed_results.csv")

tuned_sa = read_csv("tuned_sa_results.csv")

parameter_tuning = read_csv("sa_parameter_tuning.csv")

hc_history = read_csv("hill_climbing_convergence.csv")

sa_history = read_csv("sa_convergence.csv")

algorithms = [
    row["algorithm"]
    for row in summary
]


# ==========================================================
# FIGURE 1 - OBJECTIVE COST COMPARISON
# ==========================================================

def plot_objective_cost():

    labels = ["Baseline"] + algorithms

    values = [
        float(baseline["objective_cost"])
    ] + [
        float(row["mean_final_cost"])
        for row in summary
    ]

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(
        labels,
        values,
        color=[COLORS[label] for label in labels],
        width=0.60
    )

    configure_axis(
        ax,
        "Mean Objective Cost Comparison",
        "Objective Cost (Lower is Better)"
    )

    ax.set_ylim(0, max(values) * 1.20)

    annotate_bars(ax, bars, decimals=6)

    save_figure(
        fig,
        "objective_cost_comparison.png"
    )


# ==========================================================
# FIGURE 2 - OPTIMIZATION IMPROVEMENT
# ==========================================================

def plot_improvement():

    values = [
        float(row["mean_improvement_pct"])
        for row in summary
    ]

    fig, ax = plt.subplots(figsize=(9, 6))

    bars = ax.bar(
        algorithms,
        values,
        color=[COLORS[name] for name in algorithms],
        width=0.55
    )

    configure_axis(
        ax,
        "Mean Optimization Improvement",
        "Objective Cost Reduction (%)"
    )

    ax.set_ylim(0, max(values) * 1.25)

    annotate_bars(
        ax,
        bars,
        decimals=2,
        suffix="%"
    )

    save_figure(
        fig,
        "optimization_improvement.png"
    )


# ==========================================================
# FIGURE 3 - RUNTIME COMPARISON
# ==========================================================

def plot_runtime():

    values = [
        float(row["mean_runtime_ms"]) / 1000
        for row in summary
    ]

    fig, ax = plt.subplots(figsize=(9, 6))

    bars = ax.bar(
        algorithms,
        values,
        color=[COLORS[name] for name in algorithms],
        width=0.55
    )

    configure_axis(
        ax,
        "Mean Algorithm Execution Time",
        "Runtime (Seconds)"
    )

    ax.set_ylim(0, max(values) * 1.20)

    annotate_bars(
        ax,
        bars,
        decimals=3,
        suffix=" s"
    )

    save_figure(
        fig,
        "runtime_comparison.png"
    )


# ==========================================================
# FIGURE 4 - ROOM UTILIZATION
# ==========================================================

def plot_room_utilization():

    labels = ["Baseline"] + algorithms

    values = [
        float(baseline["room_utilization_pct"])
    ] + [
        float(row["mean_room_utilization_pct"])
        for row in summary
    ]

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(
        labels,
        values,
        color=[COLORS[label] for label in labels],
        width=0.60
    )

    configure_axis(
        ax,
        "Mean Room Capacity Utilization",
        "Mean Per-Session Utilization (%)"
    )

    ax.set_ylim(0, 105)

    annotate_bars(
        ax,
        bars,
        decimals=2,
        suffix="%"
    )

    save_figure(
        fig,
        "room_utilization.png"
    )


# ==========================================================
# FIGURE 5 - PARAMETER TUNING
# ==========================================================

def plot_parameter_tuning():

    labels = [
        f"{row['configuration']}\n"
        f"T={float(row['initial_temperature']):g}\n"
        f"Rate={row['cooling_rate']}"
        for row in parameter_tuning
    ]

    values = [
        float(row["final_cost"])
        for row in parameter_tuning
    ]

    best_index = values.index(min(values))

    colors = [
        "#16A34A" if index == best_index
        else "#64748B"
        for index in range(len(values))
    ]

    fig, ax = plt.subplots(figsize=(11, 6))

    bars = ax.bar(
        labels,
        values,
        color=colors,
        width=0.60
    )

    configure_axis(
        ax,
        "Simulated Annealing Parameter Tuning",
        "Final Objective Cost"
    )

    ax.set_xlabel("Experimental Configuration")

    ax.set_ylim(0, max(values) * 1.25)

    annotate_bars(ax, bars, decimals=6)

    ax.text(
        0.98,
        0.95,
        "Best configuration: SA-03",
        transform=ax.transAxes,
        ha="right",
        color="#15803D",
        fontweight="bold"
    )

    save_figure(
        fig,
        "parameter_tuning.png"
    )


# ==========================================================
# FIGURE 6 - MULTIPLE-SEED COMPARISON
# ==========================================================

def plot_multiple_seeds():

    seeds = [42, 123, 2026, 100, 200]

    hc = {
        int(row["seed"]): float(row["final_cost"])
        for row in multiple_seed
        if row["algorithm"] == "Hill Climbing"
    }

    original = {
        int(row["seed"]): float(row["final_cost"])
        for row in multiple_seed
        if row["algorithm"] == "Original SA"
    }

    tuned = {
        int(row["seed"]): float(row["final_cost"])
        for row in tuned_sa
    }

    fig, ax = plt.subplots(figsize=(10, 6))

    for name, data, marker in [
        ("Hill Climbing", hc, "o"),
        ("Original SA", original, "s"),
        ("Tuned SA", tuned, "D")
    ]:

        ax.plot(
            [str(seed) for seed in seeds],
            [data[seed] for seed in seeds],
            label=name,
            color=COLORS[name],
            marker=marker,
            linewidth=2.2,
            markersize=8
        )

    configure_axis(
        ax,
        "Algorithm Performance Across Random Seeds",
        "Final Objective Cost"
    )

    ax.set_xlabel("Algorithm Random Seed")

    ax.legend()

    save_figure(
        fig,
        "multiple_seed_comparison.png"
    )


# ==========================================================
# FIGURE 7 - ALGORITHM CONVERGENCE
# ==========================================================

def plot_convergence():

    hc_x = [
        int(row["history_index"])
        for row in hc_history
    ]

    hc_y = [
        float(row["objective_cost"])
        for row in hc_history
    ]

    sa_x = [
        int(row["iteration"])
        for row in sa_history
    ]

    sa_y = [
        float(row["best_objective_cost"])
        for row in sa_history
    ]

    fig, axes = plt.subplots(
        1, 2,
        figsize=(13, 5.5),
        sharey=True
    )

    axes[0].plot(
        hc_x,
        hc_y,
        color=COLORS["Hill Climbing"],
        marker="o",
        linewidth=2.2
    )

    configure_axis(
        axes[0],
        "Hill Climbing Convergence",
        "Best Objective Cost"
    )

    axes[0].set_xlabel("Recorded History Index")

    axes[0].set_ylim(0.07, 0.18)

    axes[1].plot(
        sa_x,
        sa_y,
        color=COLORS["Original SA"],
        marker="s",
        linewidth=2.2
    )

    configure_axis(
        axes[1],
        "Original SA Convergence",
        "Best Objective Cost"
    )

    axes[1].set_xlabel("Iteration (Sampled Every 100)")

    fig.suptitle(
        "Algorithm Convergence Analysis - Seed 42",
        fontsize=16,
        fontweight="bold"
    )

    save_figure(
        fig,
        "algorithm_convergence.png"
    )


# ==========================================================
# FIGURE 8 - OBJECTIVE COST DISTRIBUTION
# ==========================================================

def plot_cost_distribution():

    hc_costs = [
        float(row["final_cost"])
        for row in multiple_seed
        if row["algorithm"] == "Hill Climbing"
    ]

    original_costs = [
        float(row["final_cost"])
        for row in multiple_seed
        if row["algorithm"] == "Original SA"
    ]

    tuned_costs = [
        float(row["final_cost"])
        for row in tuned_sa
    ]

    datasets = [
        hc_costs,
        original_costs,
        tuned_costs
    ]

    fig, ax = plt.subplots(figsize=(10, 6))

    boxes = ax.boxplot(
        datasets,
        patch_artist=True,
        widths=0.45,
        showmeans=True,
        meanprops={
            "marker": "D",
            "markerfacecolor": "white",
            "markeredgecolor": "black"
        },
        medianprops={
            "color": "black",
            "linewidth": 1.8
        }
    )

    ax.set_xticks([1, 2, 3])

    ax.set_xticklabels(algorithms)

    for patch, name in zip(
        boxes["boxes"],
        algorithms
    ):

        patch.set_facecolor(COLORS[name])
        patch.set_alpha(0.65)

    for index, (name, costs) in enumerate(
        zip(algorithms, datasets),
        start=1
    ):

        offsets = [-0.10, -0.05, 0, 0.05, 0.10]

        ax.scatter(
            [index + offset for offset in offsets],
            costs,
            color=COLORS[name],
            edgecolors="black",
            linewidths=0.5,
            s=35,
            zorder=3
        )

    configure_axis(
        ax,
        "Objective Cost Distribution Across Five Seeds",
        "Final Objective Cost"
    )

    save_figure(
        fig,
        "cost_distribution.png"
    )


# ==========================================================
# 4. MAIN VISUALIZATION FUNCTION
# ==========================================================

def main():

    print("=" * 75)
    print("GROUP 3 - EXPERIMENTAL RESULTS VISUALIZATION")
    print("=" * 75)

    print("\nMatplotlib version:", matplotlib.__version__)

    print("Figure resolution:", DPI, "DPI")

    print("\nOutput directory:")
    print(FIGURES_DIR)

    print("\nGENERATING PERFORMANCE FIGURES")
    print("-" * 75)

    plot_objective_cost()
    plot_improvement()
    plot_runtime()
    plot_room_utilization()
    plot_parameter_tuning()
    plot_multiple_seeds()
    plot_convergence()
    plot_cost_distribution()

    expected_files = [
        "objective_cost_comparison.png",
        "optimization_improvement.png",
        "runtime_comparison.png",
        "room_utilization.png",
        "parameter_tuning.png",
        "multiple_seed_comparison.png",
        "algorithm_convergence.png",
        "cost_distribution.png"
    ]

    valid_files = [
        filename
        for filename in expected_files
        if (FIGURES_DIR / filename).is_file()
        and (FIGURES_DIR / filename).stat().st_size > 0
    ]

    print("\n" + "=" * 75)
    print("VISUALIZATION SUMMARY")
    print("=" * 75)

    print("Expected figures:", len(expected_files))

    print("Generated figures:", len(valid_files))

    print("Image format: PNG")

    print("Resolution:", DPI, "DPI")

    if len(valid_files) != len(expected_files):

        print("\nVISUALIZATION GENERATION: FAIL")

        raise SystemExit(1)

    print("\nVISUALIZATION GENERATION: PASS")

    print("=" * 75)


if __name__ == "__main__":
    main()

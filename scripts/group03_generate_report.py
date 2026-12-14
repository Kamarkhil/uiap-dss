
"""
Group 3 - Academic Technical Report Generator
Project: UIAP-DSS
University: Afghan International Islamic University
"""

from pathlib import Path
import csv

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


# ==========================================================
# 1. PROJECT PATHS
# ==========================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

RESULTS_DIR = ROOT_DIR / "results" / "group03"
FIGURES_DIR = RESULTS_DIR / "figures"
REPORTS_DIR = ROOT_DIR / "reports"

REPORTS_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = REPORTS_DIR / "GROUP03_FINAL_REPORT.docx"

REQUIRED_FILES = [
    RESULTS_DIR / "baseline_results.csv",
    RESULTS_DIR / "statistical_summary.csv",
    RESULTS_DIR / "sa_parameter_tuning.csv",
    FIGURES_DIR / "objective_cost_comparison.png",
    FIGURES_DIR / "optimization_improvement.png",
]

for path in REQUIRED_FILES:
    if not path.is_file():
        raise FileNotFoundError(
            f"Required file not found: {path}"
        )


# ==========================================================
# 2. LOAD EXPERIMENTAL DATA
# ==========================================================

def read_csv(filename):
    with open(
        RESULTS_DIR / filename,
        encoding="utf-8-sig",
        newline=""
    ) as file:
        return list(csv.DictReader(file))


baseline = read_csv("baseline_results.csv")[0]
statistics = read_csv("statistical_summary.csv")
tuning = read_csv("sa_parameter_tuning.csv")

stats = {
    row["algorithm"]: row
    for row in statistics
}

hc = stats["Hill Climbing"]
original_sa = stats["Original SA"]
tuned_sa = stats["Tuned SA"]


# ==========================================================
# 3. DOCUMENT CONFIGURATION
# ==========================================================

document = Document()

section = document.sections[0]

section.page_width = Cm(21)
section.page_height = Cm(29.7)

section.top_margin = Cm(2)
section.bottom_margin = Cm(2)
section.left_margin = Cm(2)
section.right_margin = Cm(2)

section.header_distance = Cm(0.8)
section.footer_distance = Cm(0.8)

normal = document.styles["Normal"]

normal.font.name = "Times New Roman"
normal.font.size = Pt(11)
normal.font.color.rgb = RGBColor(0, 0, 0)

normal.paragraph_format.line_spacing = 1.15
normal.paragraph_format.space_after = Pt(4)

for level in range(1, 4):

    style = document.styles[f"Heading {level}"]

    style.font.name = "Times New Roman"
    style.font.size = Pt(12 if level == 1 else 11)
    style.font.bold = True
    style.font.color.rgb = RGBColor(0, 0, 0)

    style.paragraph_format.space_before = Pt(7)
    style.paragraph_format.space_after = Pt(4)

    style.paragraph_format.keep_with_next = True


document.core_properties.title = (
    "Intelligent Resource Allocation Using "
    "Hill Climbing and Simulated Annealing"
)

document.core_properties.author = (
    "Group 3: Abdul Basit, Ahmadullah, Anwar"
)

document.core_properties.subject = (
    "AI Techniques - UIAP-DSS"
)


# ==========================================================
# 4. DOCUMENT HELPER FUNCTIONS
# ==========================================================

def add_paragraph(text, bold=False, center=False):

    paragraph = document.add_paragraph()

    run = paragraph.add_run(text)
    run.bold = bold

    paragraph.alignment = (
        WD_ALIGN_PARAGRAPH.CENTER
        if center
        else WD_ALIGN_PARAGRAPH.JUSTIFY
    )

    return paragraph


def add_heading(text, level=1):
    return document.add_heading(text, level=level)


def add_bullet(text):

    paragraph = document.add_paragraph()

    paragraph.paragraph_format.left_indent = Cm(0.5)
    paragraph.paragraph_format.first_line_indent = Cm(-0.4)
    paragraph.paragraph_format.space_after = Pt(2)

    paragraph.add_run("• " + text)

    return paragraph


def add_caption(text):

    paragraph = document.add_paragraph()

    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.keep_with_next = True

    run = paragraph.add_run(text)

    run.bold = True
    run.font.size = Pt(10)

    return paragraph


def add_equation(expression):

    paragraph = document.add_paragraph()

    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    paragraph.paragraph_format.space_before = Pt(3)
    paragraph.paragraph_format.space_after = Pt(3)

    math_paragraph = OxmlElement("m:oMathPara")
    math_object = OxmlElement("m:oMath")
    math_run = OxmlElement("m:r")
    math_text = OxmlElement("m:t")

    math_text.text = expression

    math_run.append(math_text)
    math_object.append(math_run)
    math_paragraph.append(math_object)

    paragraph._p.append(math_paragraph)


def add_table(headers, rows):

    table = document.add_table(
        rows=1,
        cols=len(headers)
    )

    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for index, heading in enumerate(headers):

        cell = table.rows[0].cells[index]
        cell.text = str(heading)

        shading = OxmlElement("w:shd")
        shading.set(qn("w:fill"), "E7E6E6")

        cell._tc.get_or_add_tcPr().append(shading)

        for run in cell.paragraphs[0].runs:
            run.bold = True

    for row in rows:

        cells = table.add_row().cells

        for index, value in enumerate(row):
            cells[index].text = str(value)

    for row in table.rows:

        row_properties = row._tr.get_or_add_trPr()
        row_properties.append(OxmlElement("w:cantSplit"))

        for cell in row.cells:

            for paragraph in cell.paragraphs:

                paragraph.paragraph_format.space_after = Pt(2)
                paragraph.paragraph_format.space_before = Pt(2)
                paragraph.paragraph_format.line_spacing = 1.0

                for run in paragraph.runs:

                    run.font.name = "Times New Roman"
                    run.font.size = Pt(10)

    return table


def add_figure(filename, caption, width=12):

    paragraph = document.add_paragraph()

    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.keep_with_next = True

    paragraph.add_run().add_picture(
        str(FIGURES_DIR / filename),
        width=Cm(width)
    )

    caption_paragraph = add_caption(caption)
    caption_paragraph.paragraph_format.keep_with_next = False


def add_page_number():

    footer = section.footer.paragraphs[0]

    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER

    run = footer.add_run("Group 3 | UIAP-DSS | Page ")

    run.font.name = "Times New Roman"
    run.font.size = Pt(9)

    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")

    footer._p.append(field)


add_page_number()

header = section.header.paragraphs[0]
header.alignment = WD_ALIGN_PARAGRAPH.RIGHT

header_run = header.add_run(
    "AIIU | MS Artificial Intelligence | AI Techniques"
)

header_run.font.name = "Times New Roman"
header_run.font.size = Pt(9)


# ==========================================================
# PAGE 1 - TITLE, ABSTRACT AND INTRODUCTION
# ==========================================================

title = document.add_paragraph()

title.alignment = WD_ALIGN_PARAGRAPH.CENTER

title_run = title.add_run(
    "Intelligent Resource Allocation Using "
    "Hill Climbing and Simulated Annealing"
)

title_run.bold = True
title_run.font.size = Pt(16)

add_paragraph(
    "University Intelligent Academic Planning "
    "and Decision Support System (UIAP-DSS)",
    bold=True,
    center=True
)

add_paragraph(
    "Afghan International Islamic University (AIIU)",
    center=True
)

add_paragraph(
    "Master of Science in Artificial Intelligence",
    center=True
)

add_paragraph(
    "Course: AI Techniques | Group 3",
    center=True
)

add_paragraph(
    "Lecturer: Assistant Professor Dr. Rohani Rohan",
    center=True
)

add_paragraph(
    "Abdul Basit, Ahmadullah, and Anwar",
    bold=True,
    center=True
)

add_paragraph("December 2026", center=True)

add_heading("Abstract")

add_paragraph(
    "This project presents an intelligent academic resource "
    "allocation optimizer developed for UIAP-DSS. Hill "
    "Climbing and Simulated Annealing were implemented to "
    "improve feasible academic timetables by minimizing a "
    "weighted objective function incorporating classroom "
    "capacity, academic preferences, and lecturer movement. "
    "Experiments used 15 courses, 12 rooms, 10 lecturers, "
    "eight timeslots, and 20 academic sessions. Across five "
    "random seeds, Hill Climbing achieved a mean improvement "
    "of 43.54%, while Tuned Simulated Annealing achieved "
    "45.74%. The best observed improvement was 53.67%. "
    "Mean classroom capacity utilization increased from "
    "79.79% to 89.42%. All 62 repository regression tests "
    "passed. The findings demonstrate the effectiveness of "
    "local search optimization under the evaluated conditions."
)

add_paragraph(
    "Keywords: Artificial Intelligence, Resource Allocation, "
    "Hill Climbing, Simulated Annealing, Academic Timetabling."
)

add_heading("1. Introduction")

add_paragraph(
    "Academic institutions must allocate limited classrooms, "
    "laboratories, and teaching resources while satisfying "
    "institutional constraints. A feasible timetable may still "
    "contain inefficient classroom assignments and preference "
    "violations. Artificial Intelligence search algorithms "
    "can improve such solutions through systematic exploration "
    "of candidate states (Russell & Norvig, 2021). Group 3 "
    "developed an optimization module intended to improve "
    "feasible timetables produced by Group 4."
)

add_heading("2. Project Objectives")

add_bullet("Improve classroom capacity utilization.")
add_bullet("Minimize academic preference and movement costs.")
add_bullet("Preserve applicable hard scheduling constraints.")
add_bullet("Implement and compare two local search algorithms.")
add_bullet("Support reproducibility and shared API integration.")

document.add_page_break()


# ==========================================================
# PAGE 2 - METHODOLOGY AND MATHEMATICAL MODEL
# ==========================================================

add_heading("3. Research and Implementation Methodology")

add_heading("3.1 Academic Dataset", 2)

add_paragraph(
    "The optimizer uses the shared UIAP-DSS dataset, "
    "including room capacities, equipment requirements, "
    "lecturer availability, campus distances, and scheduling "
    "requests."
)

add_caption("Table 1. Academic Dataset Characteristics")

add_table(
    ["Dataset Component", "Quantity"],
    [
        ["Academic courses", 15],
        ["Rooms and laboratories", 12],
        ["Available rooms", 11],
        ["Lecturers", 10],
        ["Academic timeslots", 8],
        ["Required academic sessions", 20],
        ["Teaching buildings", 3],
    ]
)

add_heading("3.2 Constraint Handling", 2)

add_paragraph(
    "Hard constraints include room capacity, equipment, "
    "room and lecturer conflicts, resource availability, "
    "accessibility requirements, and fixed assignments. "
    "Soft constraints include capacity utilization, preferred "
    "timeslots, preferred buildings, and lecturer movement."
)

add_heading("3.3 Mathematical Objective Function", 2)

add_paragraph(
    "The optimizer minimizes three normalized cost components "
    "using the selected weights 0.50, 0.30, and 0.20."
)

add_equation(
    "J(S) = 0.5 Cc(S) + 0.3 Cp(S) + 0.2 Cm(S)"
)

add_paragraph(
    "Capacity cost measures the average proportion of unused "
    "seats, where Ri is room capacity, Ei is enrollment, "
    "and N is the number of sessions."
)

add_equation(
    "Cc(S) = (1/N) ∑ [(Ri − Ei)/Ri]"
)

add_paragraph(
    "Preference cost is the number of violated preference "
    "checks V divided by the number of applicable checks P."
)

add_equation("Cp(S) = V/P")

add_paragraph(
    "Movement cost measures normalized shortest-path distances "
    "di between consecutive same-day lecturer sessions. K is "
    "the number of transitions and Dmax is the normalization "
    "distance."
)

add_equation(
    "Cm(S) = ∑ di / (K × Dmax)"
)

add_paragraph(
    "Preference and movement costs are zero when their "
    "respective denominators have no applicable observations. "
    "Campus distances are calculated using Dijkstra's "
    "shortest path algorithm."
)

add_heading("3.4 Neighborhood Generation", 2)

add_paragraph(
    "Room reassignment and room swapping generate alternative "
    "allocations while preserving existing timeslots and "
    "assignment identities. Invalid neighbors are rejected "
    "and duplicate candidates are removed."
)

document.add_page_break()


# ==========================================================
# PAGE 3 - ALGORITHMS AND EXPERIMENTAL RESULTS
# ==========================================================

add_heading("4. Optimization Algorithm Implementation")

add_heading("4.1 Hill Climbing", 2)

add_paragraph(
    "Hill Climbing evaluates feasible neighbors and selects "
    "the candidate with the lowest objective cost. The search "
    "continues until no improving neighbor exists or the "
    "iteration limit is reached. The algorithm is efficient "
    "but may terminate at a local optimum "
    "(Russell & Norvig, 2021)."
)

add_heading("4.2 Simulated Annealing", 2)

add_paragraph(
    "Simulated Annealing probabilistically accepts worse "
    "solutions to explore additional regions of the search "
    "space (Kirkpatrick et al., 1983). Improving and equal-cost "
    "candidates are accepted. For a worse candidate, the "
    "acceptance probability is:"
)

add_equation("P = exp(−ΔJ/T)")

add_paragraph(
    "The exponential cooling schedule gradually reduces "
    "temperature according to:"
)

add_equation("T(t) = T₀ exp(−λt)")

add_paragraph(
    "The selected initial temperature is 0.05, the cooling "
    "rate is 0.005, and the iteration limit is 1000. "
    "The algorithm retains the best feasible solution "
    "encountered during the search."
)

add_heading("4.3 Comparative Optimization", 2)

add_paragraph(
    "Both algorithms operate on independent copies of the "
    "initial timetable. The solution with the lowest objective "
    "cost is selected, with runtime used to resolve equal costs."
)

add_heading("5. Experimental Results")

add_paragraph(
    f"The experiments used five random seeds: 42, 123, 2026, "
    f"100, and 200. The common initial objective cost was "
    f"{float(baseline['objective_cost']):.6f}."
)

add_caption("Table 2. Comparative Algorithm Performance")

add_table(
    ["Metric", "HC", "Original SA", "Tuned SA"],
    [
        [
            "Mean final cost",
            hc["mean_final_cost"],
            original_sa["mean_final_cost"],
            tuned_sa["mean_final_cost"],
        ],
        [
            "Best cost",
            hc["best_cost"],
            original_sa["best_cost"],
            tuned_sa["best_cost"],
        ],
        [
            "Sample standard deviation",
            hc["cost_standard_deviation"],
            original_sa["cost_standard_deviation"],
            tuned_sa["cost_standard_deviation"],
        ],
        [
            "Mean improvement (%)",
            hc["mean_improvement_pct"],
            original_sa["mean_improvement_pct"],
            tuned_sa["mean_improvement_pct"],
        ],
        [
            "Mean runtime (s)",
            f"{float(hc['mean_runtime_ms']) / 1000:.3f}",
            f"{float(original_sa['mean_runtime_ms']) / 1000:.3f}",
            f"{float(tuned_sa['mean_runtime_ms']) / 1000:.3f}",
        ],
        [
            "Room utilization (%)",
            hc["mean_room_utilization_pct"],
            original_sa["mean_room_utilization_pct"],
            tuned_sa["mean_room_utilization_pct"],
        ],
        ["Valid runs", "5/5", "5/5", "5/5"],
    ]
)

add_paragraph(
    "Tuned SA achieved a 33.63% lower mean cost than Original "
    "SA and a 3.89% lower mean cost than Hill Climbing. "
    "Hill Climbing was approximately 79.6 times faster. "
    "Tuned SA produced better solutions in three of five "
    "tested seeds."
)

document.add_page_break()


# ==========================================================
# PAGE 4 - FIGURES, PARAMETER TUNING AND TESTING
# ==========================================================

add_heading("5.1 Performance Visualization", 2)

# Place both original figures side by side.

figure_table = document.add_table(rows=1, cols=2)

figure_table.alignment = WD_TABLE_ALIGNMENT.CENTER
figure_table.autofit = False

figure_table.columns[0].width = Cm(8.4)
figure_table.columns[1].width = Cm(8.4)

figure_items = [
    (
        "objective_cost_comparison.png",
        "Figure 1. Objective cost comparison"
    ),
    (
        "optimization_improvement.png",
        "Figure 2. Optimization improvement"
    ),
]

for index, (filename, caption) in enumerate(figure_items):

    cell = figure_table.rows[0].cells[index]

    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    paragraph.add_run().add_picture(
        str(FIGURES_DIR / filename),
        width=Cm(7.8)
    )

    paragraph = cell.add_paragraph(caption)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for run in paragraph.runs:
        run.font.size = Pt(9)
        run.bold = True

add_paragraph(
    "The figures demonstrate objective cost reduction and "
    "the comparative improvement of the three configurations. "
    "Additional figures are available in the Group 3 "
    "repository results directory."
)

add_heading("5.2 Simulated Annealing Parameter Tuning", 2)

add_caption("Table 3. Parameter Tuning Results")

add_table(
    ["Configuration", "Temperature", "Cooling", "Final Cost"],
    [
        [
            row["configuration"],
            row["initial_temperature"],
            row["cooling_rate"],
            row["final_cost"],
        ]
        for row in tuning
    ]
)

add_paragraph(
    "SA-03 achieved the lowest objective cost among the five "
    "tested configurations. Its initial temperature of 0.05 "
    "was adopted as the default parameter."
)

add_heading("6. Software Testing and Integration")

add_caption("Table 4. Software Validation Results")

add_table(
    ["Validation Activity", "Result"],
    [
        ["Group 3 unit tests", "12/12 PASS"],
        ["Repository regression tests", "62/62 PASS"],
        ["Multiple-seed experimental runs", "15/15 PASS"],
        ["Parameter tuning experiments", "5/5 PASS"],
        ["Statistical validation checks", "55/55 PASS"],
        ["Performance figure verification", "8/8 PASS"],
        ["README validation checks", "68/68 PASS"],
    ]
)

add_paragraph(
    "Mandatory tests covered optimization improvement, "
    "preservation of optimal solutions, invalid neighbor "
    "rejection, reproducibility, and simulated Group 4 "
    "integration. A separate test now uses the Group 4 scheduler. "
    "On the shared week, both validators accepted all 20 sessions "
    "before and after optimization."
)

document.add_page_break()


# ==========================================================
# PAGE 5 - DISCUSSION, CONCLUSION AND REFERENCES
# ==========================================================

add_heading("7. Discussion and Limitations")

add_paragraph(
    "The experimental results demonstrate a trade-off between "
    "computational efficiency and solution quality. Hill "
    "Climbing provides fast and consistent optimization, "
    "while Tuned Simulated Annealing explores additional "
    "solutions and achieves better mean objective costs. "
    "Mean per-session room capacity utilization increased "
    "from 79.79% to 89.42%, an improvement of 9.63 percentage "
    "points."
)

add_paragraph(
    "The experiments used one academic dataset, one initial "
    "timetable, and five random seeds. Some academic "
    "preferences were synthetically defined. The initial "
    "movement cost was zero, preventing demonstration of "
    "movement cost reduction. Parameter tuning and evaluation "
    "used the same initial timetable, limiting generalization."
)

add_paragraph(
    "Individual room utilization measurements for Hill "
    "Climbing and Original SA were not included in the "
    "multiple-seed CSV export. Tuned SA convergence history "
    "was not exported. Runtime-based tie-breaking may vary "
    "between executions. The recorded experiments predate "
    "the separate Group 4 integration run."
)

add_heading("7.1 Future Improvements", 2)

add_bullet(
    "Evaluate larger datasets and multiple initial timetables."
)

add_bullet(
    "Collect real institutional scheduling preferences."
)

add_bullet(
    "Improve objective function computation and validation."
)

add_bullet(
    "Investigate adaptive cooling and additional neighbors."
)

add_bullet(
    "Evaluate additional Group 4 scheduling datasets."
)

add_heading("8. Conclusion")

add_paragraph(
    "The developed optimizer successfully applies Hill "
    "Climbing and Simulated Annealing to improve feasible "
    "academic resource allocations. Hill Climbing achieved "
    "a mean improvement of 43.54%, while Tuned Simulated "
    "Annealing achieved 45.74%, with a maximum observed "
    "improvement of 53.67%. The comparative approach "
    "combines the strengths of both algorithms by selecting "
    "the best feasible solution. Successful regression "
    "testing and experimental validation provide evidence "
    "of functionality under the tested conditions."
)

add_heading("References")

references = [
    (
        "AIMA Python. (n.d.). Artificial Intelligence: A Modern "
        "Approach Python implementations [Computer software]. "
        "GitHub. https://github.com/aimacode/aima-python"
    ),
    (
        "Kirkpatrick, S., Gelatt, C. D., Jr., & Vecchi, M. P. "
        "(1983). Optimization by simulated annealing. "
        "Science, 220(4598), 671–680. "
        "https://doi.org/10.1126/science.220.4598.671"
    ),
    (
        "Russell, S. J., & Norvig, P. (2021). Artificial "
        "intelligence: A modern approach (4th ed.). Pearson."
    ),
]

for reference in references:

    paragraph = document.add_paragraph(reference)

    paragraph.paragraph_format.left_indent = Cm(0.6)
    paragraph.paragraph_format.first_line_indent = Cm(-0.6)
    paragraph.paragraph_format.space_after = Pt(3)

    for run in paragraph.runs:
        run.font.size = Pt(10)

add_heading("Team Contribution Statement")

add_paragraph(
    "Group 3 members: Abdul Basit, Ahmadullah, and Anwar. "
    "Project activities include dataset analysis, constraint "
    "modeling, algorithm development, testing, experimental "
    "evaluation, visualization, and documentation. Individual "
    "contributions require confirmation before submission."
)


# ==========================================================
# SAVE AND VERIFY DOCUMENT
# ==========================================================

document.save(str(OUTPUT_FILE))

verified_document = Document(str(OUTPUT_FILE))

print("=" * 85)
print("GROUP 3 - TECHNICAL REPORT GENERATION")
print("=" * 85)

print("[PASS] Experimental CSV files loaded")
print("[PASS] Document formatting applied")
print("[PASS] Academic report content added")
print("[PASS] Mathematical equations inserted")
print("[PASS] Experimental tables inserted")
print("[PASS] Original performance figures inserted")
print("[PASS] References added")
print("[PASS] Automatic page numbering added")
print("[PASS] Word document saved")
print("[PASS] Word document reopened successfully")

print("-" * 85)

print("Report:", OUTPUT_FILE.name)
print("Location:", OUTPUT_FILE)
print("File size:", OUTPUT_FILE.stat().st_size, "bytes")
print("Paragraphs:", len(verified_document.paragraphs))
print("Tables:", len(verified_document.tables))
print("Images:", len(verified_document.inline_shapes))
print("Target page count: 5")
print("Actual page count: requires Word or PDF verification")

print("-" * 85)
print("REPORT GENERATION: PASS")
print("=" * 85)

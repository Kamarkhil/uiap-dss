"""Compare both Group 4 solvers through the shared controller."""

import argparse
import json
from pathlib import Path

from modules.group01_controller import run
from modules.group04_scheduler import validate_timetable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "dataset", nargs="?", type=Path,
        default=Path(__file__).resolve().parent / "data" / "group04_demo.json",
        help="Path to a JSON scheduling request. Defaults to the small Group 4 example.",
    )
    parser.add_argument("--algorithm", choices=("basic", "mrv_forward_checking"),
                        help="Run one solver. Defaults to comparing both solvers.")
    args = parser.parse_args()
    request = json.loads(args.dataset.read_text(encoding="utf-8"))
    results = []
    algorithms = (args.algorithm,) if args.algorithm else ("basic", "mrv_forward_checking")
    for algorithm in algorithms:
        request["payload"]["algorithm"] = algorithm
        result = run(request)
        if result["status"] != "success":
            raise SystemExit(json.dumps(result, indent=2))
        violations = validate_timetable(request["payload"], result["result"]["assignments"])
        if violations:
            raise SystemExit("\n".join(violations))
        results.append(result)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

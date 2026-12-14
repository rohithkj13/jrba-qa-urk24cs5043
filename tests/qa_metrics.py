
import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REQUIREMENTS = {f"R{i}" for i in range(1, 14)}


def read_csv(path, required_columns):
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not required_columns.issubset(set(reader.fieldnames or [])):
            raise ValueError(f"{path}: missing required columns")
        return list(reader)


def read_test_results(path):
    root = ET.parse(path).getroot()
    passed = failed = errors = skipped = 0

    for case in root.iter("testcase"):
        if case.find("failure") is not None:
            failed += 1
        elif case.find("error") is not None:
            errors += 1
        elif case.find("skipped") is not None:
            skipped += 1
        else:
            passed += 1

    denominator = passed + failed + errors
    rate = passed / denominator * 100 if denominator else 0
    return passed, failed, errors, skipped, rate


def main():
    if len(sys.argv) != 4:
        print("Usage: python qa_metrics.py results.xml bugs.csv traceability.csv")
        return 2

    results_file, bugs_file, trace_file = map(Path, sys.argv[1:])

    bugs = read_csv(
        bugs_file,
        {"bug_id", "title", "requirement", "severity", "priority", "status"},
    )
    trace = read_csv(
        trace_file,
        {"requirement", "test_case", "automated_test", "bug_id"},
    )

    passed, failed, errors, skipped, rate = read_test_results(results_file)

    open_critical = sum(
        1 for bug in bugs
        if bug["severity"].strip().lower() == "critical"
        and bug["status"].strip().lower() == "open"
    )

    open_major = sum(
        1 for bug in bugs
        if bug["severity"].strip().lower() == "major"
        and bug["status"].strip().lower() == "open"
    )

    covered = {
        row["requirement"].strip()
        for row in trace
        if row["requirement"].strip() in REQUIREMENTS
        and row["test_case"].strip()
    }
    missing = sorted(REQUIREMENTS - covered)

    checks = {
        "No open Critical bugs": open_critical == 0,
        "At most 2 open Major bugs": open_major <= 2,
        "100% requirement coverage": not missing,
        "Pass rate at least 95%": rate >= 95,
    }

    print("\n--- SEATBOOK QA METRICS ---")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Errors: {errors}")
    print(f"Skipped (excluded from pass-rate denominator): {skipped}")
    print(f"Pass rate: {rate:.2f}%")
    print(f"Open Critical bugs: {open_critical}")
    print(f"Open Major bugs: {open_major}")
    print(f"Requirements covered: {len(covered)}/13")
    print(f"Missing requirements: {', '.join(missing) if missing else 'None'}")

    print("\n--- RELEASE CHECKS ---")
    for name, result in checks.items():
        print(f"{'PASS' if result else 'FAIL'}: {name}")

    decision = "GO" if all(checks.values()) else "NO-GO"
    print(f"\nRELEASE DECISION: {decision}")

    return 0 if decision == "GO" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f"Metrics error: {exc}")
        sys.exit(2)

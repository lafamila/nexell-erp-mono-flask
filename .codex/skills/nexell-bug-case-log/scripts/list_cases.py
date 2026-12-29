#!/usr/bin/env python3
"""List Nexell bug case metadata from cases/*.md."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys


FIELDS = [
    "case_id",
    "recorded_at",
    "status",
    "classification",
    "severity",
    "project_scope",
    "related_entities",
    "first_observed",
    "last_verified",
    "file",
]

LABELS = {
    "Case ID": "case_id",
    "Recorded At": "recorded_at",
    "Status": "status",
    "Classification": "classification",
    "Severity": "severity",
    "Project/Scope": "project_scope",
    "Related Entities": "related_entities",
    "First Observed": "first_observed",
    "Last Verified": "last_verified",
}


def parse_case(path: Path) -> dict[str, str]:
    row = {field: "" for field in FIELDS}
    row["file"] = str(path)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("- "):
            continue
        body = line[2:]
        if ":" not in body:
            continue
        label, value = body.split(":", 1)
        key = LABELS.get(label.strip())
        if key:
            row[key] = value.strip()
    return row


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases-dir", default=Path(__file__).resolve().parents[1] / "cases")
    parser.add_argument("--format", choices=("tsv", "json"), default="tsv")
    args = parser.parse_args()

    cases_dir = Path(args.cases_dir)
    rows = [parse_case(path) for path in sorted(cases_dir.glob("*.md"))]

    if args.format == "json":
        json.dump(rows, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return 0

    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, dialect="excel-tab")
    writer.writeheader()
    writer.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

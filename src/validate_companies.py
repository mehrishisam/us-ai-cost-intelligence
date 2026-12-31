# src/validate_companies.py

from __future__ import annotations

import argparse
import math
import sys
from collections import Counter
from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKBOOK = ROOT / "data" / "us_ai_cost_intelligence_100_company_master.xlsx"
DEFAULT_DATABASE = ROOT / "data" / "ai_cost_intelligence.duckdb"

INDUSTRIES = {
    "Technology / SaaS",
    "Financial services",
    "Healthcare",
    "Retail / E-commerce",
    "Logistics / Manufacturing",
}

REQUIRED_COLUMNS = {
    "company_id",
    "company_name",
    "industry",
    "candidate_workflows",
    "research_status",
}

VALID_STATUSES = {
    "NOT_STARTED",
    "IN_PROGRESS",
    "REVIEWED",
    "COMPLETE",
}


def clean_text(value):
    """Return a stripped string, or None for an empty cell."""
    if pd.isna(value):
        return None

    text = str(value).strip()
    return text if text else None


def normalize_status(value):
    """Convert workbook values such as 'Not started' to NOT_STARTED."""
    text = clean_text(value)
    if text is None:
        return None

    return "_".join(text.upper().replace("-", " ").split())


def validate_nonnegative_number(value, label, row_number, errors, whole=False):
    """Validate an optional numeric field without filling missing values."""
    if pd.isna(value) or str(value).strip() == "":
        return

    try:
        number = float(value)
    except (TypeError, ValueError):
        errors.append(
            f"Row {row_number}: {label} must be a number; got {value!r}."
        )
        return

    if not math.isfinite(number) or number < 0:
        errors.append(
            f"Row {row_number}: {label} must be a finite, nonnegative number."
        )
    elif whole and not number.is_integer():
        errors.append(
            f"Row {row_number}: {label} must be a whole number."
        )


def validate_workbook(workbook_path, database_path):
    """
    Read-only validation.

    Returns a report dictionary. It never inserts, updates, or deletes data.
    """
    workbook_path = Path(workbook_path)
    database_path = Path(database_path)

    if not workbook_path.is_file():
        raise FileNotFoundError(f"Workbook not found: {workbook_path}")

    if not database_path.is_file():
        raise FileNotFoundError(f"Database not found: {database_path}")

    # Read the file as strings where possible, preserving company IDs.
    companies = pd.read_excel(
        workbook_path,
        sheet_name="Companies",
        dtype=object,
        engine="openpyxl",
    )

    missing_columns = REQUIRED_COLUMNS - set(companies.columns)
    if missing_columns:
        raise ValueError(
            "Missing required workbook columns: "
            + ", ".join(sorted(missing_columns))
        )

    # Opening read-only prevents this validation step from changing DuckDB.
    with duckdb.connect(str(database_path), read_only=True) as con:
        existing_rows = con.execute(
            "SELECT company_id, company_name FROM companies"
        ).fetchall()
        workflow_rows = con.execute(
            "SELECT workflow_id FROM industry_workflows"
        ).fetchall()

    existing = {str(cid): str(name) for cid, name in existing_rows}
    valid_workflows = {str(row[0]) for row in workflow_rows}

    errors = []
    warnings = []
    new_ids = []
    existing_ids = []
    name_conflicts = []
    industry_counts = Counter()

    cleaned_ids = companies["company_id"].map(clean_text)
    duplicate_ids = sorted(
        cid for cid, count in Counter(
            cid for cid in cleaned_ids if cid is not None
        ).items()
        if count > 1
    )

    for cid in duplicate_ids:
        errors.append(f"Duplicate company ID in workbook: {cid}")

    for position, (_, row) in enumerate(companies.iterrows(), start=2):
        cid = clean_text(row["company_id"])
        name = clean_text(row["company_name"])
        industry = clean_text(row["industry"])
        status = normalize_status(row["research_status"])

        if not cid:
            errors.append(f"Row {position}: company_id is missing.")

        if not name:
            errors.append(f"Row {position}: company_name is missing.")

        if not industry:
            errors.append(f"Row {position}: industry is missing.")
        elif industry not in INDUSTRIES:
            errors.append(
                f"Row {position}: invalid industry {industry!r}."
            )
        else:
            industry_counts[industry] += 1

        if status is None:
            errors.append(f"Row {position}: research_status is missing.")
        elif status not in VALID_STATUSES:
            errors.append(
                f"Row {position}: invalid research_status {status!r}."
            )

        workflows = clean_text(row["candidate_workflows"])
        if workflows:
            ids = [item.strip() for item in workflows.split(";")]
            for workflow_id in ids:
                if not workflow_id or workflow_id not in valid_workflows:
                    errors.append(
                        f"Row {position}: unknown workflow ID "
                        f"{workflow_id!r}."
                    )

        for column, whole in (
            ("annual_revenue_usd", False),
            ("revenue_fiscal_year", True),
            ("employee_count", True),
        ):
            if column in companies.columns:
                validate_nonnegative_number(
                    row[column], column, position, errors, whole=whole
                )

        if cid:
            if cid in existing:
                existing_ids.append(cid)
                if name and existing[cid].strip() != name:
                    name_conflicts.append(
                        f"{cid}: database={existing[cid]!r}; "
                        f"workbook={name!r}"
                    )
            else:
                new_ids.append(cid)

    if name_conflicts:
        warnings.append(
            "Existing IDs with different company names need manual review."
        )

    return {
        "row_count": len(companies),
        "industry_counts": dict(sorted(industry_counts.items())),
        "new_ids": sorted(set(new_ids)),
        "existing_ids": sorted(set(existing_ids)),
        "name_conflicts": name_conflicts,
        "errors": errors,
        "warnings": warnings,
    }


def print_report(report):
    print("\nCOMPANY WORKBOOK VALIDATION — DRY RUN")
    print("No database records were changed.")
    print(f"Workbook rows: {report['row_count']}")
    print(f"New company IDs: {len(report['new_ids'])}")
    print(f"IDs already in database: {len(report['existing_ids'])}")

    print("\nCandidate rows by industry:")
    for industry, count in report["industry_counts"].items():
        print(f"  {industry}: {count}")

    print("\nExisting IDs:")
    print("  " + (", ".join(report["existing_ids"]) or "None"))

    print("\nNew IDs:")
    print("  " + (", ".join(report["new_ids"]) or "None"))

    print("\nName differences for existing IDs:")
    if report["name_conflicts"]:
        for conflict in report["name_conflicts"]:
            print(f"  - {conflict}")
    else:
        print("  None")

    print("\nWarnings:")
    if report["warnings"]:
        for warning in report["warnings"]:
            print(f"  - {warning}")
    else:
        print("  None")

    print("\nValidation errors:")
    if report["errors"]:
        for error in report["errors"]:
            print(f"  - {error}")
    else:
        print("  None")

    print(
        "\nResult: "
        + ("ERRORS FOUND" if report["errors"] else "VALIDATION PASSED")
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate the company workbook without changing DuckDB."
    )
    parser.add_argument(
        "--workbook",
        type=Path,
        default=DEFAULT_WORKBOOK,
        help="Path to the Excel workbook.",
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=DEFAULT_DATABASE,
        help="Path to the DuckDB database.",
    )
    args = parser.parse_args(argv)

    try:
        report = validate_workbook(args.workbook, args.database)
    except (FileNotFoundError, ValueError, ImportError, duckdb.Error) as exc:
        print(f"Validation could not run: {exc}", file=sys.stderr)
        return 1

    print_report(report)
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
    
# src/import_companies.py
from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

from src.validate_companies import (
    clean_text,
    normalize_status,
    validate_workbook,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKBOOK = ROOT / "data" / "us_ai_cost_intelligence_100_company_master.xlsx"
DEFAULT_DATABASE = ROOT / "data" / "ai_cost_intelligence.duckdb"


def _optional_float(value):
    if pd.isna(value) or str(value).strip() == "":
        return None
    return float(value)


def _optional_int(value):
    if pd.isna(value) or str(value).strip() == "":
        return None
    return int(float(value))


def _cell(row, column):
    if column not in row.index:
        return None
    return clean_text(row[column])


def import_companies(workbook_path, database_path, make_backup=True):
    """Insert new workbook candidates. Never updates existing IDs."""
    workbook_path = Path(workbook_path)
    database_path = Path(database_path)

    report = validate_workbook(workbook_path, database_path)
    if report["errors"]:
        raise ValueError(
            "Import aborted: validation errors found. "
            + "; ".join(report["errors"][:10])
        )

    if make_backup and database_path.is_file():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = database_path.with_name(f"{database_path.stem}.bak-{stamp}.duckdb")
        shutil.copy2(database_path, backup)

    companies = pd.read_excel(
        workbook_path,
        sheet_name="Companies",
        dtype=object,
        engine="openpyxl",
    )

    new_ids = set(report["new_ids"])
    rows_to_insert = []
    for _, row in companies.iterrows():
        cid = clean_text(row["company_id"])
        if not cid or cid not in new_ids:
            continue
        rows_to_insert.append((
            cid,
            _cell(row, "company_name"),
            _cell(row, "ticker"),
            _cell(row, "industry"),
            _cell(row, "subindustry"),
            _cell(row, "headquarters_country"),
            _cell(row, "headquarters_city"),
            _cell(row, "headquarters_state"),
            _cell(row, "ownership_type"),
            _cell(row, "company_size_segment"),
            _optional_float(row["annual_revenue_usd"]) if "annual_revenue_usd" in companies.columns else None,
            _optional_int(row["revenue_fiscal_year"]) if "revenue_fiscal_year" in companies.columns else None,
            _optional_int(row["employee_count"]) if "employee_count" in companies.columns else None,
            _cell(row, "website"),
            normalize_status(row["research_status"]) or "NOT_STARTED",
            _cell(row, "selection_source_name"),
            _cell(row, "selection_source_url"),
            _cell(row, "profile_verification_status"),
            _cell(row, "research_notes"),
        ))

    if rows_to_insert:
        with duckdb.connect(str(database_path)) as con:
            con.executemany(
                """
                INSERT INTO companies (
                    company_id, company_name, ticker, industry,
                    subindustry, headquarters_country, headquarters_city,
                    headquarters_state, ownership_type, company_size_segment,
                    annual_revenue_usd, revenue_fiscal_year, employee_count,
                    website, research_status, selection_source_name,
                    selection_source_url, profile_verification_status,
                    research_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert,
            )

    return {
        "inserted": sorted(new_ids),
        "skipped_existing": report["existing_ids"],
        "name_conflicts": report["name_conflicts"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Import new company candidates. Skips existing IDs."
    )
    parser.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args(argv)

    try:
        result = import_companies(
            args.workbook, args.database, make_backup=not args.no_backup
        )
    except (FileNotFoundError, ValueError, duckdb.Error) as exc:
        print(f"Import could not run: {exc}", file=sys.stderr)
        return 1

    print("\nCOMPANY IMPORT COMPLETE")
    print(f"Inserted new candidates: {len(result['inserted'])}")
    print(f"Skipped existing IDs: {', '.join(result['skipped_existing']) or 'None'}")
    if result["name_conflicts"]:
        print("Name differences needing review:")
        for c in result["name_conflicts"]:
            print(f"  - {c}")
    print("Existing records were not overwritten.")
    print("No usage, provider, or spend records were created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
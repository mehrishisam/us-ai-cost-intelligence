# tests/test_validate_companies.py

import duckdb
import pandas as pd

from src.validate_companies import validate_workbook


def make_database(path):
    with duckdb.connect(str(path)) as con:
        con.execute(
            "CREATE TABLE companies "
            "(company_id VARCHAR PRIMARY KEY, company_name VARCHAR)"
        )
        con.execute(
            "CREATE TABLE industry_workflows "
            "(workflow_id VARCHAR PRIMARY KEY)"
        )
        con.execute(
            "INSERT INTO companies VALUES ('TECH001', 'Microsoft')"
        )
        con.execute(
            "INSERT INTO industry_workflows VALUES ('W01'), ('W07')"
        )


def write_workbook(path, rows):
    pd.DataFrame(rows).to_excel(
        path,
        sheet_name="Companies",
        index=False,
        engine="openpyxl",
    )


def company(company_id, name="Example", industry="Technology / SaaS",
            workflows="W01;W07", status="Not started"):
    return {
        "company_id": company_id,
        "company_name": name,
        "industry": industry,
        "candidate_workflows": workflows,
        "research_status": status,
    }


def test_reports_new_and_existing_without_changing_database(tmp_path):
    db = tmp_path / "test.duckdb"
    workbook = tmp_path / "companies.xlsx"
    make_database(db)
    write_workbook(
        workbook,
        [
            company("TECH001", "Microsoft"),
            company("TECH002", "New candidate"),
        ],
    )

    report = validate_workbook(workbook, db)

    assert report["errors"] == []
    assert report["existing_ids"] == ["TECH001"]
    assert report["new_ids"] == ["TECH002"]

    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM companies").fetchone()[0] == 1


def test_detects_duplicates_and_invalid_workflows(tmp_path):
    db = tmp_path / "test.duckdb"
    workbook = tmp_path / "companies.xlsx"
    make_database(db)
    write_workbook(
        workbook,
        [
            company("TECH002", workflows="W99"),
            company("TECH002"),
        ],
    )

    report = validate_workbook(workbook, db)

    assert any("Duplicate company ID" in e for e in report["errors"])
    assert any("unknown workflow ID" in e for e in report["errors"])


def test_detects_invalid_industry_and_missing_name(tmp_path):
    db = tmp_path / "test.duckdb"
    workbook = tmp_path / "companies.xlsx"
    make_database(db)
    write_workbook(
        workbook,
        [company("TECH002", name="", industry="Unknown industry")],
    )

    report = validate_workbook(workbook, db)

    assert any("company_name is missing" in e for e in report["errors"])
    assert any("invalid industry" in e for e in report["errors"])


def test_flags_existing_id_with_different_name(tmp_path):
    db = tmp_path / "test.duckdb"
    workbook = tmp_path / "companies.xlsx"
    make_database(db)
    write_workbook(workbook, [company("TECH001", "Different name")])

    report = validate_workbook(workbook, db)

    assert len(report["name_conflicts"]) == 1
    assert report["warnings"]


def test_rejects_invalid_numeric_value(tmp_path):
    db = tmp_path / "test.duckdb"
    workbook = tmp_path / "companies.xlsx"
    make_database(db)
    row = company("TECH002")
    row["employee_count"] = -5
    write_workbook(workbook, [row])

    report = validate_workbook(workbook, db)

    assert any("employee_count" in e for e in report["errors"])
    
# tests/test_import_companies.py
import duckdb
import pandas as pd

from src.import_companies import import_companies
from src.init_db import initialize_database


def write_workbook(path, rows):
    pd.DataFrame(rows).to_excel(
        path, sheet_name="Companies", index=False, engine="openpyxl"
    )


def row(cid, name="Example", industry="Technology / SaaS"):
    return {
        "company_id": cid,
        "company_name": name,
        "industry": industry,
        "candidate_workflows": "W01;W07",
        "research_status": "Not started",
    }


def test_import_inserts_new_and_skips_existing(tmp_path):
    db = tmp_path / "test.duckdb"
    wb = tmp_path / "companies.xlsx"
    initialize_database(db, seed_companies=True)
    write_workbook(wb, [row("TECH001", "Microsoft"), row("TECH004", "New Co")])

    result = import_companies(wb, db, make_backup=False)

    assert result["inserted"] == ["TECH004"]
    assert result["skipped_existing"] == ["TECH001"]
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM companies").fetchone()[0] == 4


def test_import_is_idempotent(tmp_path):
    db = tmp_path / "test.duckdb"
    wb = tmp_path / "companies.xlsx"
    initialize_database(db, seed_companies=True)
    write_workbook(wb, [row("TECH001", "Microsoft"), row("TECH004", "New Co")])

    import_companies(wb, db, make_backup=False)
    second = import_companies(wb, db, make_backup=False)

    assert second["inserted"] == []
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM companies").fetchone()[0] == 4


def test_import_aborts_on_validation_errors(tmp_path):
    db = tmp_path / "test.duckdb"
    wb = tmp_path / "companies.xlsx"
    initialize_database(db, seed_companies=True)
    write_workbook(wb, [row("TECH004", industry="Bad industry")])

    try:
        import_companies(wb, db, make_backup=False)
        raised = False
    except ValueError:
        raised = True

    assert raised
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM companies").fetchone()[0] == 3
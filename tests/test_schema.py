import duckdb
import pytest

from src.init_db import COST_CATEGORIES, WORKFLOWS, initialize_database


def test_initialization_creates_eight_tables_and_taxonomies(tmp_path):
    db_path = tmp_path / "test.duckdb"
    initialize_database(db_path)

    with duckdb.connect(str(db_path), read_only=True) as con:
        tables = {
            row[0]
            for row in con.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'main'
                """
            ).fetchall()
        }

        expected = {
            "companies",
            "industry_workflows",
            "ai_adoption_evidence",
            "ai_cost_categories",
            "model_pricing",
            "consumption_assumptions",
            "ai_consumption_facts",
            "research_sources",
        }
        assert expected.issubset(tables)

        assert con.execute("SELECT COUNT(*) FROM industry_workflows").fetchone()[0] == len(WORKFLOWS)
        assert con.execute("SELECT COUNT(*) FROM ai_cost_categories").fetchone()[0] == len(COST_CATEGORIES)


def test_taxonomy_primary_key_rejects_duplicate_workflow_id(tmp_path):
    db_path = tmp_path / "test.duckdb"
    initialize_database(db_path)

    with duckdb.connect(str(db_path)) as con:
        with pytest.raises(duckdb.ConstraintException):
            con.execute(
                """
                INSERT INTO industry_workflows (workflow_id, workflow_name, definition)
                VALUES ('W01', 'Duplicate workflow', 'Duplicate test row')
                """
            )


def test_adoption_evidence_rejects_unknown_company_foreign_key(tmp_path):
    db_path = tmp_path / "test.duckdb"
    initialize_database(db_path)

    with duckdb.connect(str(db_path)) as con:
        with pytest.raises(duckdb.ConstraintException):
            con.execute(
                """
                INSERT INTO ai_adoption_evidence (
                    evidence_id, company_id, workflow_id, source_id,
                    adoption_status, evidence_excerpt
                ) VALUES (
                    'EV-TEST', 'MISSING-COMPANY', 'W01', 'MISSING-SOURCE',
                    'ANNOUNCED', 'Foreign-key test'
                )
                """
            )


def test_seed_company_option_inserts_visible_rows(tmp_path):
    db_path = tmp_path / "seeded.duckdb"
    initialize_database(db_path, seed_companies=True)

    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute(
            "SELECT company_id, research_status FROM companies ORDER BY company_id"
        ).fetchall()

    assert rows == [
        ("TECH001", "NOT_STARTED"),
        ("TECH002", "NOT_STARTED"),
        ("TECH003", "NOT_STARTED"),
    ]
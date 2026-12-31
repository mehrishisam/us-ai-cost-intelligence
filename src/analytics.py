from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "ai_cost_intelligence.duckdb"


def connect(db_path=None):
    path = str(db_path or DEFAULT_DB)
    return duckdb.connect(path, read_only=True)


def load_df(con, sql, params=None):
    try:
        if params:
            return con.execute(sql, params).df()
        return con.execute(sql).df()
    except Exception:
        return pd.DataFrame()


def get_companies(con):
    return load_df(con, "SELECT * FROM companies ORDER BY company_id")


def get_workflows(con):
    return load_df(con, "SELECT * FROM industry_workflows ORDER BY workflow_id")


def get_cost_categories(con):
    return load_df(con, "SELECT * FROM ai_cost_categories ORDER BY category_id")


def get_facts(con):
    return load_df(con, "SELECT * FROM ai_consumption_facts")


def get_evidence(con):
    return load_df(con, "SELECT * FROM ai_adoption_evidence")


def get_pricing(con):
    return load_df(con, "SELECT * FROM model_pricing")


def get_sources(con):
    return load_df(con, "SELECT * FROM research_sources")


def companies_by_industry(con):
    return load_df(con, """
        SELECT industry, COUNT(*) AS n_companies
        FROM companies GROUP BY industry ORDER BY industry
    """)


def facts_by_evidence(con):
    return load_df(con, """
        SELECT evidence_type, COUNT(*) AS n_facts,
               SUM(cost_amount) AS total_cost
        FROM ai_consumption_facts GROUP BY evidence_type
    """)
    
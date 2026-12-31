from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Iterable

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "database" / "schema.sql"
COMPANY_SEED_PATH = ROOT / "data" / "seed" / "companies.csv"

INDUSTRIES = (
    "Technology / SaaS",
    "Financial services",
    "Healthcare",
    "Retail / E-commerce",
    "Logistics / Manufacturing",
)

WORKFLOWS = (
    ("W01", "Customer support", "Customer service agents, contact-center automation, chatbots"),
    ("W02", "Logistics and supply chain", "Routing, demand forecasting, inventory and shipment optimization"),
    ("W03", "Financial operations", "Payments, reconciliation, fraud operations, finance workflows"),
    ("W04", "Operational workflows", "Internal operations, process automation, and business workflows"),
    ("W05", "CRM and sales automation", "Customer relationship management, sales support, and sales automation"),
    ("W06", "Technical program management", "Technical project, program, and delivery management"),
    ("W07", "Software engineering", "Software development, code assistance, testing, and maintenance"),
    ("W08", "Marketing and advertising", "Marketing content, campaign operations, and advertising"),
    ("W09", "Data and analytics", "Data preparation, analytics, business intelligence, and reporting"),
    ("W10", "Risk and compliance", "Risk assessment, monitoring, controls, and compliance workflows"),
    ("W11", "Document intelligence", "Document extraction, classification, search, and processing"),
    ("W12", "Research and knowledge management", "Research assistance, enterprise search, and knowledge management"),
    ("W13", "Product and design", "Product development, user research, and design workflows"),
    ("W14", "Industry-specific AI", "AI applications specific to an industry or operating domain"),
)

COST_CATEGORIES = (
    ("C01", "Input tokens", "1M tokens", "Per input token", True),
    ("C02", "Output tokens", "1M tokens", "Per output token", True),
    ("C03", "Cached input tokens", "1M tokens", "Per cached input token", True),
    ("C04", "Cache writes", "1M tokens", "Per token written to cache", True),
    ("C05", "Reasoning tokens", "1M tokens", "Per reasoning token", True),
    ("C06", "Embeddings", "1M tokens", "Per input token or provider unit", True),
    ("C07", "Vector retrieval", "provider-defined retrieval unit", "Per retrieval, query, or storage unit", False),
    ("C08", "Reranking", "provider-defined rerank unit", "Per item, request, or provider unit", False),
    ("C09", "Image inference/generation", "image or provider-defined unit", "Per image, resolution, or provider unit", False),
    ("C10", "Audio", "second or provider-defined unit", "Per second, token, or provider unit", False),
    ("C11", "Video", "second or provider-defined unit", "Per second, frame, or provider unit", False),
    ("C12", "Agent orchestration", "run or provider-defined unit", "Per run, step, or provider unit", False),
    ("C13", "External tool execution", "call or provider-defined unit", "Per call, execution time, or provider unit", False),
    ("C14", "GPU inference", "GPU-second or GPU-hour", "Per accelerator time unit", False),
    ("C15", "Model training/fine-tuning", "provider-defined training unit", "Per training token, job, or compute unit", False),
    ("C16", "Data processing", "GB or provider-defined unit", "Per data volume or compute unit", False),
    ("C17", "AI infrastructure", "provider-defined infrastructure unit", "Per compute, storage, or service unit", False),
    ("C18", "Model evaluation", "run or provider-defined evaluation unit", "Per evaluation run, sample, or provider unit", False),
)

def _insert_many(con, sql, rows: Iterable[tuple]) -> None:
    con.executemany(sql, list(rows))

def _seed_taxonomies(con) -> None:
    _insert_many(
        con,
        "INSERT INTO industry_workflows (workflow_id, workflow_name, definition) VALUES (?, ?, ?) ON CONFLICT (workflow_id) DO NOTHING",
        WORKFLOWS,
    )
    _insert_many(
        con,
        "INSERT INTO ai_cost_categories (category_id, category_name, default_unit, pricing_basis, is_token_based) VALUES (?, ?, ?, ?, ?) ON CONFLICT (category_id) DO NOTHING",
        COST_CATEGORIES,
    )

def _seed_companies(con) -> None:
    with COMPANY_SEED_PATH.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        columns = reader.fieldnames
        if not columns:
            raise ValueError(f"No CSV headers found in {COMPANY_SEED_PATH}")
        insert_sql = """
            INSERT INTO companies (
                company_id, company_name, ticker, industry, subindustry,
                headquarters_country, headquarters_city, headquarters_state,
                ownership_type, company_size_segment, annual_revenue_usd,
                revenue_fiscal_year, employee_count, website, research_status,
                selection_source_name, selection_source_url,
                profile_verification_status, research_notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        for row in reader:
            values = tuple(row[column] or None for column in columns)
            con.execute(insert_sql, values)

def initialize_database(db_path, seed_companies: bool = False) -> None:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with duckdb.connect(str(db_path)) as con:
        con.execute(schema_sql)
        _seed_taxonomies(con)
        if seed_companies:
            _seed_companies(con)

def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize the AI Cost Intelligence DuckDB database.")
    parser.add_argument("--db", default=str(ROOT / "data" / "ai_cost_intelligence.duckdb"))
    parser.add_argument("--seed-companies", action="store_true")
    args = parser.parse_args()
    initialize_database(args.db, seed_companies=args.seed_companies)
    print(f"Database initialized: {args.db}")

if __name__ == "__main__":
    main()
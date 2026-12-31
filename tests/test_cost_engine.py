from __future__ import annotations

import duckdb
import pytest

from src.cost_engine import (
    adjust_output_for_reasoning,
    calc_mixed_model_cost,
    calc_non_token_cost,
    calc_request_volumes,
    calc_token_cost_single_model,
    get_effective_pricing,
    illustrative_worked_example,
    sum_costs_by_evidence_type,
)
from src.init_db import initialize_database


def test_input_output_token_cost():
    v = calc_request_volumes(1000, 10, 1000, 500, 0.0)
    assert v["requests"] == 10000
    assert v["input_tokens_total"] == 10_000_000
    assert v["output_tokens_total"] == 5_000_000
    c = calc_token_cost_single_model(v, 2.0, 0.20, 10.0)
    assert c["uncached_input_cost"] == pytest.approx(20.0)
    assert c["output_cost"] == pytest.approx(50.0)


def test_cached_token_split():
    v = calc_request_volumes(1000, 10, 1000, 500, 0.30)
    assert v["cached_input_tokens"] == pytest.approx(3_000_000)
    assert v["uncached_input_tokens"] == pytest.approx(7_000_000)
    c = calc_token_cost_single_model(v, 2.0, 0.20, 10.0)
    # 7M @ $2/M = $14, 3M @ $0.20/M = $0.60
    assert c["cached_input_cost"] == pytest.approx(0.60)
    assert c["uncached_input_cost"] == pytest.approx(14.0)


def test_multiple_models_mix():
    v = calc_request_volumes(1000, 10, 1000, 500, 0.0)
    result = calc_mixed_model_cost(v, [
        {"model": "A", "share": 0.6, "standard_input_price_per_m": 2.0,
         "cached_input_price_per_m": 0.2, "output_price_per_m": 10.0},
        {"model": "B", "share": 0.4, "standard_input_price_per_m": 5.0,
         "cached_input_price_per_m": 0.5, "output_price_per_m": 15.0},
    ])
    assert result["total"] == pytest.approx(
        result["breakdown"][0]["total"] + result["breakdown"][1]["total"]
    )
    with pytest.raises(ValueError):
        calc_mixed_model_cost(v, [
            {"model": "A", "share": 0.5, "standard_input_price_per_m": 2.0,
             "cached_input_price_per_m": 0.2, "output_price_per_m": 10.0},
        ])


def test_pricing_effective_dates():
    rows = [
        {"provider": "P", "model_name": "M", "category_id": "C01",
         "geography": "US", "effective_start": "2025-01-01",
         "effective_end": "2025-06-30", "unit_price": 2.0},
        {"provider": "P", "model_name": "M", "category_id": "C01",
         "geography": "US", "effective_start": "2025-07-01",
         "effective_end": None, "unit_price": 1.5},
    ]
    old = get_effective_pricing(rows, "P", "M", "C01", "2025-03-01", "US")
    new = get_effective_pricing(rows, "P", "M", "C01", "2025-08-01", "US")
    assert old["unit_price"] == 2.0
    assert new["unit_price"] == 1.5
    with pytest.raises(ValueError):
        get_effective_pricing(rows, "P", "M", "C01", "2024-01-01", "US")


def test_low_base_high_explicit_scenarios():
    # Explicit inputs per scenario, not arbitrary multipliers
    scenarios = {
        "LOW": dict(monthly_active_users=1000, requests_per_user_per_month=5,
                     avg_input_tokens_per_request=1000,
                     avg_output_tokens_per_request=250, cache_hit_rate=0.5),
        "BASE": dict(monthly_active_users=1000, requests_per_user_per_month=10,
                      avg_input_tokens_per_request=1000,
                      avg_output_tokens_per_request=500, cache_hit_rate=0.3),
        "HIGH": dict(monthly_active_users=1000, requests_per_user_per_month=20,
                      avg_input_tokens_per_request=2000,
                      avg_output_tokens_per_request=500, cache_hit_rate=0.1),
    }
    totals = {}
    for name, inp in scenarios.items():
        v = calc_request_volumes(**inp)
        c = calc_token_cost_single_model(v, 2.0, 0.20, 10.0)
        totals[name] = c["total"]
    assert totals["LOW"] < totals["BASE"] < totals["HIGH"]


def test_missing_null_values_return_none():
    assert calc_request_volumes(None, 10, 1000, 500, 0.0) is None
    assert calc_token_cost_single_model(None, 2.0, 0.2, 10.0) is None
    assert calc_non_token_cost(None, 0.04) is None
    assert calc_non_token_cost(100.0, None) is None


def test_reasoning_double_count_prevention():
    assert adjust_output_for_reasoning(1000, 200, True) == 1000
    assert adjust_output_for_reasoning(1000, 200, False) == 1200


def test_non_token_costs_separate():
    images = calc_non_token_cost(10000, 0.04)
    gpu = calc_non_token_cost(100, 2.0)
    assert images == pytest.approx(400.0)
    assert gpu == pytest.approx(200.0)


def test_evidence_types_kept_separate():
    facts = [
        {"evidence_type": "ACTUAL", "cost_amount": 100.0},
        {"evidence_type": "ESTIMATED", "cost_amount": 50.0},
        {"evidence_type": "ILLUSTRATIVE", "cost_amount": 25.0},
        {"evidence_type": "ACTUAL", "cost_amount": None},
    ]
    totals = sum_costs_by_evidence_type(facts)
    assert totals["ACTUAL"] == pytest.approx(100.0)
    assert totals["ESTIMATED"] == pytest.approx(50.0)
    assert totals["ILLUSTRATIVE"] == pytest.approx(25.0)


def test_duplicate_records_rejected(tmp_path):
    db_path = tmp_path / "dup.duckdb"
    initialize_database(db_path, seed_companies=True)
    with duckdb.connect(str(db_path)) as con:
        with pytest.raises(Exception):
            con.execute(
                "INSERT INTO companies (company_id, company_name, industry) "
                "VALUES ('TECH001', 'Duplicate', 'Technology / SaaS')"
            )


def test_foreign_key_rejected(tmp_path):
    db_path = tmp_path / "fk.duckdb"
    initialize_database(db_path)
    with duckdb.connect(str(db_path)) as con:
        with pytest.raises(Exception):
            con.execute(
                "INSERT INTO ai_consumption_facts "
                "(fact_id, company_id, category_id, period_start, period_end, "
                "unit, evidence_type) VALUES "
                "('F1', 'NOPE', 'C01', '2025-01-01', '2025-01-31', "
                "'1M tokens', 'ESTIMATED')"
            )


def test_illustrative_worked_example_7920():
    result = illustrative_worked_example()
    assert result["evidence_type"] == "ILLUSTRATIVE"
    assert result["volumes"]["requests"] == 1_000_000
    assert result["volumes"]["input_tokens_total"] == 2_000_000_000
    assert result["volumes"]["output_tokens_total"] == 500_000_000
    assert result["cost"]["total"] == pytest.approx(7920.0)
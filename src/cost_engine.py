from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Optional, Any

PER_MILLION = 1_000_000

EVIDENCE_TYPES = ("ACTUAL", "BENCHMARK", "ESTIMATED", "ILLUSTRATIVE")


def _parse_date(value: Any) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, datetime):
        return value.date()
    return date.fromisoformat(str(value))


def calc_request_volumes(
    monthly_active_users: Optional[float],
    requests_per_user_per_month: Optional[float],
    avg_input_tokens_per_request: Optional[float],
    avg_output_tokens_per_request: Optional[float],
    cache_hit_rate: Optional[float] = 0.0,
) -> Optional[Dict[str, float]]:
    """Token volumes. Returns None if any required input is None."""
    inputs = [
        monthly_active_users,
        requests_per_user_per_month,
        avg_input_tokens_per_request,
        avg_output_tokens_per_request,
        cache_hit_rate,
    ]
    if any(v is None for v in inputs):
        return None
    assert monthly_active_users is not None
    assert requests_per_user_per_month is not None
    assert avg_input_tokens_per_request is not None
    assert avg_output_tokens_per_request is not None
    assert cache_hit_rate is not None

    if monthly_active_users < 0 or requests_per_user_per_month < 0:
        raise ValueError("MAU and requests per user must be >= 0")
    if avg_input_tokens_per_request < 0 or avg_output_tokens_per_request < 0:
        raise ValueError("avg tokens per request must be >= 0")
    if not 0 <= cache_hit_rate <= 1:
        raise ValueError("cache_hit_rate must be between 0 and 1")

    requests = monthly_active_users * requests_per_user_per_month
    input_total = requests * avg_input_tokens_per_request
    output_total = requests * avg_output_tokens_per_request
    cached_input = input_total * cache_hit_rate
    uncached_input = input_total - cached_input

    return {
        "requests": requests,
        "input_tokens_total": input_total,
        "output_tokens_total": output_total,
        "cached_input_tokens": cached_input,
        "uncached_input_tokens": uncached_input,
    }


def calc_token_cost_single_model(
    volumes: Optional[Dict[str, float]],
    standard_input_price_per_m: Optional[float],
    cached_input_price_per_m: Optional[float],
    output_price_per_m: Optional[float],
) -> Optional[Dict[str, float]]:
    """Cost for one model. None in -> None out."""
    if volumes is None:
        return None
    if standard_input_price_per_m is None or cached_input_price_per_m is None:
        return None
    if output_price_per_m is None:
        return None
    if min(standard_input_price_per_m, cached_input_price_per_m, output_price_per_m) < 0:
        raise ValueError("prices must be >= 0")

    uncached_cost = volumes["uncached_input_tokens"] / PER_MILLION * standard_input_price_per_m
    cached_cost = volumes["cached_input_tokens"] / PER_MILLION * cached_input_price_per_m
    output_cost = volumes["output_tokens_total"] / PER_MILLION * output_price_per_m

    return {
        "uncached_input_cost": uncached_cost,
        "cached_input_cost": cached_cost,
        "output_cost": output_cost,
        "total": uncached_cost + cached_cost + output_cost,
    }


def calc_mixed_model_cost(
    volumes: Optional[Dict[str, float]],
    model_mix: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Split volumes across models by share. Shares must sum to 1."""
    if volumes is None:
        return None
    if not model_mix:
        raise ValueError("model_mix must not be empty")

    total_share = sum(m["share"] for m in model_mix)
    if abs(total_share - 1.0) > 1e-6:
        raise ValueError(f"model shares must sum to 1.0, got {total_share}")

    breakdown = []
    total = 0.0
    for m in model_mix:
        sub_volumes = {
            "requests": volumes["requests"] * m["share"],
            "input_tokens_total": volumes["input_tokens_total"] * m["share"],
            "output_tokens_total": volumes["output_tokens_total"] * m["share"],
            "cached_input_tokens": volumes["cached_input_tokens"] * m["share"],
            "uncached_input_tokens": volumes["uncached_input_tokens"] * m["share"],
        }
        cost = calc_token_cost_single_model(
            sub_volumes,
            m["standard_input_price_per_m"],
            m["cached_input_price_per_m"],
            m["output_price_per_m"],
        )
        assert cost is not None
        breakdown.append({"model": m["model"], "share": m["share"], **cost})
        total += cost["total"]

    return {"breakdown": breakdown, "total": total}


def calc_non_token_cost(
    quantity: Optional[float],
    unit_price: Optional[float],
    unit_size: float = 1.0,
) -> Optional[float]:
    """For images, audio, video, GPU, tools, infra. None in -> None out."""
    if quantity is None or unit_price is None:
        return None
    if unit_size <= 0:
        raise ValueError("unit_size must be > 0")
    if quantity < 0 or unit_price < 0:
        raise ValueError("quantity and unit_price must be >= 0")
    return quantity / unit_size * unit_price


def adjust_output_for_reasoning(
    output_tokens_total: Optional[float],
    reasoning_tokens: Optional[float],
    reasoning_in_output_total: bool,
) -> Optional[float]:
    """Prevent double-counting reasoning tokens already inside output total."""
    if output_tokens_total is None:
        return None
    if reasoning_tokens is None:
        return output_tokens_total
    if reasoning_in_output_total:
        return output_tokens_total
    return output_tokens_total + reasoning_tokens


def get_effective_pricing(
    pricing_rows: List[Dict[str, Any]],
    provider: str,
    model_name: str,
    category_id: str,
    on_date: Any,
    geography: str,
) -> Dict[str, Any]:
    """Pick the pricing row active on on_date. Never overwrites history."""
    target = _parse_date(on_date)
    candidates = []
    for row in pricing_rows:
        if row["provider"] != provider:
            continue
        if row["model_name"] != model_name:
            continue
        if row["category_id"] != category_id:
            continue
        if row["geography"] != geography:
            continue
        start = _parse_date(row["effective_start"])
        end_raw = row.get("effective_end")
        end = _parse_date(end_raw) if end_raw else None
        if start <= target and (end is None or target <= end):
            candidates.append((start, row))
    if not candidates:
        raise ValueError(f"No pricing for {provider}/{model_name}/{category_id} on {target}")
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def sum_costs_by_evidence_type(facts: List[Dict[str, Any]]) -> Dict[str, float]:
    """Keep ACTUAL / BENCHMARK / ESTIMATED / ILLUSTRATIVE separate."""
    totals = {k: 0.0 for k in EVIDENCE_TYPES}
    for f in facts:
        et = f["evidence_type"]
        if et not in EVIDENCE_TYPES:
            raise ValueError(f"bad evidence_type: {et}")
        amt = f.get("cost_amount")
        if amt is None:
            continue
        totals[et] += float(amt)
    return totals


def illustrative_worked_example() -> Dict[str, Any]:
    """ILLUSTRATIVE synthetic example. Expected total: $7,920."""
    volumes = calc_request_volumes(
        monthly_active_users=50000,
        requests_per_user_per_month=20,
        avg_input_tokens_per_request=2000,
        avg_output_tokens_per_request=500,
        cache_hit_rate=0.30,
    )
    assert volumes is not None
    cost = calc_token_cost_single_model(
        volumes,
        standard_input_price_per_m=2.0,
        cached_input_price_per_m=0.20,
        output_price_per_m=10.0,
    )
    assert cost is not None
    return {
        "evidence_type": "ILLUSTRATIVE",
        "volumes": volumes,
        "cost": cost,
    }
    
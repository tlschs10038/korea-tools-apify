#!/usr/bin/env python3
"""Local smoke test for the Korea Tools Apify Actor.

Runs without the Apify SDK. It checks:
  1. Actor definition files (actor.json, input_schema.json, dataset_schema.json) are consistent.
  2. Input planning and validation for all six tasks (offline).
  3. Live calls to the Korea Tools MCP endpoint for all six tasks, output
     normalization and key expected values (requires internet access).

Usage (from the actor directory):
    python3 tests/smoke_test.py
"""

from __future__ import annotations

import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.core import TASKS, InputError, build_plan, normalize_result  # noqa: E402
from src.korea_tools_client import KoreaToolsClient, KoreaToolsError  # noqa: E402

PASSED = 0
FAILED: list[str] = []


def check(condition: bool, label: str, detail: str = "") -> None:
    global PASSED
    if condition:
        PASSED += 1
        print(f"  PASS  {label}")
    else:
        FAILED.append(label)
        print(f"  FAIL  {label}" + (f" -- {detail}" if detail else ""))


def expect_input_error(fn, label: str) -> None:
    try:
        fn()
    except InputError as exc:
        check(True, f"{label} -> InputError: {exc}")
    except Exception as exc:  # noqa: BLE001
        check(False, label, f"wrong exception {type(exc).__name__}: {exc}")
    else:
        check(False, label, "no InputError raised")


def load_json(path: pathlib.Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def test_definitions() -> None:
    print("\n[1] Actor definition files")
    actor = load_json(ROOT / ".actor" / "actor.json")
    input_schema = load_json(ROOT / ".actor" / "input_schema.json")
    dataset_schema = load_json(ROOT / ".actor" / "dataset_schema.json")
    output_schema = load_json(ROOT / ".actor" / "output_schema.json")

    check(actor.get("actorSpecification") == 1, "actor.json actorSpecification == 1")
    check(actor.get("version") == "0.1", "actor.json version == 0.1")
    check((ROOT / ".actor" / actor["inputSchema"]).is_file(), "inputSchema file exists")
    check((ROOT / ".actor" / actor["storages"]["dataset"]).is_file(), "dataset schema file exists")
    check((ROOT / ".actor" / actor["dockerfile"]).is_file(), "Dockerfile exists")
    check(actor["minMemoryMbytes"] <= actor["defaultMemoryMbytes"] <= actor["maxMemoryMbytes"], "memory limits ordered")
    check(0 < actor["maxMemoryMbytes"] <= 1024, "max memory <= 1 GB (apify-actor-start charged once)")

    check(input_schema.get("schemaVersion") == 1, "input schema schemaVersion == 1")
    check(input_schema.get("type") == "object", "input schema type == object")
    check(input_schema.get("additionalProperties") is False, "input schema rejects unknown fields")
    props = input_schema["properties"]
    check(tuple(props["task"]["enum"]) == TASKS, "task enum matches TASKS")
    missing_docs = [
        key
        for key, spec in props.items()
        if not spec.get("title") or not spec.get("type") or not spec.get("description")
    ]
    check(not missing_docs, "every input property has title/type/description", str(missing_docs))

    fields = dataset_schema["fields"]["properties"]
    views = dataset_schema["views"]
    check("overview" in views, "dataset schema has an overview view")
    unknown_view_fields = sorted(
        {field for view in views.values() for field in view["transformation"]["fields"]} - set(fields)
    )
    check(not unknown_view_fields, "every view field exists in dataset fields", str(unknown_view_fields))

    check(output_schema.get("actorOutputSchemaVersion") == 1, "output schema version == 1")
    check("results" in output_schema.get("properties", {}), "output schema exposes results")


def test_planning() -> None:
    print("\n[2] Input planning & validation (offline)")

    plan = build_plan({})
    check(plan == [{"tool": "korea_deadlines", "arguments": {}}], "empty input defaults to deadlines with no args")

    plan = build_plan({"task": "deadlines", "keyword": "장학금", "within_days": 60, "limit": 5})
    check(
        plan[0]["tool"] == "korea_deadlines"
        and plan[0]["arguments"] == {"keyword": "장학금", "within_days": 60, "limit": 5},
        "deadlines plan passes only provided fields",
    )

    plan = build_plan({"task": "deadline_digest", "days": 14, "limit_per_bucket": 3})
    check(
        plan[0]["tool"] == "korea_deadline_digest"
        and plan[0]["arguments"] == {"days": 14, "limit_per_bucket": 3},
        "deadline_digest plan",
    )

    plan = build_plan({"task": "benefit_match", "profile": "대학원생", "interests": ["AI", "장학금"], "age": 26})
    check(
        plan[0]["tool"] == "korea_benefit_match"
        and plan[0]["arguments"] == {"profile": "대학원생", "interests": ["AI", "장학금"], "age": 26},
        "benefit_match plan",
    )

    plan = build_plan({"task": "net_salary", "monthly_gross_krw": 4000000, "tax_free_meal_krw": 200000, "label": "A"})
    check(
        plan[0]["tool"] == "korea_net_salary"
        and plan[0]["arguments"] == {"monthly_gross_krw": 4000000, "tax_free_meal_krw": 200000}
        and plan[0]["context"] == {"label": "A"},
        "net_salary single plan",
    )

    plan = build_plan(
        {
            "task": "net_salary",
            "salary_batch": [
                {"label": "Junior", "monthly_gross_krw": 3200000, "dependents": 1, "tax_free_meal_krw": 200000},
                {"label": "Senior", "monthly_gross_krw": 7000000, "dependents": 2},
            ],
        }
    )
    check(
        len(plan) == 2
        and plan[0]["context"] == {"label": "Junior"}
        and plan[1]["arguments"] == {"monthly_gross_krw": 7000000, "dependents": 2}
        and plan[1]["context"] == {"label": "Senior"},
        "net_salary batch plan (2 rows, labels kept)",
    )

    plan = build_plan({"task": "income_tax", "income_tax_mode": "year_end", "annual_gross_krw": 60000000})
    check(
        plan[0]["arguments"] == {"mode": "year_end", "annual_gross_krw": 60000000},
        "income_tax year_end plan",
    )
    plan = build_plan({"task": "income_tax", "income_tax_mode": "comprehensive", "taxable_income_krw": 40000000, "prepaid_tax_krw": 3000000})
    check(
        plan[0]["arguments"] == {"mode": "comprehensive", "taxable_income_krw": 40000000, "prepaid_tax_krw": 3000000},
        "income_tax comprehensive plan",
    )

    plan = build_plan({"task": "car_tax", "displacement_cc": 1598, "first_registered_year": 2020})
    check(
        plan[0]["arguments"] == {"displacement_cc": 1598, "first_registered_year": 2020},
        "car_tax ice plan",
    )
    plan = build_plan({"task": "car_tax", "vehicle_type": "ev", "first_registered_year": 2024})
    check(plan[0]["arguments"] == {"vehicle_type": "ev", "first_registered_year": 2024}, "car_tax ev plan needs no cc")

    expect_input_error(lambda: build_plan({"task": "nope"}), "unknown task")
    expect_input_error(lambda: build_plan({"task": "net_salary"}), "net_salary without monthly_gross_krw")
    expect_input_error(lambda: build_plan({"task": "net_salary", "monthly_gross_krw": 4000000, "tax_free_meal_krw": 250000}), "meal allowance over 200000")
    expect_input_error(lambda: build_plan({"task": "net_salary", "salary_batch": [{"label": "x"}]}), "batch row without gross")
    expect_input_error(lambda: build_plan({"task": "income_tax", "annual_gross_krw": 1}), "income_tax without mode")
    expect_input_error(lambda: build_plan({"task": "income_tax", "income_tax_mode": "year_end"}), "year_end without annual_gross_krw")
    expect_input_error(lambda: build_plan({"task": "income_tax", "income_tax_mode": "comprehensive"}), "comprehensive without taxable_income_krw")
    expect_input_error(lambda: build_plan({"task": "car_tax"}), "car_tax without displacement_cc")
    expect_input_error(lambda: build_plan({"task": "deadlines", "limit": 51}), "deadlines limit over 50")
    expect_input_error(lambda: build_plan({"task": "benefit_match", "interests": "AI"}), "interests must be a list")


def run_live(client: KoreaToolsClient, input_data: dict, dataset_fields: set[str]) -> list[dict]:
    """Run the same pipeline as src/main.py against the live MCP endpoint."""
    rows: list[dict] = []
    for unit in build_plan(input_data):
        result = client.call_tool(unit["tool"], unit["arguments"])
        normalized = normalize_result(unit["tool"], result, unit.get("context"))
        unknown = sorted({key for row in normalized for key in row} - dataset_fields)
        if unknown:
            raise AssertionError(f"row fields missing from dataset schema: {unknown}")
        rows.extend(normalized)
    return rows


def test_live() -> None:
    print("\n[3] Live Korea Tools MCP calls & normalization")
    fields = set(load_json(ROOT / ".actor" / "dataset_schema.json")["fields"]["properties"])
    client = KoreaToolsClient(timeout_s=30, max_retries=2)

    started = time.time()
    rows = run_live(client, {"task": "deadlines", "within_days": 60, "limit": 5}, fields)
    check(1 <= len(rows) <= 5, f"deadlines returns 1..5 rows (got {len(rows)})", f"{len(rows)}")
    check(all(row["kind"] == "deadline" and row.get("title") and row.get("url") for row in rows), "deadline rows have title and url")
    check(all(isinstance(row.get("days_left"), int) and 0 <= row["days_left"] <= 60 for row in rows), "deadline days_left within 0..60")

    rows = run_live(client, {"task": "deadline_digest", "days": 30, "limit_per_bucket": 2}, fields)
    check(len(rows) == 1 and rows[0]["kind"] == "deadline_digest", "deadline_digest returns one digest row")
    buckets = [k for k in ("closing_within_7d", "closing_8_to_14d", "closing_15_to_30d", "rolling_no_deadline") if k in rows[0]]
    check(len(buckets) == 4, "digest row carries all four buckets")
    check(all(isinstance(rows[0][b].get("items"), list) for b in buckets), "digest buckets have item lists")

    rows = run_live(client, {"task": "benefit_match", "profile": "대학원생", "interests": ["AI", "장학금"], "age": 26, "limit": 3}, fields)
    check(1 <= len(rows) <= 3 and all(row["kind"] == "benefit_match" for row in rows), f"benefit_match returns 1..3 rows (got {len(rows)})")
    check(all(isinstance(row.get("match_score"), int) and row.get("title") for row in rows), "benefit_match rows have match_score and title")

    rows = run_live(client, {"task": "net_salary", "monthly_gross_krw": 4000000, "tax_free_meal_krw": 200000, "label": "Sample"}, fields)
    check(len(rows) == 1, "net_salary single returns one row")
    row = rows[0]
    expected = {
        "kind": "net_salary",
        "label": "Sample",
        "taxable_monthly_krw": 3800000,
        "pension_krw": 180500,
        "health_krw": 136610,
        "long_term_care_krw": 17950,
        "employment_krw": 34200,
        "insurance_total_krw": 369260,
        "income_tax_monthly_krw": 188990,
        "local_tax_monthly_krw": 18890,
        "total_deduction_monthly_krw": 577140,
        "net_monthly_krw": 3422860,
        "net_annual_krw": 41074320,
    }
    mismatches = {k: (row.get(k), v) for k, v in expected.items() if row.get(k) != v}
    check(not mismatches, "net_salary 4,000,000 / meal 200,000 matches expected 2026 values", str(mismatches))

    rows = run_live(
        client,
        {
            "task": "net_salary",
            "salary_batch": [
                {"label": "Junior", "monthly_gross_krw": 3200000, "dependents": 1, "tax_free_meal_krw": 200000},
                {"label": "Senior", "monthly_gross_krw": 7000000, "dependents": 2, "tax_free_meal_krw": 200000},
            ],
        },
        fields,
    )
    check(len(rows) == 2 and [r["label"] for r in rows] == ["Junior", "Senior"], "net_salary batch returns 2 labelled rows")
    check(all(isinstance(r.get("net_monthly_krw"), (int, float)) and 0 < r["net_monthly_krw"] < r["monthly_gross_krw"] for r in rows), "batch rows have 0 < net < gross")
    check(rows[1]["net_monthly_krw"] > rows[0]["net_monthly_krw"], "higher gross row has higher net")

    rows = run_live(client, {"task": "income_tax", "income_tax_mode": "year_end", "annual_gross_krw": 60000000}, fields)
    row = rows[0]
    expected = {"kind": "income_tax", "mode": "year_end", "tax_base_krw": 40329680, "calculated_tax_krw": 4789452, "wage_tax_credit_krw": 660000, "determined_tax_krw": 4129452, "local_tax_krw": 412945, "total_tax_krw": 4542397, "balance_krw": None}
    mismatches = {k: (row.get(k), v) for k, v in expected.items() if row.get(k) != v}
    check(not mismatches, "income_tax year_end 60,000,000 matches expected values", str(mismatches))
    check(isinstance(row.get("warnings"), list) and row["warnings"], "year_end without prepaid_tax_krw explains null balance")

    rows = run_live(client, {"task": "income_tax", "income_tax_mode": "comprehensive", "taxable_income_krw": 40000000, "prepaid_tax_krw": 3000000}, fields)
    row = rows[0]
    expected = {"kind": "income_tax", "mode": "comprehensive", "calculated_tax_krw": 4740000, "local_tax_krw": 474000, "total_tax_krw": 5214000, "balance_krw": 2214000}
    mismatches = {k: (row.get(k), v) for k, v in expected.items() if row.get(k) != v}
    check(not mismatches, "income_tax comprehensive 40,000,000 matches expected values", str(mismatches))

    rows = run_live(client, {"task": "car_tax", "displacement_cc": 1598, "first_registered_year": 2020}, fields)
    row = rows[0]
    expected = {"kind": "car_tax", "vehicle_type": "ice", "vehicle_age_years": 7, "rate_per_cc_krw": 140, "base_tax_krw": 167790, "local_education_tax_krw": 50337, "annual_total_krw": 218127, "installment_each_krw": 109064, "january_prepay_krw": 208147}
    mismatches = {k: (row.get(k), v) for k, v in expected.items() if row.get(k) != v}
    check(not mismatches, "car_tax 1598cc first registered 2020 matches expected values", str(mismatches))

    rows = run_live(client, {"task": "car_tax", "vehicle_type": "ev", "first_registered_year": 2024}, fields)
    check(len(rows) == 1 and rows[0]["kind"] == "car_tax" and isinstance(rows[0].get("annual_total_krw"), (int, float)), "car_tax EV returns one row with annual_total_krw")

    elapsed = time.time() - started
    print(f"  INFO  live calls took {elapsed:.1f}s")

    # Error path: an impossible tool call should surface as a KoreaToolsError (not silently pass).
    try:
        client.call_tool("korea_net_salary", {"monthly_gross_krw": -1})
    except KoreaToolsError as exc:
        check(True, f"invalid MCP arguments surface as KoreaToolsError: {str(exc)[:80]}")
    else:
        check(False, "invalid MCP arguments surface as KoreaToolsError", "no error raised")


def main() -> int:
    print("Korea Tools Actor smoke test")
    test_definitions()
    test_planning()
    test_live()
    print(f"\nSummary: {PASSED} passed, {len(FAILED)} failed")
    if FAILED:
        for item in FAILED:
            print(f"  - {item}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

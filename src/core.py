"""Task planning and output normalization for the Korea Tools Actor.

This module has no Apify SDK dependency so it can be tested locally with plain
Python (see tests/smoke_test.py).
"""

from __future__ import annotations

from typing import Any

TASKS = ("deadlines", "deadline_digest", "benefit_match", "net_salary", "income_tax", "car_tax")
MAX_BATCH_ROWS = 500


class InputError(ValueError):
    """Raised when the Actor input is missing or invalid for the selected task."""


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _optional_string(data: dict[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise InputError(f"'{key}' must be a string.")
    value = value.strip()
    return value or None


def _optional_int(
    data: dict[str, Any],
    key: str,
    minimum: int | None = None,
    maximum: int | None = None,
    *,
    where: str = "",
) -> int | None:
    value = data.get(key)
    if value is None:
        return None
    if not _is_int(value):
        raise InputError(f"{where}'{key}' must be an integer.")
    if minimum is not None and value < minimum:
        raise InputError(f"{where}'{key}' must be >= {minimum}.")
    if maximum is not None and value > maximum:
        raise InputError(f"{where}'{key}' must be <= {maximum}.")
    return value


def _number(
    data: dict[str, Any],
    key: str,
    *,
    required: bool = False,
    minimum: float | None = None,
    maximum: float | None = None,
    where: str = "",
) -> float | None:
    value = data.get(key)
    if value is None:
        if required:
            raise InputError(f"{where}'{key}' is required.")
        return None
    if not _is_number(value):
        raise InputError(f"{where}'{key}' must be a number.")
    if minimum is not None and value < minimum:
        raise InputError(f"{where}'{key}' must be >= {minimum}.")
    if maximum is not None and value > maximum:
        raise InputError(f"{where}'{key}' must be <= {maximum}.")
    return value


def _plan_deadlines(data: dict[str, Any]) -> list[dict[str, Any]]:
    args: dict[str, Any] = {}
    keyword = _optional_string(data, "keyword")
    if keyword is not None:
        args["keyword"] = keyword
    category = _optional_string(data, "category")
    if category is not None:
        args["category"] = category
    within_days = _optional_int(data, "within_days", 0, 365)
    if within_days is not None:
        args["within_days"] = within_days
    include_rolling = data.get("include_rolling")
    if include_rolling is not None:
        if not isinstance(include_rolling, bool):
            raise InputError("'include_rolling' must be a boolean.")
        args["include_rolling"] = include_rolling
    limit = _optional_int(data, "limit", 1, 50)
    if limit is not None:
        args["limit"] = limit
    return [{"tool": "korea_deadlines", "arguments": args}]


def _plan_deadline_digest(data: dict[str, Any]) -> list[dict[str, Any]]:
    args: dict[str, Any] = {}
    days = _optional_int(data, "days", 1, 90)
    if days is not None:
        args["days"] = days
    keyword = _optional_string(data, "keyword")
    if keyword is not None:
        args["keyword"] = keyword
    limit_per_bucket = _optional_int(data, "limit_per_bucket", 1, 20)
    if limit_per_bucket is not None:
        args["limit_per_bucket"] = limit_per_bucket
    return [{"tool": "korea_deadline_digest", "arguments": args}]


def _plan_benefit_match(data: dict[str, Any]) -> list[dict[str, Any]]:
    args: dict[str, Any] = {}
    profile = _optional_string(data, "profile")
    if profile is not None:
        args["profile"] = profile
    interests = data.get("interests")
    if interests is not None:
        if not isinstance(interests, list) or not all(isinstance(item, str) for item in interests):
            raise InputError("'interests' must be a list of strings.")
        cleaned = [item.strip() for item in interests if item and item.strip()]
        if cleaned:
            args["interests"] = cleaned
    age = _optional_int(data, "age", 0, 150)
    if age is not None:
        args["age"] = age
    within_days = _optional_int(data, "within_days", 0, 365)
    if within_days is not None:
        args["within_days"] = within_days
    limit = _optional_int(data, "limit", 1, 30)
    if limit is not None:
        args["limit"] = limit
    return [{"tool": "korea_benefit_match", "arguments": args}]


def _salary_arguments(row: dict[str, Any], where: str) -> dict[str, Any]:
    args: dict[str, Any] = {
        "monthly_gross_krw": _number(row, "monthly_gross_krw", required=True, minimum=0, where=where),
    }
    dependents = _optional_int(row, "dependents", 1, 20, where=where)
    if dependents is not None:
        args["dependents"] = dependents
    meal = _number(row, "tax_free_meal_krw", minimum=0, maximum=200000, where=where)
    if meal is not None:
        args["tax_free_meal_krw"] = meal
    return args


def _plan_net_salary(data: dict[str, Any]) -> list[dict[str, Any]]:
    batch = data.get("salary_batch")
    if batch:
        if not isinstance(batch, list):
            raise InputError("'salary_batch' must be a list of rows.")
        if len(batch) > MAX_BATCH_ROWS:
            raise InputError(f"'salary_batch' can hold at most {MAX_BATCH_ROWS} rows (got {len(batch)}).")
        plan: list[dict[str, Any]] = []
        for index, row in enumerate(batch, start=1):
            where = f"salary_batch[{index}]: "
            if not isinstance(row, dict):
                raise InputError(f"{where}each row must be an object.")
            label = row.get("label")
            if label is not None and not isinstance(label, str):
                raise InputError(f"{where}'label' must be a string.")
            plan.append(
                {
                    "tool": "korea_net_salary",
                    "arguments": _salary_arguments(row, where),
                    "context": {"label": label},
                }
            )
        return plan

    if batch is not None and not isinstance(batch, list):
        raise InputError("'salary_batch' must be a list of rows.")
    if data.get("monthly_gross_krw") is None:
        raise InputError("'monthly_gross_krw' is required for task net_salary (or provide 'salary_batch').")

    label = _optional_string(data, "label")
    context = {"label": label} if label is not None else {}
    return [
        {
            "tool": "korea_net_salary",
            "arguments": _salary_arguments(data, ""),
            "context": context,
        }
    ]


def _plan_income_tax(data: dict[str, Any]) -> list[dict[str, Any]]:
    mode = data.get("income_tax_mode")
    if mode not in ("year_end", "comprehensive"):
        raise InputError("'income_tax_mode' must be 'year_end' or 'comprehensive' for task income_tax.")
    args: dict[str, Any] = {"mode": mode}
    if mode == "year_end":
        args["annual_gross_krw"] = _number(data, "annual_gross_krw", required=True, minimum=0)
        dependents = _optional_int(data, "dependents", 1, 20)
        if dependents is not None:
            args["dependents"] = dependents
    else:
        args["taxable_income_krw"] = _number(data, "taxable_income_krw", required=True, minimum=0)
        tax_credit = _number(data, "tax_credit_krw", minimum=0)
        if tax_credit is not None:
            args["tax_credit_krw"] = tax_credit
    prepaid = _number(data, "prepaid_tax_krw", minimum=0)
    if prepaid is not None:
        args["prepaid_tax_krw"] = prepaid
    return [{"tool": "korea_income_tax", "arguments": args}]


def _plan_car_tax(data: dict[str, Any]) -> list[dict[str, Any]]:
    args: dict[str, Any] = {}
    vehicle_type = data.get("vehicle_type")
    if vehicle_type is not None:
        if vehicle_type not in ("ice", "ev"):
            raise InputError("'vehicle_type' must be 'ice' or 'ev'.")
        args["vehicle_type"] = vehicle_type
    if vehicle_type != "ev":
        args["displacement_cc"] = _number(data, "displacement_cc", required=True, minimum=0)
    first_registered_year = _optional_int(data, "first_registered_year", 1900, 2100)
    if first_registered_year is not None:
        args["first_registered_year"] = first_registered_year
    basis_year = _optional_int(data, "basis_year", 2000, 2100)
    if basis_year is not None:
        args["basis_year"] = basis_year
    return [{"tool": "korea_car_tax", "arguments": args}]


def build_plan(input_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn Actor input into an ordered list of MCP tool calls.

    Each plan unit is ``{"tool": <mcp tool name>, "arguments": {...}, "context": {...}}``.
    Raises InputError with a user-readable message when the input is invalid.
    """
    if input_data is None:
        input_data = {}
    if not isinstance(input_data, dict):
        raise InputError("Input must be a JSON object.")
    task = input_data.get("task") or "deadlines"
    if task not in TASKS:
        raise InputError(f"Unknown task '{task}'. Choose one of: {', '.join(TASKS)}.")
    if task == "deadlines":
        return _plan_deadlines(input_data)
    if task == "deadline_digest":
        return _plan_deadline_digest(input_data)
    if task == "benefit_match":
        return _plan_benefit_match(input_data)
    if task == "net_salary":
        return _plan_net_salary(input_data)
    if task == "income_tax":
        return _plan_income_tax(input_data)
    return _plan_car_tax(input_data)


def _net_salary_row(result: dict[str, Any], label: str | None = None) -> dict[str, Any]:
    insurance = result.get("insurance_monthly_krw")
    if not isinstance(insurance, dict):
        insurance = {}
    row: dict[str, Any] = {
        "kind": "net_salary",
        "label": label,
        "basis_year": result.get("basis_year"),
        "monthly_gross_krw": result.get("monthly_gross_krw"),
        "dependents": result.get("dependents"),
        "tax_free_meal_krw": result.get("tax_free_meal_krw"),
        "taxable_monthly_krw": result.get("taxable_monthly_krw"),
        "pension_krw": insurance.get("pension"),
        "health_krw": insurance.get("health"),
        "long_term_care_krw": insurance.get("long_term_care"),
        "employment_krw": insurance.get("employment"),
        "insurance_total_krw": insurance.get("total"),
        "income_tax_monthly_krw": result.get("income_tax_monthly_krw"),
        "local_tax_monthly_krw": result.get("local_tax_monthly_krw"),
        "total_deduction_monthly_krw": result.get("total_deduction_monthly_krw"),
        "net_monthly_krw": result.get("net_monthly_krw"),
        "note": result.get("note"),
    }
    net = result.get("net_monthly_krw")
    if _is_number(net):
        row["net_annual_krw"] = net * 12
    return row


def normalize_result(
    tool: str,
    result: dict[str, Any],
    context: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Convert one Korea Tools MCP tool result into flat dataset rows."""
    context = context or {}
    if not isinstance(result, dict):
        raise ValueError(f"Unexpected result for {tool}: not an object")

    if tool == "korea_deadlines":
        rows: list[dict[str, Any]] = []
        as_of = result.get("as_of")
        for item in result.get("items") or []:
            if not isinstance(item, dict):
                continue
            row: dict[str, Any] = {"kind": "deadline"}
            if as_of is not None:
                row["as_of"] = as_of
            row.update(item)
            rows.append(row)
        return rows

    if tool == "korea_benefit_match":
        rows = []
        as_of = result.get("as_of")
        for match in result.get("matches") or []:
            if not isinstance(match, dict):
                continue
            row = {"kind": "benefit_match"}
            if as_of is not None:
                row["as_of"] = as_of
            for key in ("profile", "interests", "age"):
                if result.get(key) is not None:
                    row[key] = result[key]
            row.update(match)
            rows.append(row)
        return rows

    if tool == "korea_net_salary":
        return [_net_salary_row(result, context.get("label"))]

    if tool == "korea_income_tax":
        return [{"kind": "income_tax", **result}]

    if tool == "korea_car_tax":
        return [{"kind": "car_tax", **result}]

    if tool == "korea_deadline_digest":
        return [{"kind": "deadline_digest", **result}]

    raise ValueError(f"Unknown tool: {tool}")

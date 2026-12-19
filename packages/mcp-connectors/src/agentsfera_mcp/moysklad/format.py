"""Compact views of MoySklad JSON API 1.2 objects returned by the MCP tools."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def format_employee(employee: dict[str, Any]) -> dict[str, Any]:
    """Current employee returned by moysklad_whoami."""
    data: dict[str, Any] = {"id": employee.get("id")}
    for key, source in (
        ("account_id", "accountId"),
        ("name", "name"),
        ("full_name", "fullName"),
        ("uid", "uid"),
        ("email", "email"),
        ("position", "position"),
        ("archived", "archived"),
    ):
        if employee.get(source) is not None:
            data[key] = employee[source]
    return data


def format_product(product: dict[str, Any]) -> dict[str, Any]:
    """Product card returned by moysklad_list_products."""
    data: dict[str, Any] = {"id": product.get("id"), "name": product.get("name")}
    for key, source in (("code", "code"), ("article", "article"), ("archived", "archived")):
        if product.get(source) is not None:
            data[key] = product[source]
    return data


def format_stock_row(row: dict[str, Any]) -> dict[str, Any]:
    """Stock balance row returned by moysklad_get_stock."""
    data: dict[str, Any] = {"id": row.get("id"), "name": row.get("name")}
    for key, source in (("code", "code"), ("article", "article"), ("archived", "archived")):
        if row.get(source) is not None:
            data[key] = row[source]
    for key, source in (
        ("stock", "stock"),
        ("reserve", "reserve"),
        ("in_transit", "inTransit"),
        ("stock_days", "stockDays"),
    ):
        if row.get(source) is not None:
            data[key] = row[source]
    uom = row.get("uom")
    if isinstance(uom, dict) and uom.get("name"):
        data["uom"] = uom["name"]
    return data


def format_counterparty(counterparty: dict[str, Any]) -> dict[str, Any]:
    """Counterparty card returned by moysklad_list_counterparties."""
    data: dict[str, Any] = {"id": counterparty.get("id"), "name": counterparty.get("name")}
    for key, source in (
        ("code", "code"),
        ("company_type", "companyType"),
        ("email", "email"),
        ("phone", "phone"),
        ("inn", "inn"),
        ("archived", "archived"),
    ):
        if counterparty.get(source) is not None:
            data[key] = counterparty[source]
    return data


def _format_page(
    payload: dict[str, Any],
    key: str,
    row_formatter: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    rows = payload.get("rows")
    items = [row_formatter(row) for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    result: dict[str, Any] = {"count": len(items)}
    total = meta.get("size")
    if _is_int(total):
        result["total"] = total
        offset = meta.get("offset")
        next_offset = (offset if _is_int(offset) else 0) + len(items)
        if next_offset < total:
            result["next_offset"] = next_offset
    result[key] = items
    return result


def format_products(payload: dict[str, Any]) -> dict[str, Any]:
    """Product page returned by moysklad_list_products."""
    return _format_page(payload, "products", format_product)


def format_stock(payload: dict[str, Any]) -> dict[str, Any]:
    """Stock page returned by moysklad_get_stock."""
    return _format_page(payload, "stock", format_stock_row)


def format_counterparties(payload: dict[str, Any]) -> dict[str, Any]:
    """Counterparty page returned by moysklad_list_counterparties."""
    return _format_page(payload, "counterparties", format_counterparty)

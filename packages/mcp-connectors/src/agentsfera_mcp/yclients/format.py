"""Compact views of YClients REST API v1 objects returned by the MCP tools."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _compact(item: dict[str, Any], fields: tuple[tuple[str, str], ...]) -> dict[str, Any]:
    data: dict[str, Any] = {"id": item.get("id")}
    for key, field in fields:
        value = item.get(field)
        if value is None or value == "":
            continue
        data[key] = value
    return data


def format_company(company: dict[str, Any]) -> dict[str, Any]:
    """Company returned by yclients_list_companies and yclients_get_company."""
    return _compact(
        company,
        (
            ("title", "title"),
            ("short_descr", "short_descr"),
            ("country", "country"),
            ("city", "city"),
            ("timezone_name", "timezone_name"),
            ("address", "address"),
            ("zip", "zip"),
            ("phone", "phone"),
            ("site", "site"),
            ("active", "active"),
            ("active_staff_count", "active_staff_count"),
            ("next_slot", "next_slot"),
        ),
    )


def format_staff(member: dict[str, Any]) -> dict[str, Any]:
    """Staff member returned by yclients_list_staff."""
    data: dict[str, Any] = {"id": member.get("id")}
    for key, field in (("name", "name"), ("specialization", "specialization")):
        value = member.get(field)
        if value is not None and value != "":
            data[key] = value
    position = member.get("position")
    if isinstance(position, dict) and position.get("title"):
        data["position"] = position["title"]
    for key, field in (
        ("fired", "fired"),
        ("hidden", "hidden"),
        ("status", "status"),
        ("is_online", "is_online"),
        ("is_bookable", "is_bookable"),
    ):
        value = member.get(field)
        if value is not None:
            data[key] = value
    return data


def format_service(service: dict[str, Any]) -> dict[str, Any]:
    """Service returned by yclients_list_services."""
    return _compact(
        service,
        (
            ("title", "title"),
            ("category_id", "category_id"),
            ("price_min", "price_min"),
            ("price_max", "price_max"),
            ("discount", "discount"),
            ("active", "active"),
            ("duration", "duration"),
            ("comment", "comment"),
            ("is_multi", "is_multi"),
        ),
    )


def format_record(record: dict[str, Any]) -> dict[str, Any]:
    """Record returned by yclients_list_records."""
    data = _compact(
        record,
        (
            ("company_id", "company_id"),
            ("staff_id", "staff_id"),
            ("datetime", "datetime"),
            ("seance_length", "seance_length"),
            ("attendance", "attendance"),
            ("confirmed", "confirmed"),
            ("paid_full", "paid_full"),
            ("online", "online"),
            ("comment", "comment"),
        ),
    )
    staff = record.get("staff")
    if isinstance(staff, dict) and staff.get("name"):
        data["staff"] = staff["name"]
    client = record.get("client")
    if isinstance(client, dict):
        client_view = {
            key: client.get(key)
            for key in ("id", "name", "phone")
            if client.get(key) not in (None, "")
        }
        if client_view:
            data["client"] = client_view
    services = record.get("services")
    if isinstance(services, list):
        data["services"] = [
            {key: service.get(key) for key in ("id", "title", "cost") if service.get(key) is not None}
            for service in services
            if isinstance(service, dict)
        ]
    return data


def _format_page(
    payload: dict[str, Any],
    key: str,
    row_formatter: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    data = payload.get("data")
    rows = [row_formatter(row) for row in data if isinstance(row, dict)] if isinstance(data, list) else []
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    result: dict[str, Any] = {"count": len(rows)}
    total = meta.get("total_count")
    if _is_int(total):
        result["total"] = total
    page = meta.get("page")
    if _is_int(page):
        result["page"] = page
    result[key] = rows
    return result


def format_companies(payload: dict[str, Any]) -> dict[str, Any]:
    """Company page returned by yclients_list_companies."""
    return _format_page(payload, "companies", format_company)


def format_staff_list(payload: dict[str, Any]) -> dict[str, Any]:
    """Staff page returned by yclients_list_staff."""
    return _format_page(payload, "staff", format_staff)


def format_services(payload: dict[str, Any]) -> dict[str, Any]:
    """Service page returned by yclients_list_services."""
    return _format_page(payload, "services", format_service)


def format_records(payload: dict[str, Any]) -> dict[str, Any]:
    """Record page returned by yclients_list_records."""
    return _format_page(payload, "records", format_record)

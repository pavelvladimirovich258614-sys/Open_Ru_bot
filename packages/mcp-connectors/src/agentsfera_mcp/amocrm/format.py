"""Compact views of amoCRM API v4 objects returned by the MCP tools."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def format_account(account: dict[str, Any]) -> dict[str, Any]:
    """Account returned by amocrm_get_account."""
    data: dict[str, Any] = {"id": account.get("id")}
    for key, source in (
        ("name", "name"),
        ("subdomain", "subdomain"),
        ("current_user_id", "current_user_id"),
        ("country", "country"),
        ("customers_mode", "customers_mode"),
        ("is_unsorted_on", "is_unsorted_on"),
        ("is_loss_reason_enabled", "is_loss_reason_enabled"),
        ("is_technical_account", "is_technical_account"),
    ):
        if account.get(source) is not None:
            data[key] = account[source]
    return data


def _tag_names(entity: dict[str, Any]) -> list[str]:
    embedded = entity.get("_embedded")
    tags = embedded.get("tags") if isinstance(embedded, dict) else None
    if not isinstance(tags, list):
        return []
    return [str(tag["name"]) for tag in tags if isinstance(tag, dict) and tag.get("name")]


def _lead_ref(lead: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {"id": lead.get("id")}
    for key, source in (
        ("name", "name"),
        ("price", "price"),
        ("responsible_user_id", "responsible_user_id"),
        ("status_id", "status_id"),
        ("pipeline_id", "pipeline_id"),
        ("created_at", "created_at"),
        ("updated_at", "updated_at"),
        ("closed_at", "closed_at"),
        ("is_deleted", "is_deleted"),
    ):
        if lead.get(source) is not None:
            data[key] = lead[source]
    tags = _tag_names(lead)
    if tags:
        data["tags"] = tags
    return data


def format_lead(lead: dict[str, Any]) -> dict[str, Any]:
    """Lead card returned by amocrm_get_lead."""
    data = _lead_ref(lead)
    for key, source in (
        ("group_id", "group_id"),
        ("loss_reason_id", "loss_reason_id"),
        ("source_id", "source_id"),
        ("created_by", "created_by"),
        ("updated_by", "updated_by"),
    ):
        if lead.get(source) is not None:
            data[key] = lead[source]
    return data


def _format_page(
    payload: dict[str, Any],
    key: str,
    item_formatter: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    embedded = payload.get("_embedded")
    raw = embedded.get(key) if isinstance(embedded, dict) else None
    rows = raw if isinstance(raw, list) else []
    items = [item_formatter(item) for item in rows if isinstance(item, dict)]
    links = payload.get("_links")
    next_link = links.get("next") if isinstance(links, dict) else None
    result: dict[str, Any] = {"count": len(items)}
    page = payload.get("_page")
    if _is_int(page):
        result["page"] = page
    result["has_more"] = next_link is not None
    result[key] = items
    return result


def format_lead_list(payload: dict[str, Any]) -> dict[str, Any]:
    """Lead page returned by amocrm_list_leads."""
    return _format_page(payload, "leads", _lead_ref)


def format_contact_list(payload: dict[str, Any]) -> dict[str, Any]:
    """Contact page returned by amocrm_list_contacts."""
    return _format_page(payload, "contacts", _contact_ref)


def _contact_ref(contact: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {"id": contact.get("id")}
    for key, source in (
        ("name", "name"),
        ("first_name", "first_name"),
        ("last_name", "last_name"),
        ("responsible_user_id", "responsible_user_id"),
        ("created_at", "created_at"),
        ("updated_at", "updated_at"),
    ):
        if contact.get(source) is not None and contact[source] != "":
            data[key] = contact[source]
    embedded = contact.get("_embedded")
    companies = embedded.get("companies") if isinstance(embedded, dict) else None
    if isinstance(companies, list):
        company = next((item for item in companies if isinstance(item, dict) and item.get("id") is not None), None)
        if company is not None:
            data["company_id"] = company["id"]
    return data


def _format_status(status: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {"id": status.get("id")}
    for key, source in (
        ("name", "name"),
        ("sort", "sort"),
        ("color", "color"),
        ("type", "type"),
        ("is_editable", "is_editable"),
    ):
        if status.get(source) is not None:
            data[key] = status[source]
    return data


def format_pipelines(payload: dict[str, Any]) -> dict[str, Any]:
    """Pipeline list returned by amocrm_list_pipelines."""
    embedded = payload.get("_embedded")
    raw = embedded.get("pipelines") if isinstance(embedded, dict) else None
    pipelines: list[dict[str, Any]] = []
    for pipeline in raw if isinstance(raw, list) else []:
        if not isinstance(pipeline, dict):
            continue
        entry: dict[str, Any] = {"id": pipeline.get("id")}
        for key, source in (
            ("name", "name"),
            ("sort", "sort"),
            ("is_main", "is_main"),
            ("is_unsorted_on", "is_unsorted_on"),
            ("is_archive", "is_archive"),
        ):
            if pipeline.get(source) is not None:
                entry[key] = pipeline[source]
        inner = pipeline.get("_embedded")
        statuses = inner.get("statuses") if isinstance(inner, dict) else None
        entry["statuses"] = [
            _format_status(status) for status in statuses if isinstance(status, dict)
        ] if isinstance(statuses, list) else []
        pipelines.append(entry)
    result: dict[str, Any] = {"count": len(pipelines)}
    total = payload.get("_total_items")
    if _is_int(total):
        result["total"] = total
    result["pipelines"] = pipelines
    return result

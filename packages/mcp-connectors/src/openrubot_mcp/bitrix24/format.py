"""Compact views of Bitrix24 REST objects returned by the MCP tools."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

COMMENT_LIMIT = 300


def _clip(text: str, limit: int = COMMENT_LIMIT) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def format_profile(profile: dict[str, Any]) -> dict[str, Any]:
    """Webhook user profile returned by bitrix24_get_profile."""
    data: dict[str, Any] = {"id": profile.get("ID")}
    for key, source in (
        ("admin", "ADMIN"),
        ("name", "NAME"),
        ("last_name", "LAST_NAME"),
        ("time_zone", "TIME_ZONE"),
    ):
        if profile.get(source) is not None:
            data[key] = profile[source]
    return data


def _deal_ref(deal: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {"id": deal.get("ID")}
    for key, source in (
        ("title", "TITLE"),
        ("stage_id", "STAGE_ID"),
        ("category_id", "CATEGORY_ID"),
        ("opportunity", "OPPORTUNITY"),
        ("currency_id", "CURRENCY_ID"),
        ("assigned_by_id", "ASSIGNED_BY_ID"),
        ("date_create", "DATE_CREATE"),
    ):
        if deal.get(source) is not None:
            data[key] = deal[source]
    return data


def format_deal(deal: dict[str, Any]) -> dict[str, Any]:
    """Deal card returned by bitrix24_get_deal."""
    data = _deal_ref(deal)
    for key, source in (
        ("company_id", "COMPANY_ID"),
        ("contact_id", "CONTACT_ID"),
        ("source_id", "SOURCE_ID"),
        ("closed", "CLOSED"),
        ("date_modify", "DATE_MODIFY"),
    ):
        if deal.get(source) is not None:
            data[key] = deal[source]
    if deal.get("COMMENTS"):
        data["comments"] = _clip(str(deal["COMMENTS"]))
    return data


def _task_ref(task: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {"id": task.get("id")}
    for key, source in (
        ("title", "title"),
        ("status", "status"),
        ("deadline", "deadline"),
        ("created_date", "createdDate"),
        ("responsible_id", "responsibleId"),
        ("priority", "priority"),
    ):
        if task.get(source) is not None:
            data[key] = task[source]
    return data


def _format_page(
    data: dict[str, Any],
    key: str,
    item_formatter: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    items = [item_formatter(item) for item in data["items"]]
    result: dict[str, Any] = {"count": len(items)}
    total = data.get("total")
    if isinstance(total, int) and not isinstance(total, bool):
        result["total"] = total
        result["has_more"] = total > len(items)
    else:
        result["has_more"] = data.get("next") is not None
    result[key] = items
    return result


def format_deal_list(data: dict[str, Any]) -> dict[str, Any]:
    """Deal page returned by bitrix24_list_deals."""
    return _format_page(data, "deals", _deal_ref)


def format_task_list(data: dict[str, Any]) -> dict[str, Any]:
    """Task page returned by bitrix24_list_tasks."""
    return _format_page(data, "tasks", _task_ref)


def format_lead(lead_id: int) -> dict[str, Any]:
    """Created lead reference returned by bitrix24_create_lead."""
    return {"id": lead_id}

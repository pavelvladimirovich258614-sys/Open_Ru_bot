"""Compact views of Yandex Tracker API v3 objects returned by the MCP tools."""

from __future__ import annotations

from typing import Any

DESCRIPTION_LIMIT = 500
QUEUE_DESCRIPTION_LIMIT = 200


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _display(value: Any) -> Any:
    if not isinstance(value, dict):
        return None
    for key in ("display", "key", "id"):
        item = value.get(key)
        if item is not None and item != "":
            return item
    return None


def _key_or_display(value: Any) -> Any:
    if not isinstance(value, dict):
        return None
    for key in ("key", "display", "id"):
        item = value.get(key)
        if item is not None and item != "":
            return item
    return None


def format_myself(myself: dict[str, Any]) -> dict[str, Any]:
    """Current user returned by yandex_tracker_get_myself."""
    data: dict[str, Any] = {}
    for key, source in (
        ("uid", "uid"),
        ("login", "login"),
        ("display", "display"),
        ("email", "email"),
        ("first_name", "firstName"),
        ("last_name", "lastName"),
        ("admin", "admin"),
        ("has_license", "hasLicense"),
        ("dismissed", "dismissed"),
    ):
        if myself.get(source) is not None:
            data[key] = myself[source]
    organization = myself.get("organizationInfo")
    if isinstance(organization, dict) and organization.get("name"):
        data["organization"] = organization["name"]
    return data


def format_issue_ref(issue: dict[str, Any]) -> dict[str, Any]:
    """Issue row returned by yandex_tracker_list_issues."""
    data: dict[str, Any] = {"key": issue.get("key")}
    if issue.get("summary") is not None:
        data["summary"] = issue["summary"]
    for key, field in (
        ("status", "status"),
        ("queue", "queue"),
        ("type", "type"),
        ("priority", "priority"),
        ("assignee", "assignee"),
    ):
        value = _key_or_display(issue.get(field)) if field == "queue" else _display(issue.get(field))
        if value is not None:
            data[key] = value
    if issue.get("updatedAt") is not None:
        data["updated_at"] = issue["updatedAt"]
    if issue.get("createdAt") is not None:
        data["created_at"] = issue["createdAt"]
    return data


def format_issue(issue: dict[str, Any]) -> dict[str, Any]:
    """Issue card returned by yandex_tracker_get_issue and yandex_tracker_create_issue."""
    data: dict[str, Any] = {"key": issue.get("key")}
    if issue.get("id") is not None:
        data["id"] = issue["id"]
    if issue.get("summary") is not None:
        data["summary"] = issue["summary"]
    for key, field in (
        ("status", "status"),
        ("queue", "queue"),
        ("type", "type"),
        ("priority", "priority"),
        ("assignee", "assignee"),
    ):
        value = _key_or_display(issue.get(field)) if field == "queue" else _display(issue.get(field))
        if value is not None:
            data[key] = value
    parent = issue.get("parent")
    if isinstance(parent, dict) and parent.get("key"):
        data["parent"] = parent["key"]
    creator = _display(issue.get("createdBy"))
    if creator is not None:
        data["created_by"] = creator
    if issue.get("createdAt") is not None:
        data["created_at"] = issue["createdAt"]
    if issue.get("updatedAt") is not None:
        data["updated_at"] = issue["updatedAt"]
    tags = issue.get("tags")
    if isinstance(tags, list) and tags:
        data["tags"] = tags
    description = issue.get("description")
    if isinstance(description, str) and description.strip():
        data["description"] = _clip(description, DESCRIPTION_LIMIT)
    return data


def _page_meta(result: dict[str, Any], data: dict[str, Any]) -> None:
    page = data.get("page")
    if _is_int(page):
        result["page"] = page
    total = data.get("total")
    if _is_int(total):
        result["total"] = total
    pages = data.get("pages")
    if _is_int(pages):
        result["pages"] = pages
        result["has_more"] = page < pages if _is_int(page) else False


def format_issue_list(data: dict[str, Any]) -> dict[str, Any]:
    """Issue page returned by yandex_tracker_list_issues."""
    issues = [format_issue_ref(item) for item in data["items"]]
    result: dict[str, Any] = {"count": len(issues)}
    _page_meta(result, data)
    result["issues"] = issues
    return result


def format_queue_list(data: dict[str, Any]) -> dict[str, Any]:
    """Queue page returned by yandex_tracker_list_queues."""
    queues: list[dict[str, Any]] = []
    for queue in data["items"]:
        entry: dict[str, Any] = {"key": queue.get("key")}
        for key, source in (("id", "id"), ("name", "name")):
            if queue.get(source) is not None:
                entry[key] = queue[source]
        description = queue.get("description")
        if isinstance(description, str) and description.strip():
            entry["description"] = _clip(description, QUEUE_DESCRIPTION_LIMIT)
        lead = _display(queue.get("lead"))
        if lead is not None:
            entry["lead"] = lead
        queues.append(entry)
    result: dict[str, Any] = {"count": len(queues)}
    _page_meta(result, data)
    result["queues"] = queues
    return result

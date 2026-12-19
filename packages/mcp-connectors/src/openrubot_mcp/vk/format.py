"""Compact views of VK API objects returned by the MCP tools."""

from __future__ import annotations

from typing import Any


def _city(value: Any) -> Any:
    if isinstance(value, dict):
        city = {key: value[key] for key in ("id", "title") if value.get(key) is not None}
        return city or None
    return value


def format_user(user: dict[str, Any]) -> dict[str, Any]:
    """User card returned by vk_get_me and vk_get_user."""
    data: dict[str, Any] = {"id": user.get("id")}
    for key in ("first_name", "last_name", "screen_name"):
        if user.get(key) is not None:
            data[key] = user[key]
    city = _city(user.get("city"))
    if city is not None:
        data["city"] = city
    for key in ("is_closed", "verified", "deactivated"):
        if user.get(key) is not None:
            data[key] = user[key]
    return data


def format_users(users: list[dict[str, Any]]) -> dict[str, Any]:
    """User list returned by vk_get_user."""
    items = [format_user(user) for user in users]
    return {"count": len(items), "users": items}


def format_group(group: dict[str, Any]) -> dict[str, Any]:
    """Community card returned by vk_get_group."""
    data: dict[str, Any] = {"id": group.get("id")}
    for key in ("name", "screen_name", "type", "members_count", "description", "status", "site", "verified", "is_closed"):
        if group.get(key) is not None:
            data[key] = group[key]
    city = _city(group.get("city"))
    if city is not None:
        data["city"] = city
    return data


def format_sent_message(message_id: int, *, peer_id: int | None = None, user_id: int | None = None) -> dict[str, Any]:
    """Sent message reference returned by vk_send_message."""
    data: dict[str, Any] = {"message_id": message_id}
    if peer_id is not None:
        data["peer_id"] = peer_id
    if user_id is not None:
        data["user_id"] = user_id
    return data

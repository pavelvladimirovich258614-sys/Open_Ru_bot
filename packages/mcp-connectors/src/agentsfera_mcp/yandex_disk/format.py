"""Compact views of Yandex Disk REST API objects returned by the MCP tools."""

from __future__ import annotations

from typing import Any


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def format_disk(payload: dict[str, Any]) -> dict[str, Any]:
    """Disk capacity returned by yandex_disk_get_disk_info."""
    data: dict[str, Any] = {
        "total_space": payload.get("total_space"),
        "used_space": payload.get("used_space"),
        "trash_size": payload.get("trash_size"),
    }
    total = payload.get("total_space")
    used = payload.get("used_space")
    if _is_int(total) and _is_int(used) and total >= used:
        data["free_space"] = total - used
    folders = payload.get("system_folders")
    if isinstance(folders, dict):
        data["system_folders"] = {
            key: value for key, value in folders.items() if isinstance(key, str) and isinstance(value, str)
        }
    user = payload.get("user")
    if isinstance(user, dict):
        data["user"] = {
            key: user[source]
            for key, source in (("login", "login"), ("display_name", "display_name"), ("uid", "uid"))
            if user.get(source) is not None
        }
    for key in ("unlimited_autoupload_enabled", "max_file_size"):
        if payload.get(key) is not None:
            data[key] = payload[key]
    return data


def format_resource(resource: dict[str, Any]) -> dict[str, Any]:
    """Compact file or folder entry used by the Yandex Disk tools."""
    data: dict[str, Any] = {
        "path": resource.get("path"),
        "name": resource.get("name"),
        "type": resource.get("type"),
    }
    for key, source in (
        ("size", "size"),
        ("created", "created"),
        ("modified", "modified"),
        ("mime_type", "mime_type"),
        ("media_type", "media_type"),
        ("md5", "md5"),
    ):
        if resource.get(source) is not None:
            data[key] = resource[source]
    return data


def format_resource_meta(payload: dict[str, Any]) -> dict[str, Any]:
    """Resource metadata returned by yandex_disk_get_resource_meta; folder contents are not included."""
    data = format_resource(payload)
    if isinstance(payload.get("custom_properties"), dict):
        data["custom_properties"] = payload["custom_properties"]
    if isinstance(payload.get("public_url"), str):
        data["public_url"] = payload["public_url"]
    return data


def format_listing(payload: dict[str, Any]) -> dict[str, Any]:
    """Folder page returned by yandex_disk_list."""
    embedded = payload.get("_embedded")
    raw_items = embedded.get("items") if isinstance(embedded, dict) else []
    items = (
        [format_resource(item) for item in raw_items if isinstance(item, dict)]
        if isinstance(raw_items, list)
        else []
    )
    result: dict[str, Any] = {"path": payload.get("path"), "count": len(items)}
    total = embedded.get("total") if isinstance(embedded, dict) else None
    offset = embedded.get("offset") if isinstance(embedded, dict) else 0
    limit = embedded.get("limit") if isinstance(embedded, dict) else None
    if _is_int(total):
        result["total"] = total
    if _is_int(limit):
        result["limit"] = limit
    current = offset if _is_int(offset) else 0
    result["offset"] = current
    if _is_int(total) and current + len(items) < total:
        result["next_offset"] = current + len(items)
    result["items"] = items
    return result


def format_download_link(payload: dict[str, Any]) -> dict[str, Any]:
    """Temporary download link returned by yandex_disk_get_download_link."""
    data: dict[str, Any] = {"href": payload.get("href")}
    for key in ("method", "templated"):
        if payload.get(key) is not None:
            data[key] = payload[key]
    return data

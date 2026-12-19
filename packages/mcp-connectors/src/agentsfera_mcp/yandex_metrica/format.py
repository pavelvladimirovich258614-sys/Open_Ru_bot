"""Compact views of Yandex Metrica API objects returned by the MCP tools."""

from __future__ import annotations

from typing import Any


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _site(counter: dict[str, Any]) -> str | None:
    site = counter.get("site")
    if isinstance(site, str) and site:
        return site
    site2 = counter.get("site2")
    if isinstance(site2, dict):
        nested = site2.get("site")
        if isinstance(nested, str) and nested:
            return nested
    return None


def format_counter(counter: dict[str, Any]) -> dict[str, Any]:
    """Counter card used by yandex_metrica_get_counter and yandex_metrica_list_counters."""
    data: dict[str, Any] = {"id": counter.get("id"), "name": counter.get("name")}
    site = _site(counter)
    if site is not None:
        data["site"] = site
    for key, source in (
        ("status", "status"),
        ("type", "type"),
        ("permission", "permission"),
        ("owner_login", "owner_login"),
        ("time_zone_name", "time_zone_name"),
        ("create_time", "create_time"),
    ):
        if counter.get(source) is not None:
            data[key] = counter[source]
    return data


def format_counter_info(payload: dict[str, Any]) -> dict[str, Any]:
    """Counter returned by yandex_metrica_get_counter."""
    return format_counter(payload["counter"])


def format_counters(payload: dict[str, Any]) -> dict[str, Any]:
    """Counter page returned by yandex_metrica_list_counters."""
    raw = payload.get("counters")
    counters = [format_counter(counter) for counter in raw if isinstance(counter, dict)] if isinstance(raw, list) else []
    result: dict[str, Any] = {"count": len(counters)}
    total = payload.get("rows")
    if _is_int(total):
        result["total"] = total
    result["counters"] = counters
    return result


def format_goal(goal: dict[str, Any]) -> dict[str, Any]:
    """Goal returned by yandex_metrica_list_goals."""
    data: dict[str, Any] = {"id": goal.get("id"), "name": goal.get("name"), "type": goal.get("type")}
    if goal.get("status") is not None:
        data["status"] = goal["status"]
    if goal.get("goal_source") is not None:
        data["goal_source"] = goal["goal_source"]
    if goal.get("is_favorite") is not None:
        data["is_favorite"] = bool(goal["is_favorite"])
    if goal.get("default_price") is not None:
        data["default_price"] = goal["default_price"]
    if isinstance(goal.get("conditions"), list):
        data["conditions"] = goal["conditions"]
    if isinstance(goal.get("steps"), list):
        data["steps"] = goal["steps"]
    return data


def format_goals(payload: dict[str, Any]) -> dict[str, Any]:
    """Goal list returned by yandex_metrica_list_goals."""
    raw = payload.get("goals")
    goals = [format_goal(goal) for goal in raw if isinstance(goal, dict)] if isinstance(raw, list) else []
    return {"count": len(goals), "goals": goals}


def _format_dimension(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {"name": value}
    data: dict[str, Any] = {"name": value.get("name")}
    if value.get("id") is not None:
        data["id"] = value["id"]
    return data


def _format_stats_row(row: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    dimensions = row.get("dimensions")
    if isinstance(dimensions, list) and dimensions:
        data["dimensions"] = [_format_dimension(item) for item in dimensions]
    metrics = row.get("metrics")
    if isinstance(metrics, list):
        data["metrics"] = metrics
    return data


def format_stats(payload: dict[str, Any]) -> dict[str, Any]:
    """Report table returned by yandex_metrica_get_stats."""
    raw_rows = payload.get("data")
    rows = [_format_stats_row(row) for row in raw_rows if isinstance(row, dict)] if isinstance(raw_rows, list) else []
    result: dict[str, Any] = {"count": len(rows)}
    if _is_int(payload.get("total_rows")):
        result["total_rows"] = payload["total_rows"]
    query = payload.get("query")
    if isinstance(query, dict):
        for key in ("date1", "date2"):
            if isinstance(query.get(key), str):
                result[key] = query[key]
    for key in ("sampled", "contains_sensitive_data"):
        if isinstance(payload.get(key), bool):
            result[key] = payload[key]
    share = payload.get("sample_share")
    if isinstance(share, (int, float)) and not isinstance(share, bool):
        result["sample_share"] = share
    if isinstance(payload.get("totals"), list):
        result["totals"] = payload["totals"]
    result["rows"] = rows
    return result

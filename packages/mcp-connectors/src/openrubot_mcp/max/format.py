"""Compact views of MAX Bot API objects returned by the MCP tools."""

from __future__ import annotations

from typing import Any

SUMMARY_LIMIT = 120


def format_bot(me: dict[str, Any]) -> dict[str, Any]:
    """Bot profile returned by max_get_me."""
    data: dict[str, Any] = {"user_id": me.get("user_id")}
    for key in ("first_name", "username", "is_bot", "last_activity_time"):
        if me.get(key) is not None:
            data[key] = me[key]
    if me.get("description"):
        data["description"] = me["description"]
    return data


def _clip(text: str, limit: int = SUMMARY_LIMIT) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _user_ref(user: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {"user_id": user.get("user_id")}
    for key in ("first_name", "last_name", "username", "is_bot"):
        if user.get(key) is not None:
            data[key] = user[key]
    return data


def _user_name(user: dict[str, Any]) -> str:
    name = " ".join(str(part) for part in (user.get("first_name"), user.get("last_name")) if part)
    return name or str(user.get("username") or "unknown user")


def format_chat(chat: dict[str, Any]) -> dict[str, Any]:
    """Chat or channel card returned by max_get_chat."""
    data: dict[str, Any] = {"chat_id": chat.get("chat_id")}
    for key in ("type", "status", "title", "participants_count", "owner_id", "is_public", "link", "description"):
        if chat.get(key) is not None:
            data[key] = chat[key]
    dialog_user = chat.get("dialog_with_user")
    if isinstance(dialog_user, dict):
        data["dialog_with_user"] = _user_ref(dialog_user)
    return data


def format_members(payload: dict[str, Any]) -> dict[str, Any]:
    """Member list returned by max_get_chat_members, with marker for the next page."""
    items: list[dict[str, Any]] = []
    for member in payload.get("members", []):
        if not isinstance(member, dict):
            continue
        item = _user_ref(member)
        for key in ("is_admin", "is_owner"):
            if member.get(key) is not None:
                item[key] = member[key]
        items.append(item)
    data: dict[str, Any] = {"count": len(items), "members": items}
    if payload.get("marker") is not None:
        data["marker"] = payload["marker"]
    return data


def format_message(message: dict[str, Any]) -> dict[str, Any]:
    """Sent message reference returned by max_send_message."""
    data: dict[str, Any] = {}
    body = message.get("body") if isinstance(message.get("body"), dict) else {}
    if body.get("mid") is not None:
        data["mid"] = body["mid"]
    if body.get("seq") is not None:
        data["seq"] = body["seq"]
    recipient = message.get("recipient")
    if isinstance(recipient, dict):
        ref = {key: recipient[key] for key in ("chat_id", "chat_type", "user_id") if recipient.get(key) is not None}
        if ref:
            data["recipient"] = ref
    if message.get("timestamp") is not None:
        data["timestamp"] = message["timestamp"]
    return data


def _message_text(message: dict[str, Any]) -> str:
    body = message.get("body") if isinstance(message.get("body"), dict) else {}
    text = body.get("text")
    if text:
        return str(text)
    attachments = body.get("attachments")
    if isinstance(attachments, list) and attachments:
        return "[attachment]"
    return "[non-text message]"


def _summarize_payload(kind: str, update: dict[str, Any]) -> str | None:
    if kind == "message_created":
        message = update.get("message")
        if not isinstance(message, dict):
            return None
        sender = message.get("sender")
        who = _user_name(sender) if isinstance(sender, dict) else "unknown user"
        return _clip(f"{who}: {_message_text(message)}")
    if kind == "message_callback":
        callback = update.get("callback")
        if not isinstance(callback, dict):
            return None
        sender = callback.get("user")
        who = _user_name(sender) if isinstance(sender, dict) else "unknown user"
        payload = callback.get("payload") or ""
        return _clip(f"callback from {who}: {payload}".rstrip(": "))
    if kind == "bot_started":
        user = update.get("user")
        who = _user_name(user) if isinstance(user, dict) else "unknown user"
        return _clip(f"bot started by {who}")
    if kind in {"bot_added", "bot_removed"}:
        action = "added to" if kind == "bot_added" else "removed from"
        target = "channel" if update.get("is_channel") else "chat"
        chat_id = update.get("chat_id")
        suffix = f" {chat_id}" if chat_id is not None else ""
        return _clip(f"bot {action} {target}{suffix}")
    if kind == "chat_title_changed" and update.get("title"):
        return _clip(f"chat title changed to {update['title']}")
    return None


def summarize_update(update: dict[str, Any]) -> dict[str, Any]:
    """One-line summary of a MAX update."""
    kind = str(update.get("update_type") or "unknown")
    item: dict[str, Any] = {"type": kind}
    if update.get("timestamp") is not None:
        item["timestamp"] = update["timestamp"]
    if update.get("chat_id") is not None:
        item["chat_id"] = update["chat_id"]
    summary = _summarize_payload(kind, update)
    if summary:
        item["summary"] = summary
    return item


def format_updates(payload: dict[str, Any]) -> dict[str, Any]:
    """Update list returned by max_get_updates, with the marker for the next poll."""
    updates = [update for update in payload.get("updates", []) if isinstance(update, dict)]
    items = [summarize_update(update) for update in updates]
    data: dict[str, Any] = {"count": len(items), "updates": items}
    if payload.get("marker") is not None:
        data["marker"] = payload["marker"]
    return data

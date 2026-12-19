"""Compact views of Telegram API objects returned by the MCP tools."""

from __future__ import annotations

from typing import Any

SUMMARY_LIMIT = 120

_MESSAGE_KINDS = frozenset(
    {
        "message",
        "edited_message",
        "channel_post",
        "edited_channel_post",
        "business_message",
        "edited_business_message",
    }
)

_MEDIA_FIELDS = (
    "photo",
    "document",
    "video",
    "audio",
    "voice",
    "video_note",
    "sticker",
    "animation",
    "contact",
    "location",
    "venue",
    "poll",
    "dice",
)


def format_bot(me: dict[str, Any]) -> dict[str, Any]:
    """Bot profile returned by telegram_get_me."""
    data: dict[str, Any] = {"id": me.get("id"), "is_bot": me.get("is_bot")}
    for key in ("first_name", "username"):
        if me.get(key):
            data[key] = me[key]
    for key in ("can_join_groups", "can_read_all_group_messages"):
        if key in me:
            data[key] = me[key]
    return data


def _chat_ref(chat: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {"id": chat.get("id")}
    if chat.get("type"):
        data["type"] = chat["type"]
    for key in ("title", "username"):
        if chat.get(key):
            data[key] = chat[key]
    return data


def format_chat(chat: dict[str, Any]) -> dict[str, Any]:
    """Chat card returned by telegram_get_chat."""
    data = _chat_ref(chat)
    for key in ("first_name", "last_name"):
        if chat.get(key):
            data[key] = chat[key]
    return data


def format_message(message: dict[str, Any]) -> dict[str, Any]:
    """Sent message reference returned by telegram_send_message."""
    data: dict[str, Any] = {"message_id": message.get("message_id")}
    chat = message.get("chat")
    if isinstance(chat, dict):
        data["chat"] = _chat_ref(chat)
    if message.get("date") is not None:
        data["date"] = message["date"]
    return data


def _clip(text: str, limit: int = SUMMARY_LIMIT) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _user_name(user: dict[str, Any]) -> str:
    if user.get("username"):
        return f"@{user['username']}"
    name = " ".join(str(part) for part in (user.get("first_name"), user.get("last_name")) if part)
    return name or "unknown user"


def _chat_label(chat: dict[str, Any]) -> str:
    if chat.get("title"):
        return str(chat["title"])
    if chat.get("username"):
        return f"@{chat['username']}"
    if chat.get("id") is not None:
        return f"chat {chat['id']}"
    return "unknown chat"


def _message_text(message: dict[str, Any]) -> str:
    text = message.get("text") or message.get("caption")
    if text:
        return str(text)
    media = next((name for name in _MEDIA_FIELDS if name in message), None)
    return f"[{media}]" if media else "[non-text message]"


def _summarize_payload(kind: str, payload: dict[str, Any]) -> str | None:
    if kind in _MESSAGE_KINDS:
        sender = payload.get("from")
        chat = payload.get("chat") or {}
        who = _user_name(sender) if isinstance(sender, dict) else _chat_label(chat)
        return _clip(f"{who} in {_chat_label(chat)}: {_message_text(payload)}")
    if kind == "callback_query":
        sender = payload.get("from")
        who = _user_name(sender) if isinstance(sender, dict) else "unknown user"
        data = payload.get("data") or ""
        return _clip(f"callback from {who}: {data}".rstrip(": "))
    if kind in {"my_chat_member", "chat_member"}:
        chat = payload.get("chat") or {}
        member = payload.get("new_chat_member") or {}
        status = member.get("status") if isinstance(member, dict) else None
        who = _user_name(payload.get("from") or {})
        return _clip(f"{who} membership in {_chat_label(chat)}: {status or 'unknown'}")
    return None


def summarize_update(update: dict[str, Any]) -> dict[str, Any]:
    """One-line summary of a Telegram update."""
    update_id = update.get("update_id")
    kind = next((key for key in update if key != "update_id"), "unknown")
    payload = update.get(kind)
    item: dict[str, Any] = {"update_id": update_id, "kind": kind}
    if isinstance(payload, dict):
        summary = _summarize_payload(kind, payload)
        if summary:
            item["summary"] = summary
    return item


def format_updates(updates: list[dict[str, Any]]) -> dict[str, Any]:
    """Update list returned by telegram_get_updates, with next_offset for the following poll."""
    items = [summarize_update(update) for update in updates]
    data: dict[str, Any] = {"count": len(items), "updates": items}
    ids = [item["update_id"] for item in items if isinstance(item.get("update_id"), int)]
    if ids:
        data["next_offset"] = max(ids) + 1
    return data

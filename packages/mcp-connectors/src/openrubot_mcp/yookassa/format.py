"""Compact views of YooKassa API v3 objects returned by the MCP tools."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def _money(value: Any) -> str | None:
    if not isinstance(value, dict):
        return None
    amount = value.get("value")
    currency = value.get("currency")
    if isinstance(amount, str) and amount and isinstance(currency, str) and currency:
        return f"{amount} {currency}"
    return None


def _payment_method(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    data: dict[str, Any] = {}
    for key, source in (("type", "type"), ("title", "title"), ("saved", "saved")):
        if value.get(source) is not None:
            data[key] = value[source]
    card = value.get("card")
    if isinstance(card, dict):
        for key, source in (("card_last4", "last4"), ("card_type", "card_type")):
            if card.get(source) is not None:
                data[key] = card[source]
    return data or None


def _cancellation_details(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    data: dict[str, Any] = {}
    for key in ("party", "reason"):
        if value.get(key) is not None:
            data[key] = value[key]
    return data


def _metadata(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) and value else {}


def format_payment(payment: dict[str, Any]) -> dict[str, Any]:
    """Payment returned by yookassa_get_payment and yookassa_list_payments."""
    data: dict[str, Any] = {"id": payment.get("id"), "status": payment.get("status")}
    amount = _money(payment.get("amount"))
    if amount:
        data["amount"] = amount
    for key in ("income_amount", "refunded_amount"):
        money = _money(payment.get(key))
        if money:
            data[key] = money
    for key in (
        "paid",
        "test",
        "refundable",
        "description",
        "created_at",
        "captured_at",
        "expires_at",
        "receipt_registration",
    ):
        if payment.get(key) is not None:
            data[key] = payment[key]
    method = _payment_method(payment.get("payment_method"))
    if method:
        data["payment_method"] = method
    cancellation = _cancellation_details(payment.get("cancellation_details"))
    if cancellation:
        data["cancellation_details"] = cancellation
    metadata = _metadata(payment.get("metadata"))
    if metadata:
        data["metadata"] = metadata
    return data


def format_refund(refund: dict[str, Any]) -> dict[str, Any]:
    """Refund returned by yookassa_get_refund and yookassa_list_refunds."""
    data: dict[str, Any] = {
        "id": refund.get("id"),
        "payment_id": refund.get("payment_id"),
        "status": refund.get("status"),
    }
    amount = _money(refund.get("amount"))
    if amount:
        data["amount"] = amount
    for key in ("description", "created_at", "receipt_registration"):
        if refund.get(key) is not None:
            data[key] = refund[key]
    cancellation = _cancellation_details(refund.get("cancellation_details"))
    if cancellation:
        data["cancellation_details"] = cancellation
    metadata = _metadata(refund.get("metadata"))
    if metadata:
        data["metadata"] = metadata
    return data


def _format_page(
    payload: dict[str, Any],
    key: str,
    row_formatter: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    items = payload.get("items")
    rows = [row_formatter(item) for item in items if isinstance(item, dict)] if isinstance(items, list) else []
    result: dict[str, Any] = {"count": len(rows)}
    cursor = payload.get("next_cursor")
    if isinstance(cursor, str) and cursor:
        result["next_cursor"] = cursor
    result[key] = rows
    return result


def format_payment_page(payload: dict[str, Any]) -> dict[str, Any]:
    """Payment page returned by yookassa_list_payments."""
    return _format_page(payload, "payments", format_payment)


def format_refund_page(payload: dict[str, Any]) -> dict[str, Any]:
    """Refund page returned by yookassa_list_refunds."""
    return _format_page(payload, "refunds", format_refund)

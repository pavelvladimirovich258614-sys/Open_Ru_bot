from __future__ import annotations

import json
import socket

import pytest

from fake_bitrix24 import CREATED_LEAD_ID, TEST_WEBHOOK_SECRET, FakeBitrix24Server
from agentsfera_mcp.bitrix24.client import (
    DEAL_LIST_SELECT,
    TASK_LIST_SELECT,
    WEBHOOK_URL_ENV,
    Bitrix24Client,
)
from agentsfera_mcp.runtime import USER_AGENT, ConfigError, ConnectorError


@pytest.fixture
def fake_bitrix():
    with FakeBitrix24Server() as server:
        yield server


def make_client(server: FakeBitrix24Server) -> Bitrix24Client:
    return Bitrix24Client(webhook_url=server.webhook_url)


def test_get_profile_posts_to_webhook_path(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        profile = client.get_profile()
    finally:
        client.close()
    assert profile["ID"] == "1"
    assert profile["NAME"] == "Klaus"
    assert len(fake_bitrix.requests) == 1
    request = fake_bitrix.requests[0]
    assert request.http_method == "POST"
    assert request.path == f"{fake_bitrix.prefix}profile.json"
    assert request.body == {}
    assert request.headers["user-agent"] == USER_AGENT
    assert request.headers["content-type"] == "application/json"
    assert request.headers["accept"] == "application/json"


def test_webhook_url_without_trailing_slash_is_normalized(fake_bitrix):
    client = Bitrix24Client(webhook_url=fake_bitrix.webhook_url.rstrip("/"))
    try:
        profile = client.get_profile()
    finally:
        client.close()
    assert profile["ID"] == "1"
    assert fake_bitrix.requests[-1].path == f"{fake_bitrix.prefix}profile.json"


def test_list_deals_sends_select_order_and_start(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        data = client.list_deals()
    finally:
        client.close()
    assert [item["ID"] for item in data["items"]] == ["410", "411", "412"]
    assert data["total"] == 3
    assert data["next"] is None
    request = fake_bitrix.requests[-1]
    assert request.path == f"{fake_bitrix.prefix}crm.deal.list.json"
    assert request.body == {
        "select": list(DEAL_LIST_SELECT),
        "order": {"DATE_CREATE": "DESC", "ID": "DESC"},
        "start": 0,
    }


def test_list_deals_with_stage_filter(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        data = client.list_deals(stage_id="C1:NEW", limit=1)
    finally:
        client.close()
    assert [item["ID"] for item in data["items"]] == ["410"]
    assert data["total"] == 1
    assert fake_bitrix.requests[-1].body == {
        "select": list(DEAL_LIST_SELECT),
        "order": {"DATE_CREATE": "DESC", "ID": "DESC"},
        "start": 0,
        "filter": {"STAGE_ID": "C1:NEW"},
    }


def test_list_deals_truncates_local_page_to_limit(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        data = client.list_deals(limit=2)
    finally:
        client.close()
    assert [item["ID"] for item in data["items"]] == ["410", "411"]
    assert data["total"] == 3


def test_get_deal_posts_deal_id(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        deal = client.get_deal(410)
    finally:
        client.close()
    assert deal["ID"] == "410"
    assert deal["TITLE"] == "New Deal #1"
    request = fake_bitrix.requests[-1]
    assert request.path == f"{fake_bitrix.prefix}crm.deal.get.json"
    assert request.body == {"id": 410}


def test_get_deal_not_found_reports_error_with_empty_code(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_deal(999)
    finally:
        client.close()
    assert str(excinfo.value) == "Bitrix24 API error 400: Not found"


def test_list_tasks_sends_select_order_and_status_filter(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        data = client.list_tasks(status=5)
    finally:
        client.close()
    assert [task["id"] for task in data["items"]] == ["8019"]
    assert data["total"] == 1
    request = fake_bitrix.requests[-1]
    assert request.path == f"{fake_bitrix.prefix}tasks.task.list.json"
    assert request.body == {
        "select": list(TASK_LIST_SELECT),
        "order": {"ID": "desc"},
        "start": 0,
        "filter": {"REAL_STATUS": 5},
    }


def test_list_tasks_without_status_omits_filter_and_keeps_api_order(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        data = client.list_tasks(limit=2)
    finally:
        client.close()
    assert [task["id"] for task in data["items"]] == ["8019", "8018"]
    assert data["total"] == 3
    body = fake_bitrix.requests[-1].body
    assert "filter" not in body
    assert body == {
        "select": list(TASK_LIST_SELECT),
        "order": {"ID": "desc"},
        "start": 0,
    }


def test_create_lead_sends_fields_and_returns_id(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        lead_id = client.create_lead(
            title="Заявка с сайта",
            name="Иван",
            phone="+7 900 000-00-00",
            comment="Перезвонить после 15:00",
        )
    finally:
        client.close()
    assert lead_id == CREATED_LEAD_ID
    request = fake_bitrix.requests[-1]
    assert request.path == f"{fake_bitrix.prefix}crm.lead.add.json"
    assert request.body == {
        "fields": {
            "TITLE": "Заявка с сайта",
            "NAME": "Иван",
            "PHONE": [{"VALUE": "+7 900 000-00-00", "VALUE_TYPE": "WORK"}],
            "COMMENTS": "Перезвонить после 15:00",
        }
    }


def test_create_lead_with_only_title_omits_optional_fields(fake_bitrix):
    client = make_client(fake_bitrix)
    try:
        lead_id = client.create_lead(title="Заявка")
    finally:
        client.close()
    assert lead_id == CREATED_LEAD_ID
    assert fake_bitrix.requests[-1].body == {"fields": {"TITLE": "Заявка"}}


def test_create_lead_accepts_numeric_string_result(fake_bitrix):
    fake_bitrix.override("crm.lead.add", status=200, body=json.dumps({"result": "3466"}))
    client = make_client(fake_bitrix)
    try:
        assert client.create_lead(title="Заявка") == 3466
    finally:
        client.close()


def test_credentials_error_is_actionable_and_redacts_webhook_url(fake_bitrix):
    webhook_url = fake_bitrix.webhook_url
    fake_bitrix.override(
        "profile",
        status=401,
        body=json.dumps(
            {
                "error": "INVALID_CREDENTIALS",
                "error_description": f"No active webhook {webhook_url} was found",
            }
        ),
    )
    client = make_client(fake_bitrix)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_profile()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "Bitrix24 API error 401: INVALID_CREDENTIALS: No active webhook *** was found "
        "(check BITRIX24_WEBHOOK_URL: the webhook may have been deleted or regenerated)"
    )
    assert TEST_WEBHOOK_SECRET not in message
    assert webhook_url not in message


def test_error_with_empty_code_uses_status_hint_and_redacts_secret(fake_bitrix):
    fake_bitrix.override(
        "profile",
        status=401,
        body=json.dumps({"error": "", "error_description": f"Invalid webhook code {TEST_WEBHOOK_SECRET}"}),
    )
    client = make_client(fake_bitrix)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_profile()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "Bitrix24 API error 401: Invalid webhook code *** (check BITRIX24_WEBHOOK_URL)"


@pytest.mark.parametrize(
    ("status", "code", "description", "expected"),
    [
        (
            503,
            "QUERY_LIMIT_EXCEEDED",
            "Too many requests",
            "Bitrix24 API error 503: QUERY_LIMIT_EXCEEDED: Too many requests "
            "(Bitrix24 request intensity limit exceeded; wait and retry later)",
        ),
        (
            429,
            "OPERATION_TIME_LIMIT",
            "Method is blocked due to operation time limit",
            "Bitrix24 API error 429: OPERATION_TIME_LIMIT: Method is blocked due to operation time limit "
            "(the method is blocked for 5 minutes after the request resource limit was exceeded)",
        ),
        (
            401,
            "insufficient_scope",
            "The request requires higher privileges than provided by the webhook token",
            "Bitrix24 API error 401: insufficient_scope: "
            "The request requires higher privileges than provided by the webhook token "
            "(recreate the webhook with the crm and task scopes required by this method)",
        ),
        (
            404,
            "ERROR_METHOD_NOT_FOUND",
            "Method not found!",
            "Bitrix24 API error 404: ERROR_METHOD_NOT_FOUND: Method not found! "
            "(the method is unavailable on this portal or the webhook lacks the required scope)",
        ),
    ],
)
def test_api_errors_have_actionable_hints(fake_bitrix, status, code, description, expected):
    fake_bitrix.override(
        "profile",
        status=status,
        body=json.dumps({"error": code, "error_description": description}),
    )
    client = make_client(fake_bitrix)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_profile()
    finally:
        client.close()
    assert str(excinfo.value) == expected


def test_non_json_server_error_is_actionable_and_redacted(fake_bitrix):
    fake_bitrix.override("profile", status=502, body="<html>Bad Gateway</html>")
    client = make_client(fake_bitrix)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_profile()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "Bitrix24 API error 502: unexpected non-JSON response (Bad Gateway)"
    assert TEST_WEBHOOK_SECRET not in message


def test_response_without_result_or_error_is_reported(fake_bitrix):
    fake_bitrix.override("profile", status=200, body=json.dumps({"unexpected": True}))
    client = make_client(fake_bitrix)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_profile()
    finally:
        client.close()
    assert str(excinfo.value) == "Bitrix24 API error 200: unexpected response without result or error (OK)"


@pytest.mark.parametrize(
    ("method", "payload", "call", "expected"),
    [
        ("profile", {"result": "nope"}, lambda client: client.get_profile(), "Bitrix24 API returned an unexpected profile result"),
        (
            "profile",
            {"result": []},
            lambda client: client.get_profile(),
            "Bitrix24 profile is unavailable: the webhook user is inactive",
        ),
        ("profile", {"result": {}}, lambda client: client.get_profile(), "Bitrix24 returned an empty profile"),
        (
            "crm.deal.list",
            {"result": {"ID": "410"}},
            lambda client: client.list_deals(),
            "Bitrix24 API returned an unexpected crm.deal.list result",
        ),
        (
            "crm.deal.list",
            {"result": [{"ID": "410"}, "not-a-dict"]},
            lambda client: client.list_deals(),
            "Bitrix24 API returned an unexpected crm.deal.list result",
        ),
        ("crm.deal.get", {"result": []}, lambda client: client.get_deal(410), "Bitrix24 returned no deal with id 410"),
        (
            "crm.deal.get",
            {"result": "nope"},
            lambda client: client.get_deal(410),
            "Bitrix24 API returned an unexpected crm.deal.get result",
        ),
        (
            "tasks.task.list",
            {"result": {"tasks": "nope"}},
            lambda client: client.list_tasks(),
            "Bitrix24 API returned an unexpected tasks.task.list result",
        ),
        (
            "tasks.task.list",
            {"result": []},
            lambda client: client.list_tasks(),
            "Bitrix24 API returned an unexpected tasks.task.list result",
        ),
        (
            "tasks.task.list",
            {"result": {"tasks": [{"id": "1"}, "not-a-dict"]}},
            lambda client: client.list_tasks(),
            "Bitrix24 API returned an unexpected tasks.task.list result",
        ),
        (
            "crm.lead.add",
            {"result": {"id": 1}},
            lambda client: client.create_lead(title="x"),
            "Bitrix24 API returned an unexpected crm.lead.add result",
        ),
        (
            "crm.lead.add",
            {"result": True},
            lambda client: client.create_lead(title="x"),
            "Bitrix24 API returned an unexpected crm.lead.add result",
        ),
    ],
)
def test_unexpected_result_shapes_are_reported(fake_bitrix, method, payload, call, expected):
    fake_bitrix.override(method, status=200, body=json.dumps(payload))
    client = make_client(fake_bitrix)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            call(client)
    finally:
        client.close()
    assert str(excinfo.value) == expected


def test_network_error_on_refused_connection_redacts_webhook_url():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    webhook_url = f"http://127.0.0.1:{port}/rest/1/{TEST_WEBHOOK_SECRET}/"
    client = Bitrix24Client(webhook_url=webhook_url)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_profile()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_WEBHOOK_SECRET not in message
    assert webhook_url not in message
    assert f"Could not connect to Bitrix24 API at http://127.0.0.1:{port} while calling profile" in message


def test_from_env_requires_webhook_url(monkeypatch):
    monkeypatch.delenv(WEBHOOK_URL_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        Bitrix24Client.from_env()
    message = str(excinfo.value)
    assert "Environment variable BITRIX24_WEBHOOK_URL is not set" in message
    assert "inbound webhook" in message


def test_from_env_uses_webhook_url(fake_bitrix, monkeypatch):
    monkeypatch.setenv(WEBHOOK_URL_ENV, fake_bitrix.webhook_url)
    client = Bitrix24Client.from_env()
    try:
        profile = client.get_profile()
    finally:
        client.close()
    assert profile["NAME"] == "Klaus"
    assert fake_bitrix.requests[-1].path == f"{fake_bitrix.prefix}profile.json"


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "not a url",
        "ftp://bad.example/rest/1/secret/",
        "https://bad.example/",
        "https://bad.example/rest/1/",
        "https://bad.example/rest/1/secret/?x=1",
        "https://bad.example/rest/1/secret/#fragment",
    ],
)
def test_invalid_webhook_url_is_rejected_without_echoing_it(value):
    with pytest.raises(ConfigError) as excinfo:
        Bitrix24Client(webhook_url=value)
    message = str(excinfo.value)
    assert "BITRIX24_WEBHOOK_URL must be an inbound webhook URL like" in message
    if value.strip():
        assert value.strip() not in message

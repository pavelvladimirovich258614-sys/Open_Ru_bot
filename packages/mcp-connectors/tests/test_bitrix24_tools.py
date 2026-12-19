from __future__ import annotations

import json

import pytest

from fake_bitrix24 import TEST_WEBHOOK_SECRET, FakeBitrix24Server
from helpers import call_tool, list_tools
from agentsfera_mcp.bitrix24.client import Bitrix24Client
from agentsfera_mcp.bitrix24.server import build_server

ALL_TOOLS = {
    "bitrix24_create_lead",
    "bitrix24_get_deal",
    "bitrix24_get_profile",
    "bitrix24_list_deals",
    "bitrix24_list_tasks",
}

DEAL_410_SUMMARY = {
    "id": "410",
    "title": "New Deal #1",
    "stage_id": "C1:NEW",
    "category_id": "1",
    "opportunity": "1000000.00",
    "currency_id": "RUB",
    "assigned_by_id": "1",
    "date_create": "2024-08-30T14:29:00+02:00",
}


@pytest.fixture
def fake_bitrix():
    with FakeBitrix24Server() as server:
        yield server


@pytest.fixture
def bitrix_server(fake_bitrix):
    client = Bitrix24Client(webhook_url=fake_bitrix.webhook_url)
    yield build_server(lambda: client)
    client.close()


def int_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "integer")


def str_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "string")


def test_tools_are_registered_with_annotations(bitrix_server):
    tools = {tool.name: tool for tool in list_tools(bitrix_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("bitrix24_")
        assert tool.description

    for name in ("bitrix24_get_profile", "bitrix24_list_deals", "bitrix24_get_deal", "bitrix24_list_tasks"):
        annotations = tools[name].annotations
        assert annotations.readOnlyHint is True
        assert annotations.destructiveHint is False
        assert annotations.openWorldHint is True

    create = tools["bitrix24_create_lead"].annotations
    assert create.readOnlyHint is False
    assert create.destructiveHint is False
    assert create.openWorldHint is True


def test_list_tools_schema_limits(bitrix_server):
    tools = {tool.name: tool for tool in list_tools(bitrix_server)}

    deals = tools["bitrix24_list_deals"].inputSchema
    assert deals.get("required", []) == []
    deal_props = deals["properties"]
    assert deal_props["limit"] == {
        "default": 10,
        "description": "Maximum number of deals to return, 1 to 50.",
        "maximum": 50,
        "minimum": 1,
        "type": "integer",
    }
    assert str_branch(deal_props["stage_id"]) == {
        "maxLength": 50,
        "minLength": 1,
        "type": "string",
    }
    assert deal_props["stage_id"]["default"] is None

    tasks = tools["bitrix24_list_tasks"].inputSchema["properties"]
    assert tasks["limit"]["minimum"] == 1
    assert tasks["limit"]["maximum"] == 50
    assert tasks["limit"]["default"] == 10
    assert int_branch(tasks["status"]) == {"maximum": 6, "minimum": 2, "type": "integer"}
    assert tasks["status"]["default"] is None


def test_get_deal_and_create_lead_schema_limits(bitrix_server):
    tools = {tool.name: tool for tool in list_tools(bitrix_server)}

    deal = tools["bitrix24_get_deal"].inputSchema
    assert deal["required"] == ["deal_id"]
    assert deal["properties"]["deal_id"]["minimum"] == 1
    assert deal["properties"]["deal_id"]["type"] == "integer"

    lead = tools["bitrix24_create_lead"].inputSchema
    assert lead["required"] == ["title"]
    props = lead["properties"]
    assert props["title"]["minLength"] == 1
    assert props["title"]["maxLength"] == 255
    assert str_branch(props["name"]) == {"maxLength": 50, "minLength": 1, "type": "string"}
    assert str_branch(props["phone"]) == {"maxLength": 250, "minLength": 1, "type": "string"}
    assert str_branch(props["comment"]) == {"maxLength": 4000, "minLength": 1, "type": "string"}
    for name in ("name", "phone", "comment"):
        assert props[name]["default"] is None


def test_get_profile_returns_compact_profile(bitrix_server, fake_bitrix):
    is_error, text = call_tool(bitrix_server, "bitrix24_get_profile")
    assert is_error is False
    assert TEST_WEBHOOK_SECRET not in text
    assert fake_bitrix.webhook_url not in text
    assert json.loads(text) == {
        "id": "1",
        "admin": True,
        "name": "Klaus",
        "last_name": "Weber",
        "time_zone": "Europe/Berlin",
    }
    request = fake_bitrix.requests[-1]
    assert request.path == f"{fake_bitrix.prefix}profile.json"
    assert request.body == {}


def test_list_deals_returns_compact_page(bitrix_server, fake_bitrix):
    is_error, text = call_tool(bitrix_server, "bitrix24_list_deals")
    assert is_error is False
    assert TEST_WEBHOOK_SECRET not in text
    data = json.loads(text)
    assert data["count"] == 3
    assert data["total"] == 3
    assert data["has_more"] is False
    assert data["deals"][0] == DEAL_410_SUMMARY
    assert set(data["deals"][1]) == {
        "id",
        "title",
        "stage_id",
        "category_id",
        "opportunity",
        "currency_id",
        "assigned_by_id",
        "date_create",
    }
    request = fake_bitrix.requests[-1]
    assert request.path == f"{fake_bitrix.prefix}crm.deal.list.json"
    assert request.body["start"] == 0
    assert "filter" not in request.body


def test_list_deals_with_stage_and_limit(bitrix_server, fake_bitrix):
    is_error, text = call_tool(bitrix_server, "bitrix24_list_deals", {"stage_id": "C1:NEW", "limit": 1})
    assert is_error is False
    assert TEST_WEBHOOK_SECRET not in text
    data = json.loads(text)
    assert data == {"count": 1, "total": 1, "has_more": False, "deals": [DEAL_410_SUMMARY]}
    assert fake_bitrix.requests[-1].body["filter"] == {"STAGE_ID": "C1:NEW"}


def test_list_deals_reports_more_pages_when_total_exceeds_returned(bitrix_server):
    is_error, text = call_tool(bitrix_server, "bitrix24_list_deals", {"limit": 2})
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 2
    assert data["total"] == 3
    assert data["has_more"] is True
    assert [deal["id"] for deal in data["deals"]] == ["410", "411"]


def test_get_deal_returns_compact_deal(bitrix_server, fake_bitrix):
    is_error, text = call_tool(bitrix_server, "bitrix24_get_deal", {"deal_id": 410})
    assert is_error is False
    assert TEST_WEBHOOK_SECRET not in text
    assert json.loads(text) == {
        **DEAL_410_SUMMARY,
        "company_id": "9",
        "contact_id": "84",
        "source_id": "CALLBACK",
        "closed": "N",
        "date_modify": "2024-08-30T14:29:00+02:00",
        "comments": "[B]Example comment[/B]",
    }
    request = fake_bitrix.requests[-1]
    assert request.path == f"{fake_bitrix.prefix}crm.deal.get.json"
    assert request.body == {"id": 410}


def test_get_deal_clips_long_comments(bitrix_server, fake_bitrix):
    fake_bitrix.deals[0]["COMMENTS"] = "x" * 400
    is_error, text = call_tool(bitrix_server, "bitrix24_get_deal", {"deal_id": 410})
    assert is_error is False
    comments = json.loads(text)["comments"]
    assert len(comments) == 300
    assert comments.endswith("...")


def test_get_deal_unknown_id_is_actionable(bitrix_server):
    is_error, text = call_tool(bitrix_server, "bitrix24_get_deal", {"deal_id": 999})
    assert is_error is True
    assert text == "Bitrix24 API error 400: Not found"
    assert TEST_WEBHOOK_SECRET not in text


def test_list_tasks_returns_compact_tasks(bitrix_server, fake_bitrix):
    is_error, text = call_tool(bitrix_server, "bitrix24_list_tasks")
    assert is_error is False
    assert TEST_WEBHOOK_SECRET not in text
    data = json.loads(text)
    assert data["count"] == 3
    assert data["total"] == 3
    assert data["has_more"] is False
    assert data["tasks"] == [
        {
            "id": "8019",
            "title": "Closed task",
            "status": "5",
            "deadline": "2025-06-10T18:00:00+02:00",
            "created_date": "2025-06-01T08:00:00+02:00",
            "responsible_id": "547",
            "priority": "0",
        },
        {
            "id": "8018",
            "title": "Call client",
            "status": "3",
            "created_date": "2025-06-05T09:00:00+02:00",
            "responsible_id": "13",
            "priority": "1",
        },
        {
            "id": "8017",
            "title": "Prepare report",
            "status": "2",
            "deadline": "2025-10-24T19:00:00+02:00",
            "created_date": "2025-06-04T16:15:55+02:00",
            "responsible_id": "547",
            "priority": "2",
        },
    ]
    request = fake_bitrix.requests[-1]
    assert request.path == f"{fake_bitrix.prefix}tasks.task.list.json"
    assert "filter" not in request.body


def test_list_tasks_with_status_filter(bitrix_server, fake_bitrix):
    is_error, text = call_tool(bitrix_server, "bitrix24_list_tasks", {"status": 2, "limit": 5})
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert data["tasks"][0]["id"] == "8017"
    assert fake_bitrix.requests[-1].body["filter"] == {"REAL_STATUS": 2}


def test_create_lead_returns_id_and_sends_documented_fields(bitrix_server, fake_bitrix):
    is_error, text = call_tool(
        bitrix_server,
        "bitrix24_create_lead",
        {
            "title": "Заявка с сайта",
            "name": "Иван",
            "phone": "+7 900 000-00-00",
            "comment": "Перезвонить после 15:00",
        },
    )
    assert is_error is False
    assert TEST_WEBHOOK_SECRET not in text
    assert json.loads(text) == {"id": 3465}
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


def test_create_lead_with_title_only(bitrix_server, fake_bitrix):
    is_error, text = call_tool(bitrix_server, "bitrix24_create_lead", {"title": "Заявка"})
    assert is_error is False
    assert json.loads(text) == {"id": 3465}
    assert fake_bitrix.requests[-1].body == {"fields": {"TITLE": "Заявка"}}


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("bitrix24_list_deals", {"limit": 0}),
        ("bitrix24_list_deals", {"limit": 51}),
        ("bitrix24_list_deals", {"stage_id": ""}),
        ("bitrix24_list_deals", {"stage_id": "x" * 51}),
        ("bitrix24_get_deal", {}),
        ("bitrix24_get_deal", {"deal_id": 0}),
        ("bitrix24_get_deal", {"deal_id": "abc"}),
        ("bitrix24_list_tasks", {"limit": 0}),
        ("bitrix24_list_tasks", {"limit": 51}),
        ("bitrix24_list_tasks", {"status": 1}),
        ("bitrix24_list_tasks", {"status": 7}),
        ("bitrix24_list_tasks", {"status": "done"}),
        ("bitrix24_create_lead", {}),
        ("bitrix24_create_lead", {"title": ""}),
        ("bitrix24_create_lead", {"title": "x" * 256}),
        ("bitrix24_create_lead", {"title": "ok", "name": "x" * 51}),
        ("bitrix24_create_lead", {"title": "ok", "phone": "x" * 251}),
        ("bitrix24_create_lead", {"title": "ok", "comment": "x" * 4001}),
    ],
)
def test_invalid_arguments_are_rejected(bitrix_server, fake_bitrix, tool, arguments):
    is_error, text = call_tool(bitrix_server, tool, arguments)
    assert is_error is True
    assert text
    assert fake_bitrix.requests == []


def test_tool_error_redacts_webhook_url(fake_bitrix):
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
    client = Bitrix24Client(webhook_url=webhook_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "bitrix24_get_profile")
    finally:
        client.close()
    assert is_error is True
    assert TEST_WEBHOOK_SECRET not in text
    assert webhook_url not in text
    assert "No active webhook *** was found" in text
    assert "check BITRIX24_WEBHOOK_URL" in text


def test_missing_webhook_fails_clearly_on_tool_call(monkeypatch, fake_bitrix):
    monkeypatch.delenv("BITRIX24_WEBHOOK_URL", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "bitrix24_get_profile")
    assert is_error is True
    assert "Environment variable BITRIX24_WEBHOOK_URL is not set" in text
    assert fake_bitrix.requests == []


def test_default_server_reads_env_webhook_url(fake_bitrix, monkeypatch):
    monkeypatch.setenv("BITRIX24_WEBHOOK_URL", fake_bitrix.webhook_url)
    server = build_server()
    is_error, text = call_tool(server, "bitrix24_get_deal", {"deal_id": 410})
    assert is_error is False
    assert json.loads(text)["id"] == "410"
    assert fake_bitrix.requests[-1].path == f"{fake_bitrix.prefix}crm.deal.get.json"

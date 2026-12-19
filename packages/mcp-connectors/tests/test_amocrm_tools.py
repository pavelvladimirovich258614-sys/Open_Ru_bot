from __future__ import annotations

import json

import pytest

from fake_amocrm import API_PREFIX, TEST_TOKEN, FakeAmoCRMServer
from helpers import call_tool, list_tools
from agentsfera_mcp.amocrm.client import AmoCRMClient
from agentsfera_mcp.amocrm.server import build_server

ALL_TOOLS = {
    "amocrm_get_account",
    "amocrm_get_lead",
    "amocrm_list_contacts",
    "amocrm_list_leads",
    "amocrm_list_pipelines",
}
LIST_TOOLS = ("amocrm_list_leads", "amocrm_list_contacts")

LEAD_1 = {
    "id": 19619,
    "name": "Сделка для примера",
    "price": 46333,
    "responsible_user_id": 123321,
    "status_id": 142,
    "pipeline_id": 1300,
    "created_at": 1453279607,
    "updated_at": 1502193501,
    "is_deleted": False,
    "tags": ["важно"],
}
LEAD_2 = {
    "id": 14460,
    "name": "Сделка для примера 2",
    "price": 655,
    "responsible_user_id": 123321,
    "status_id": 143,
    "pipeline_id": 1300,
    "created_at": 1585299171,
    "updated_at": 1590683337,
    "closed_at": 1590683337,
    "is_deleted": False,
}
LEAD_3 = {
    "id": 20001,
    "name": "Внедрение CRM",
    "price": 120000,
    "responsible_user_id": 504141,
    "status_id": 32392159,
    "pipeline_id": 3177727,
    "created_at": 1700000000,
    "updated_at": 1700003600,
    "is_deleted": False,
    "tags": ["внедрение"],
}


@pytest.fixture
def fake_amocrm():
    with FakeAmoCRMServer(TEST_TOKEN) as server:
        yield server


@pytest.fixture
def amocrm_server(fake_amocrm):
    client = AmoCRMClient(token=TEST_TOKEN, base_url=fake_amocrm.base_url)
    yield build_server(lambda: client)
    client.close()


def str_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "string")


def test_tools_are_registered_with_annotations(amocrm_server):
    tools = {tool.name: tool for tool in list_tools(amocrm_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("amocrm_")
        assert tool.description
        annotations = tool.annotations
        assert annotations.readOnlyHint is True
        assert annotations.destructiveHint is False
        assert annotations.openWorldHint is True


def test_list_tools_schema_limits(amocrm_server):
    tools = {tool.name: tool for tool in list_tools(amocrm_server)}
    for name in LIST_TOOLS:
        schema = tools[name].inputSchema
        assert schema.get("required", []) == []
        props = schema["properties"]
        assert props["limit"]["type"] == "integer"
        assert props["limit"]["minimum"] == 1
        assert props["limit"]["maximum"] == 50
        assert props["limit"]["default"] == 20
        assert props["page"]["type"] == "integer"
        assert props["page"]["minimum"] == 1
        assert props["page"]["default"] == 1
        assert str_branch(props["search"]) == {"maxLength": 255, "minLength": 1, "type": "string"}
        assert props["search"]["default"] is None
    lead_schema = tools["amocrm_get_lead"].inputSchema
    assert lead_schema["required"] == ["lead_id"]
    assert lead_schema["properties"]["lead_id"]["type"] == "integer"
    assert lead_schema["properties"]["lead_id"]["minimum"] == 1


def test_get_account_returns_compact_account(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_get_account")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "id": 31123456,
        "name": "Ромашка",
        "subdomain": "romashka",
        "current_user_id": 581651,
        "country": "RU",
        "customers_mode": "segments",
        "is_unsorted_on": True,
        "is_loss_reason_enabled": True,
        "is_technical_account": False,
    }
    request = fake_amocrm.requests[-1]
    assert request.path == f"{API_PREFIX}/account"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"


def test_list_leads_returns_compact_page(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_list_leads")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 3,
        "page": 1,
        "has_more": False,
        "leads": [LEAD_1, LEAD_2, LEAD_3],
    }
    request = fake_amocrm.requests[-1]
    assert request.path == f"{API_PREFIX}/leads"
    assert request.query == {"page": "1", "limit": "20"}


def test_list_leads_with_search_and_page(amocrm_server, fake_amocrm):
    is_error, text = call_tool(
        amocrm_server,
        "amocrm_list_leads",
        {"search": "сделка", "page": 2, "limit": 1},
    )
    assert is_error is False
    assert json.loads(text) == {
        "count": 1,
        "page": 2,
        "has_more": False,
        "leads": [LEAD_2],
    }
    assert fake_amocrm.requests[-1].query == {"page": "2", "limit": "1", "query": "сделка"}


def test_list_leads_first_page_reports_has_more(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_list_leads", {"limit": 1})
    assert is_error is False
    assert json.loads(text) == {
        "count": 1,
        "page": 1,
        "has_more": True,
        "leads": [LEAD_1],
    }


def test_list_leads_no_results_returns_empty_page(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_list_leads", {"search": "несуществующая"})
    assert is_error is False
    assert json.loads(text) == {"count": 0, "page": 1, "has_more": False, "leads": []}
    assert fake_amocrm.requests[-1].query == {"page": "1", "limit": "20", "query": "несуществующая"}


def test_get_lead_returns_compact_lead(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_get_lead", {"lead_id": 19619})
    assert is_error is False
    assert TEST_TOKEN not in text
    expected = dict(LEAD_1)
    expected.update({"group_id": 625, "created_by": 321123, "updated_by": 321123})
    assert json.loads(text) == expected
    assert fake_amocrm.requests[-1].path == f"{API_PREFIX}/leads/19619"


def test_get_lead_not_found_is_a_tool_error(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_get_lead", {"lead_id": 999})
    assert is_error is True
    assert text == "amoCRM returned no lead with id 999"
    assert fake_amocrm.requests[-1].path == f"{API_PREFIX}/leads/999"


def test_list_pipelines_returns_compact_pipelines(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_list_pipelines")
    assert is_error is False
    assert json.loads(text) == {
        "count": 2,
        "total": 2,
        "pipelines": [
            {
                "id": 3177727,
                "name": "Воронка",
                "sort": 1,
                "is_main": True,
                "is_unsorted_on": True,
                "is_archive": False,
                "statuses": [
                    {"id": 32392159, "name": "Первичный контакт", "sort": 20, "color": "#99ccff", "type": 0, "is_editable": True},
                    {"id": 142, "name": "Успешно реализовано", "sort": 10000, "color": "#CCFF66", "type": 0, "is_editable": False},
                    {"id": 143, "name": "Закрыто и не реализовано", "sort": 11000, "color": "#D5D8DB", "type": 0, "is_editable": False},
                ],
            },
            {
                "id": 1300,
                "name": "Партнёры",
                "sort": 2,
                "is_main": False,
                "is_unsorted_on": False,
                "is_archive": True,
                "statuses": [
                    {"id": 142, "name": "Успешно реализовано", "sort": 10000, "color": "#CCFF66", "type": 0, "is_editable": False},
                ],
            },
        ],
    }
    assert fake_amocrm.requests[-1].path == f"{API_PREFIX}/leads/pipelines"


def test_list_contacts_returns_compact_page(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_list_contacts")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 3,
        "page": 1,
        "has_more": False,
        "contacts": [
            {
                "id": 7143599,
                "name": "Иван Иванов",
                "first_name": "Иван",
                "last_name": "Иванов",
                "responsible_user_id": 504141,
                "created_at": 1585758065,
                "updated_at": 1585758065,
                "company_id": 10971463,
            },
            {
                "id": 7143600,
                "name": "Мария Петрова",
                "first_name": "Мария",
                "last_name": "Петрова",
                "responsible_user_id": 504141,
                "created_at": 1586359590,
                "updated_at": 1586359590,
            },
            {
                "id": 7143601,
                "name": "ООО Ромашка",
                "responsible_user_id": 123321,
                "created_at": 1700000100,
                "updated_at": 1700000200,
                "company_id": 10971464,
            },
        ],
    }
    assert fake_amocrm.requests[-1].query == {"page": "1", "limit": "20"}


def test_list_contacts_with_search(amocrm_server, fake_amocrm):
    is_error, text = call_tool(amocrm_server, "amocrm_list_contacts", {"search": "ромашка", "limit": 5})
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert [item["id"] for item in data["contacts"]] == [7143601]
    assert fake_amocrm.requests[-1].query == {"page": "1", "limit": "5", "query": "ромашка"}


def test_tool_surfaces_authorization_error_without_token(fake_amocrm):
    fake_amocrm.override(
        "/account",
        status=401,
        body=json.dumps(
            {
                "title": "Unauthorized",
                "type": "https://httpstatus.es/401",
                "status": 401,
                "detail": f"Invalid access token {TEST_TOKEN}",
            },
            ensure_ascii=False,
        ),
    )
    client = AmoCRMClient(token=TEST_TOKEN, base_url=fake_amocrm.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "amocrm_get_account")
    finally:
        client.close()
    assert is_error is True
    assert TEST_TOKEN not in text
    assert text == (
        "amoCRM API error 401: Invalid access token *** "
        "(check AMOCRM_ACCESS_TOKEN: the token is invalid or expired)"
    )


def test_tool_surfaces_rate_limit_error(fake_amocrm):
    fake_amocrm.override(
        "/leads",
        status=429,
        body=json.dumps(
            {
                "title": "Too Many Requests",
                "status": 429,
                "detail": "Превышено допустимое количество запросов в секунду",
            },
            ensure_ascii=False,
        ),
    )
    client = AmoCRMClient(token=TEST_TOKEN, base_url=fake_amocrm.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "amocrm_list_leads")
    finally:
        client.close()
    assert is_error is True
    assert TEST_TOKEN not in text
    assert "amoCRM limits request rate; wait and retry later" in text


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("amocrm_list_leads", {"limit": 0}),
        ("amocrm_list_leads", {"limit": 51}),
        ("amocrm_list_leads", {"limit": "many"}),
        ("amocrm_list_leads", {"page": 0}),
        ("amocrm_list_leads", {"page": "first"}),
        ("amocrm_list_leads", {"search": ""}),
        ("amocrm_list_leads", {"search": "x" * 256}),
        ("amocrm_list_contacts", {"limit": 0}),
        ("amocrm_list_contacts", {"limit": 51}),
        ("amocrm_list_contacts", {"page": -1}),
        ("amocrm_list_contacts", {"search": ""}),
        ("amocrm_list_contacts", {"search": "x" * 256}),
        ("amocrm_get_lead", {}),
        ("amocrm_get_lead", {"lead_id": 0}),
        ("amocrm_get_lead", {"lead_id": "abc"}),
    ],
)
def test_tools_reject_invalid_arguments(amocrm_server, fake_amocrm, tool, arguments):
    is_error, text = call_tool(amocrm_server, tool, arguments)
    assert is_error is True
    assert text
    assert fake_amocrm.requests == []


def test_missing_env_fails_clearly_on_tool_call(monkeypatch, fake_amocrm):
    monkeypatch.delenv("AMOCRM_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("AMOCRM_BASE_URL", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "amocrm_get_account")
    assert is_error is True
    assert "Environment variable AMOCRM_ACCESS_TOKEN is not set" in text
    assert fake_amocrm.requests == []
    monkeypatch.setenv("AMOCRM_ACCESS_TOKEN", TEST_TOKEN)
    server = build_server()
    is_error, text = call_tool(server, "amocrm_get_account")
    assert is_error is True
    assert "Environment variable AMOCRM_BASE_URL is not set" in text
    assert fake_amocrm.requests == []


def test_default_server_reads_env_and_base_url(fake_amocrm, monkeypatch):
    monkeypatch.setenv("AMOCRM_ACCESS_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("AMOCRM_BASE_URL", fake_amocrm.base_url)
    server = build_server()
    is_error, text = call_tool(server, "amocrm_get_account")
    assert is_error is False
    assert json.loads(text)["id"] == 31123456
    request = fake_amocrm.requests[-1]
    assert request.path == f"{API_PREFIX}/account"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"

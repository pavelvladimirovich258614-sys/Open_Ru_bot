from __future__ import annotations

import json

import pytest

from fake_yclients import (
    ACCEPT,
    API_PREFIX,
    CATEGORY_ID,
    COMPANY_ID,
    OTHER_CATEGORY_ID,
    OTHER_STAFF_ID,
    STAFF_ID,
    TEST_PARTNER_TOKEN,
    TEST_USER_TOKEN,
    FakeYClientsServer,
)
from helpers import call_tool, list_tools
from agentsfera_mcp.yclients.client import YClientsClient
from agentsfera_mcp.yclients.server import build_server

ALL_TOOLS = {
    "yclients_get_company",
    "yclients_list_companies",
    "yclients_list_records",
    "yclients_list_services",
    "yclients_list_staff",
}
EXPECTED_AUTHORIZATION = f"Bearer {TEST_PARTNER_TOKEN}, User {TEST_USER_TOKEN}"
AUTHORIZATION_SUFFIX = f"{TEST_PARTNER_TOKEN}, User {TEST_USER_TOKEN}"

COMPANY_37532 = {
    "id": "37532",
    "title": "Салон Аврора",
    "short_descr": "Салон красоты",
    "country": "Россия",
    "city": "Москва",
    "timezone_name": "Europe/Moscow",
    "address": "Большой Саввинский пер., д. 3",
    "phone": "+7 495 000-00-01",
    "active": "1",
    "active_staff_count": 2,
    "next_slot": "2026-01-20T10:10:00+0300",
}
COMPANY_1051 = {
    "id": "1051",
    "title": "Салон Аврора 2",
    "country": "Россия",
    "city": "Санкт-Петербург",
    "timezone_name": "Europe/Moscow",
    "address": "Невский пр., д. 1",
    "phone": "+7 812 000-00-02",
    "active": "1",
    "active_staff_count": 3,
}
STAFF_ANNA = {
    "id": STAFF_ID,
    "name": "Анна Смирнова",
    "specialization": "парикмахер",
    "position": "Мастер",
    "fired": 0,
    "hidden": 0,
    "status": 0,
    "is_online": True,
    "is_bookable": True,
}
STAFF_IVAN = {
    "id": OTHER_STAFF_ID,
    "name": "Иван Петров",
    "specialization": "барбер",
    "position": "Барбер",
    "fired": 0,
    "hidden": 0,
    "status": 0,
    "is_online": False,
    "is_bookable": True,
}
SERVICE_CUT = {
    "id": "83169",
    "title": "Мужская стрижка",
    "category_id": str(CATEGORY_ID),
    "price_min": "1300.00",
    "price_max": "1500.00",
    "discount": "0",
    "active": "1",
    "duration": 3600,
    "is_multi": False,
}
SERVICE_COLOR = {
    "id": "83170",
    "title": "Окрашивание",
    "category_id": str(OTHER_CATEGORY_ID),
    "price_min": "4500.00",
    "price_max": "7000.00",
    "discount": "0",
    "active": "1",
    "duration": 7200,
    "comment": "Цена зависит от длины волос",
    "is_multi": False,
}
RECORD_2 = {
    "id": 2,
    "company_id": COMPANY_ID,
    "staff_id": STAFF_ID,
    "datetime": "2026-01-20T10:00:00+03:00",
    "seance_length": 3600,
    "attendance": 0,
    "confirmed": 1,
    "paid_full": 0,
    "online": False,
    "comment": "первый визит",
    "staff": "Анна Смирнова",
    "client": {"id": 572, "name": "Олег Иванов", "phone": "+79160000002"},
    "services": [{"id": 83169, "title": "Мужская стрижка", "cost": 1300}],
}
RECORD_9 = {
    "id": 9,
    "company_id": COMPANY_ID,
    "staff_id": OTHER_STAFF_ID,
    "datetime": "2026-01-21T12:00:00+03:00",
    "seance_length": 1800,
    "attendance": 1,
    "confirmed": 1,
    "paid_full": 1,
    "online": True,
    "staff": "Иван Петров",
    "services": [],
}


@pytest.fixture
def fake_yclients():
    with FakeYClientsServer(TEST_PARTNER_TOKEN, TEST_USER_TOKEN) as server:
        yield server


@pytest.fixture
def yclients_server(fake_yclients):
    client = YClientsClient(
        partner_token=TEST_PARTNER_TOKEN,
        user_token=TEST_USER_TOKEN,
        api_base=fake_yclients.base_url,
    )
    yield build_server(lambda: client)
    client.close()


def int_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "integer")


def str_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "string")


def test_tools_are_registered_with_annotations(yclients_server):
    tools = {tool.name: tool for tool in list_tools(yclients_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("yclients_")
        assert tool.description
        annotations = tool.annotations
        assert annotations.readOnlyHint is True
        assert annotations.destructiveHint is False
        assert annotations.idempotentHint is True
        assert annotations.openWorldHint is True


def test_tool_schemas_have_limits_and_defaults(yclients_server):
    tools = {tool.name: tool for tool in list_tools(yclients_server)}
    companies = tools["yclients_list_companies"].inputSchema
    assert companies.get("required", []) == []
    props = companies["properties"]
    assert props["page"]["type"] == "integer"
    assert props["page"]["minimum"] == 1
    assert props["page"]["default"] == 1
    assert props["count"]["type"] == "integer"
    assert props["count"]["minimum"] == 1
    assert props["count"]["maximum"] == 100
    assert props["count"]["default"] == 20
    assert int_branch(props["city_id"]) == {"minimum": 1, "type": "integer"}
    assert props["city_id"]["default"] is None

    for name in ("yclients_get_company", "yclients_list_staff", "yclients_list_services", "yclients_list_records"):
        schema = tools[name].inputSchema
        assert schema["required"] == ["company_id"]
        assert schema["properties"]["company_id"]["type"] == "integer"
        assert schema["properties"]["company_id"]["minimum"] == 1

    services = tools["yclients_list_services"].inputSchema["properties"]
    assert int_branch(services["staff_id"]) == {"minimum": 1, "type": "integer"}
    assert int_branch(services["category_id"]) == {"minimum": 1, "type": "integer"}
    assert services["staff_id"]["default"] is None
    assert services["category_id"]["default"] is None

    records = tools["yclients_list_records"].inputSchema["properties"]
    assert records["page"]["minimum"] == 1
    assert records["page"]["default"] == 1
    assert records["count"]["minimum"] == 1
    assert records["count"]["maximum"] == 100
    assert records["count"]["default"] == 20
    assert int_branch(records["staff_id"]) == {"minimum": 1, "type": "integer"}
    assert str_branch(records["start_date"]) == {"format": "date", "type": "string"}
    assert str_branch(records["end_date"]) == {"format": "date", "type": "string"}
    assert records["start_date"]["default"] is None
    assert records["end_date"]["default"] is None


def test_list_companies_returns_compact_page(yclients_server, fake_yclients):
    is_error, text = call_tool(yclients_server, "yclients_list_companies")
    assert is_error is False
    assert TEST_PARTNER_TOKEN not in text
    assert TEST_USER_TOKEN not in text
    assert json.loads(text) == {"count": 2, "companies": [COMPANY_37532, COMPANY_1051]}
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/companies"
    assert request.query == {"page": "1", "count": "20"}
    assert request.headers["authorization"] == EXPECTED_AUTHORIZATION
    assert request.headers["accept"] == ACCEPT


def test_list_companies_with_city_filter(yclients_server, fake_yclients):
    is_error, text = call_tool(yclients_server, "yclients_list_companies", {"city_id": 2, "count": 10})
    assert is_error is False
    data = json.loads(text)
    assert data == {"count": 1, "companies": [COMPANY_1051]}
    assert fake_yclients.requests[-1].query == {"city_id": "2", "page": "1", "count": "10"}


def test_get_company_returns_compact_company(yclients_server, fake_yclients):
    is_error, text = call_tool(yclients_server, "yclients_get_company", {"company_id": COMPANY_ID})
    assert is_error is False
    assert TEST_PARTNER_TOKEN not in text
    assert json.loads(text) == {
        "id": COMPANY_ID,
        "title": "Салон Аврора",
        "short_descr": "Салон красоты",
        "country": "Россия",
        "city": "Москва",
        "timezone_name": "Europe/Moscow",
        "address": "Большой Саввинский пер., д. 3",
        "zip": 119435,
        "phone": "+7 495 000-00-01",
        "site": "aurora.example",
        "active": 1,
        "active_staff_count": 2,
        "next_slot": "2026-01-20T10:10:00+0300",
    }
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/company/{COMPANY_ID}/"
    assert request.query == {}


def test_list_staff_returns_compact_page(yclients_server, fake_yclients):
    is_error, text = call_tool(yclients_server, "yclients_list_staff", {"company_id": COMPANY_ID})
    assert is_error is False
    assert TEST_USER_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "total": 2,
        "staff": [STAFF_ANNA, STAFF_IVAN],
    }
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/company/{COMPANY_ID}/staff/"
    assert request.query == {}


def test_list_services_returns_compact_page_and_filters(yclients_server, fake_yclients):
    is_error, text = call_tool(yclients_server, "yclients_list_services", {"company_id": COMPANY_ID})
    assert is_error is False
    assert json.loads(text) == {
        "count": 2,
        "total": 2,
        "services": [SERVICE_CUT, SERVICE_COLOR],
    }
    assert fake_yclients.requests[-1].path == f"{API_PREFIX}/company/{COMPANY_ID}/services/"
    assert fake_yclients.requests[-1].query == {}

    is_error, text = call_tool(
        yclients_server,
        "yclients_list_services",
        {"company_id": COMPANY_ID, "staff_id": OTHER_STAFF_ID, "category_id": OTHER_CATEGORY_ID},
    )
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert [service["id"] for service in data["services"]] == ["83170"]
    assert fake_yclients.requests[-1].query == {
        "staff_id": str(OTHER_STAFF_ID),
        "category_id": str(OTHER_CATEGORY_ID),
    }


def test_list_records_returns_compact_page(yclients_server, fake_yclients):
    is_error, text = call_tool(yclients_server, "yclients_list_records", {"company_id": COMPANY_ID})
    assert is_error is False
    assert TEST_PARTNER_TOKEN not in text
    assert json.loads(text) == {
        "count": 3,
        "total": 3,
        "page": 1,
        "records": [
            RECORD_2,
            RECORD_9,
            {
                "id": 10,
                "company_id": COMPANY_ID,
                "staff_id": STAFF_ID,
                "datetime": "2026-01-25T15:00:00+03:00",
                "seance_length": 3600,
                "attendance": 0,
                "confirmed": 0,
                "paid_full": 0,
                "online": False,
                "staff": "Анна Смирнова",
                "services": [],
            },
        ],
    }
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/records/{COMPANY_ID}"
    assert request.query == {"page": "1", "count": "20"}


def test_list_records_paginates_and_filters(yclients_server, fake_yclients):
    is_error, text = call_tool(
        yclients_server,
        "yclients_list_records",
        {"company_id": COMPANY_ID, "page": 1, "count": 2},
    )
    assert is_error is False
    first = json.loads(text)
    assert first["count"] == 2
    assert first["total"] == 3
    assert first["page"] == 1
    assert [record["id"] for record in first["records"]] == [2, 9]

    is_error, text = call_tool(
        yclients_server,
        "yclients_list_records",
        {"company_id": COMPANY_ID, "page": 2, "count": 2},
    )
    assert is_error is False
    second = json.loads(text)
    assert second["page"] == 2
    assert [record["id"] for record in second["records"]] == [10]

    is_error, text = call_tool(
        yclients_server,
        "yclients_list_records",
        {
            "company_id": COMPANY_ID,
            "staff_id": STAFF_ID,
            "start_date": "2026-01-20",
            "end_date": "2026-01-20",
        },
    )
    assert is_error is False
    filtered = json.loads(text)
    assert filtered["count"] == 1
    assert filtered["total"] == 1
    assert [record["id"] for record in filtered["records"]] == [2]
    assert fake_yclients.requests[-1].query == {
        "page": "1",
        "count": "20",
        "staff_id": str(STAFF_ID),
        "start_date": "2026-01-20",
        "end_date": "2026-01-20",
    }


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("yclients_list_companies", {"page": 0}),
        ("yclients_list_companies", {"count": 0}),
        ("yclients_list_companies", {"count": 101}),
        ("yclients_list_companies", {"count": "many"}),
        ("yclients_list_companies", {"city_id": 0}),
        ("yclients_list_companies", {"city_id": "moscow"}),
        ("yclients_get_company", {"company_id": 0}),
        ("yclients_get_company", {"company_id": "abc"}),
        ("yclients_list_staff", {"company_id": 0}),
        ("yclients_list_services", {"company_id": COMPANY_ID, "staff_id": 0}),
        ("yclients_list_services", {"company_id": COMPANY_ID, "category_id": -1}),
        ("yclients_list_records", {"company_id": COMPANY_ID, "page": 0}),
        ("yclients_list_records", {"company_id": COMPANY_ID, "count": 101}),
        ("yclients_list_records", {"company_id": COMPANY_ID, "staff_id": 0}),
        ("yclients_list_records", {"company_id": COMPANY_ID, "start_date": "20.01.2026"}),
        ("yclients_list_records", {"company_id": COMPANY_ID, "end_date": "not-a-date"}),
        ("yclients_list_records", {"company_id": COMPANY_ID, "start_date": "2026-13-40"}),
    ],
)
def test_tools_reject_invalid_arguments(yclients_server, fake_yclients, tool, arguments):
    is_error, text = call_tool(yclients_server, tool, arguments)
    assert is_error is True
    assert text
    assert fake_yclients.requests == []


def test_tool_surfaces_authorization_error_without_tokens(fake_yclients):
    fake_yclients.override(
        "/companies",
        status=401,
        body=json.dumps(
            {
                "success": False,
                "data": None,
                "meta": {
                    "message": (
                        f"token={AUTHORIZATION_SUFFIX}; partner={TEST_PARTNER_TOKEN}; user={TEST_USER_TOKEN}"
                    )
                },
            },
            ensure_ascii=False,
        ),
    )
    client = YClientsClient(
        partner_token=TEST_PARTNER_TOKEN,
        user_token=TEST_USER_TOKEN,
        api_base=fake_yclients.base_url,
    )
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "yclients_list_companies")
    finally:
        client.close()
    assert is_error is True
    assert TEST_PARTNER_TOKEN not in text
    assert TEST_USER_TOKEN not in text
    assert AUTHORIZATION_SUFFIX not in text
    assert text == (
        "YClients API error 401: token=***; partner=***; user=*** "
        "(check YCLIENTS_PARTNER_TOKEN and YCLIENTS_USER_TOKEN: the token is invalid or expired)"
    )


def test_tool_surfaces_forbidden_error_with_meta_errors(fake_yclients):
    fake_yclients.override(
        f"/company/{COMPANY_ID}/staff",
        status=403,
        body=json.dumps(
            {
                "success": False,
                "data": None,
                "meta": {
                    "message": "Необходимо продлить лицензию в филиале",
                    "errors": [{"code": 403, "message": "Недостаточно прав"}],
                },
            },
            ensure_ascii=False,
        ),
    )
    client = YClientsClient(
        partner_token=TEST_PARTNER_TOKEN,
        user_token=TEST_USER_TOKEN,
        api_base=fake_yclients.base_url,
    )
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "yclients_list_staff", {"company_id": COMPANY_ID})
    finally:
        client.close()
    assert is_error is True
    assert TEST_PARTNER_TOKEN not in text
    assert text == (
        "YClients API error 403: Необходимо продлить лицензию в филиале; [403] Недостаточно прав "
        "(the token has no access to this company or lacks permission for this operation in YClients)"
    )


def test_tool_surfaces_not_found_error(fake_yclients):
    client = YClientsClient(
        partner_token=TEST_PARTNER_TOKEN,
        user_token=TEST_USER_TOKEN,
        api_base=fake_yclients.base_url,
    )
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "yclients_get_company", {"company_id": 999999})
    finally:
        client.close()
    assert is_error is True
    assert text == "YClients API error 404: Компания не найдена (check the company id and YCLIENTS_API_BASE)"


def test_missing_partner_token_fails_clearly_on_tool_call(monkeypatch, fake_yclients):
    monkeypatch.delenv("YCLIENTS_PARTNER_TOKEN", raising=False)
    monkeypatch.delenv("YCLIENTS_USER_TOKEN", raising=False)
    monkeypatch.delenv("YCLIENTS_API_BASE", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "yclients_list_companies")
    assert is_error is True
    assert "Environment variable YCLIENTS_PARTNER_TOKEN is not set" in text
    assert fake_yclients.requests == []


def test_default_server_reads_env_with_both_tokens(fake_yclients, monkeypatch):
    monkeypatch.setenv("YCLIENTS_PARTNER_TOKEN", TEST_PARTNER_TOKEN)
    monkeypatch.setenv("YCLIENTS_USER_TOKEN", TEST_USER_TOKEN)
    monkeypatch.setenv("YCLIENTS_API_BASE", fake_yclients.base_url)
    server = build_server()
    is_error, text = call_tool(server, "yclients_get_company", {"company_id": COMPANY_ID})
    assert is_error is False
    assert json.loads(text)["id"] == COMPANY_ID
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/company/{COMPANY_ID}/"
    assert request.headers["authorization"] == EXPECTED_AUTHORIZATION


def test_default_server_uses_single_bearer_without_user_token(monkeypatch):
    with FakeYClientsServer(TEST_PARTNER_TOKEN, None) as server:
        monkeypatch.setenv("YCLIENTS_PARTNER_TOKEN", TEST_PARTNER_TOKEN)
        monkeypatch.delenv("YCLIENTS_USER_TOKEN", raising=False)
        monkeypatch.setenv("YCLIENTS_API_BASE", server.base_url)
        mcp = build_server()
        is_error, text = call_tool(mcp, "yclients_list_staff", {"company_id": COMPANY_ID})
        assert is_error is False
        assert json.loads(text)["count"] == 2
        assert server.requests[-1].headers["authorization"] == f"Bearer {TEST_PARTNER_TOKEN}"

from __future__ import annotations

import json

import pytest

from fake_moysklad import API_PREFIX, EMPLOYEE_ID, TEST_TOKEN, FakeMoySkladServer
from helpers import call_tool, list_tools
from agentsfera_mcp.moysklad.client import MoySkladClient
from agentsfera_mcp.moysklad.server import build_server

ALL_TOOLS = {
    "moysklad_get_stock",
    "moysklad_list_counterparties",
    "moysklad_list_products",
    "moysklad_whoami",
}
LIST_TOOLS = ("moysklad_list_products", "moysklad_get_stock", "moysklad_list_counterparties")


@pytest.fixture
def fake_moysklad():
    with FakeMoySkladServer(TEST_TOKEN) as server:
        yield server


@pytest.fixture
def moysklad_server(fake_moysklad):
    client = MoySkladClient(token=TEST_TOKEN, api_base=fake_moysklad.base_url)
    yield build_server(lambda: client)
    client.close()


def int_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "integer")


def str_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "string")


def test_tools_are_registered_with_annotations(moysklad_server):
    tools = {tool.name: tool for tool in list_tools(moysklad_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("moysklad_")
        assert tool.description
        annotations = tool.annotations
        assert annotations.readOnlyHint is True
        assert annotations.destructiveHint is False
        assert annotations.openWorldHint is True


def test_list_tools_schema_limits(moysklad_server):
    tools = {tool.name: tool for tool in list_tools(moysklad_server)}
    for name in LIST_TOOLS:
        schema = tools[name].inputSchema
        assert schema.get("required", []) == []
        props = schema["properties"]
        assert props["limit"]["type"] == "integer"
        assert props["limit"]["minimum"] == 1
        assert props["limit"]["maximum"] == 100
        assert props["limit"]["default"] == 20
        assert props["offset"]["type"] == "integer"
        assert props["offset"]["minimum"] == 0
        assert props["offset"]["default"] == 0
        assert str_branch(props["search"]) == {"maxLength": 255, "minLength": 1, "type": "string"}
        assert props["search"]["default"] is None


def test_whoami_returns_compact_employee(moysklad_server, fake_moysklad):
    is_error, text = call_tool(moysklad_server, "moysklad_whoami")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "id": EMPLOYEE_ID,
        "account_id": "59de7a4b-204c-11ec-c0a8-300e00000002",
        "name": "Администратор",
        "full_name": "Администратор Тестовый",
        "uid": "admin@test",
        "email": "admin@example.invalid",
        "position": "Руководитель",
        "archived": False,
    }
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/context/employee"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"
    assert request.headers["accept-encoding"] == "gzip"


def test_list_products_returns_compact_page(moysklad_server, fake_moysklad):
    is_error, text = call_tool(moysklad_server, "moysklad_list_products", {"limit": 2})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "total": 3,
        "next_offset": 2,
        "products": [
            {"id": "product-1", "name": "Футболка базовая", "code": "SKU-001", "article": "TS-001", "archived": False},
            {"id": "product-2", "name": "Кружка керамическая", "code": "SKU-002", "article": "MUG-002", "archived": False},
        ],
    }
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/entity/product"
    assert request.query == {"limit": "2", "offset": "0"}


def test_list_products_with_search_and_offset(moysklad_server, fake_moysklad):
    is_error, text = call_tool(
        moysklad_server,
        "moysklad_list_products",
        {"search": "футболка", "limit": 1, "offset": 1},
    )
    assert is_error is False
    assert json.loads(text) == {
        "count": 1,
        "total": 2,
        "products": [
            {"id": "product-3", "name": "Футболка премиум", "code": "SKU-003", "article": "TS-003", "archived": True}
        ],
    }
    assert fake_moysklad.requests[-1].query == {"limit": "1", "offset": "1", "search": "футболка"}


def test_get_stock_returns_compact_rows(moysklad_server, fake_moysklad):
    is_error, text = call_tool(moysklad_server, "moysklad_get_stock")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 3,
        "total": 3,
        "stock": [
            {
                "id": "product-1",
                "name": "Футболка базовая",
                "code": "SKU-001",
                "article": "TS-001",
                "archived": False,
                "stock": 120,
                "reserve": 15,
                "in_transit": 40,
                "stock_days": 12,
                "uom": "шт",
            },
            {
                "id": "product-2",
                "name": "Кружка керамическая",
                "code": "SKU-002",
                "article": "MUG-002",
                "archived": False,
                "stock": 8,
                "reserve": 0,
                "in_transit": 0,
                "stock_days": 3,
                "uom": "шт",
            },
            {
                "id": "product-3",
                "name": "Футболка премиум",
                "code": "SKU-003",
                "article": "TS-003",
                "archived": True,
                "stock": 0,
                "reserve": 0,
                "in_transit": 0,
                "stock_days": 0,
            },
        ],
    }
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/report/stock/all"
    assert request.query == {"limit": "20", "offset": "0"}
    assert request.headers["accept-encoding"] == "gzip"


def test_get_stock_with_search(moysklad_server, fake_moysklad):
    is_error, text = call_tool(moysklad_server, "moysklad_get_stock", {"search": "кружка", "limit": 5})
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert data["total"] == 1
    assert [row["id"] for row in data["stock"]] == ["product-2"]
    assert fake_moysklad.requests[-1].query == {"limit": "5", "offset": "0", "search": "кружка"}


def test_list_counterparties_returns_compact_page(moysklad_server, fake_moysklad):
    is_error, text = call_tool(moysklad_server, "moysklad_list_counterparties")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 3,
        "total": 3,
        "counterparties": [
            {
                "id": "counterparty-1",
                "name": 'ООО "Ромашка"',
                "code": "C-001",
                "company_type": "legal",
                "email": "sales@romashka.example",
                "phone": "+7 495 000-00-01",
                "inn": "7700000001",
                "archived": False,
            },
            {
                "id": "counterparty-2",
                "name": "ИП Петров",
                "code": "C-002",
                "company_type": "entrepreneur",
                "email": "petrov@example.invalid",
                "inn": "770000000002",
                "archived": False,
            },
            {
                "id": "counterparty-3",
                "name": "Сидоров Иван",
                "company_type": "individual",
                "archived": True,
            },
        ],
    }
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/entity/counterparty"
    assert request.query == {"limit": "20", "offset": "0"}


def test_list_counterparties_with_search_and_offset(moysklad_server, fake_moysklad):
    is_error, text = call_tool(
        moysklad_server,
        "moysklad_list_counterparties",
        {"search": "ромашка", "limit": 10},
    )
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert data["total"] == 1
    assert [item["id"] for item in data["counterparties"]] == ["counterparty-1"]
    assert fake_moysklad.requests[-1].query == {"limit": "10", "offset": "0", "search": "ромашка"}


def test_tool_surfaces_authorization_error_without_token(fake_moysklad):
    fake_moysklad.override(
        "/context/employee",
        status=401,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error": f"Ошибка аутентификации: неверный токен {TEST_TOKEN}",
                        "code": 1056,
                        "moreInfo": "https://dev.moysklad.ru/doc/api/remap/1.2/#/errors/1056",
                    }
                ]
            },
            ensure_ascii=False,
        ),
    )
    client = MoySkladClient(token=TEST_TOKEN, api_base=fake_moysklad.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "moysklad_whoami")
    finally:
        client.close()
    assert is_error is True
    assert TEST_TOKEN not in text
    assert text == (
        "MoySklad API error 401: [1056] Ошибка аутентификации: неверный токен *** "
        "(check MOYSKLAD_TOKEN: the token is invalid, revoked or the employee is blocked)"
    )


def test_tool_surfaces_rate_limit_error(fake_moysklad):
    fake_moysklad.override(
        "/entity/product",
        status=429,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error": "Превышен лимит запросов",
                        "code": 1049,
                        "moreInfo": "https://dev.moysklad.ru/doc/api/remap/1.2/#/errors/1049",
                    }
                ]
            },
            ensure_ascii=False,
        ),
    )
    client = MoySkladClient(token=TEST_TOKEN, api_base=fake_moysklad.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "moysklad_list_products")
    finally:
        client.close()
    assert is_error is True
    assert TEST_TOKEN not in text
    assert "MoySklad rate limit exceeded; wait and retry later" in text


def test_tool_surfaces_invalid_parameters_error(fake_moysklad):
    fake_moysklad.override(
        "/report/stock/all",
        status=412,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error": "Один или несколько параметров запроса указаны неверно",
                        "code": 3000,
                        "moreInfo": "https://dev.moysklad.ru/doc/api/remap/1.2/",
                    }
                ]
            },
            ensure_ascii=False,
        ),
    )
    client = MoySkladClient(token=TEST_TOKEN, api_base=fake_moysklad.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "moysklad_get_stock")
    finally:
        client.close()
    assert is_error is True
    assert "one or more request parameters are invalid: check the tool arguments" in text


@pytest.mark.parametrize(
    "arguments",
    [
        {"limit": 0},
        {"limit": 101},
        {"limit": "many"},
        {"offset": -1},
        {"offset": "first"},
        {"search": ""},
        {"search": "x" * 256},
    ],
)
def test_list_tools_reject_invalid_arguments(moysklad_server, fake_moysklad, arguments):
    for tool in LIST_TOOLS:
        is_error, text = call_tool(moysklad_server, tool, arguments)
        assert is_error is True
        assert text
    assert fake_moysklad.requests == []


def test_missing_token_fails_clearly_on_tool_call(monkeypatch, fake_moysklad):
    monkeypatch.delenv("MOYSKLAD_TOKEN", raising=False)
    monkeypatch.delenv("MOYSKLAD_API_BASE", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "moysklad_whoami")
    assert is_error is True
    assert "Environment variable MOYSKLAD_TOKEN is not set" in text
    assert fake_moysklad.requests == []


def test_default_server_reads_env_and_api_base(fake_moysklad, monkeypatch):
    monkeypatch.setenv("MOYSKLAD_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("MOYSKLAD_API_BASE", fake_moysklad.base_url)
    server = build_server()
    is_error, text = call_tool(server, "moysklad_whoami")
    assert is_error is False
    assert json.loads(text)["id"] == EMPLOYEE_ID
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/context/employee"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"

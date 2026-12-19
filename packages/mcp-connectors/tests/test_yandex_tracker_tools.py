from __future__ import annotations

import json

import pytest

from fake_yandex_tracker import API_PREFIX, TEST_ORG_ID, TEST_TOKEN, FakeYandexTrackerServer
from helpers import call_tool, list_tools
from agentsfera_mcp.yandex_tracker.client import YandexTrackerClient
from agentsfera_mcp.yandex_tracker.server import build_server

ALL_TOOLS = {
    "yandex_tracker_create_issue",
    "yandex_tracker_get_issue",
    "yandex_tracker_get_myself",
    "yandex_tracker_list_issues",
    "yandex_tracker_list_queues",
}

ISSUE_TEST_1_REF = {
    "key": "TEST-1",
    "summary": "Настроить выгрузку отчёта",
    "status": "Открыт",
    "queue": "TEST",
    "type": "Задача",
    "priority": "Средний",
    "assignee": "Иван Петров",
    "updated_at": "2026-01-12T10:30:00.000+0000",
    "created_at": "2026-01-10T09:00:00.000+0000",
}
ISSUE_TEST_2_REF = {
    "key": "TEST-2",
    "summary": "Починить интеграцию с CRM",
    "status": "В работе",
    "queue": "TEST",
    "type": "Ошибка",
    "priority": "Высокий",
    "updated_at": "2026-01-13T12:00:00.000+0000",
    "created_at": "2026-01-11T11:00:00.000+0000",
}


@pytest.fixture
def fake_tracker():
    with FakeYandexTrackerServer(TEST_TOKEN, TEST_ORG_ID) as server:
        yield server


@pytest.fixture
def tracker_server(fake_tracker):
    client = YandexTrackerClient(token=TEST_TOKEN, org_id=TEST_ORG_ID, api_base=fake_tracker.base_url)
    yield build_server(lambda: client)
    client.close()


def str_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "string")


def test_tools_are_registered_with_annotations(tracker_server):
    tools = {tool.name: tool for tool in list_tools(tracker_server)}
    assert set(tools) == ALL_TOOLS
    for name, tool in tools.items():
        assert name.startswith("yandex_tracker_")
        assert tool.description
        annotations = tool.annotations
        assert annotations.openWorldHint is True
        assert annotations.destructiveHint is False
        if name == "yandex_tracker_create_issue":
            assert annotations.readOnlyHint is False
        else:
            assert annotations.readOnlyHint is True


def test_list_issues_and_queues_schema_limits(tracker_server):
    tools = {tool.name: tool for tool in list_tools(tracker_server)}
    schema = tools["yandex_tracker_list_issues"].inputSchema
    assert schema.get("required", []) == []
    props = schema["properties"]
    assert props["limit"]["type"] == "integer"
    assert props["limit"]["minimum"] == 1
    assert props["limit"]["maximum"] == 50
    assert props["limit"]["default"] == 20
    assert props["page"]["type"] == "integer"
    assert props["page"]["minimum"] == 1
    assert props["page"]["default"] == 1
    assert str_branch(props["queue"]) == {"maxLength": 50, "minLength": 1, "type": "string"}
    assert str_branch(props["status"]) == {"maxLength": 50, "minLength": 1, "type": "string"}
    assert str_branch(props["assignee"]) == {"maxLength": 50, "minLength": 1, "type": "string"}
    assert str_branch(props["query"]) == {"maxLength": 1000, "minLength": 1, "type": "string"}
    for name in ("queue", "status", "assignee", "query"):
        assert props[name]["default"] is None
    queues_schema = tools["yandex_tracker_list_queues"].inputSchema
    assert queues_schema.get("required", []) == []
    queues_props = queues_schema["properties"]
    assert queues_props["limit"]["minimum"] == 1
    assert queues_props["limit"]["maximum"] == 50
    assert queues_props["limit"]["default"] == 20
    assert queues_props["page"]["minimum"] == 1
    assert queues_props["page"]["default"] == 1


def test_get_issue_and_create_issue_schemas(tracker_server):
    tools = {tool.name: tool for tool in list_tools(tracker_server)}
    get_schema = tools["yandex_tracker_get_issue"].inputSchema
    assert get_schema["required"] == ["issue_key"]
    issue_key = get_schema["properties"]["issue_key"]
    assert issue_key["type"] == "string"
    assert issue_key["minLength"] == 1
    assert issue_key["maxLength"] == 50
    assert issue_key["pattern"] == "^[A-Za-z0-9_-]+$"
    create_schema = tools["yandex_tracker_create_issue"].inputSchema
    assert create_schema["required"] == ["queue", "summary"]
    props = create_schema["properties"]
    assert props["queue"]["pattern"] == "^[A-Za-z0-9_-]+$"
    assert props["queue"]["maxLength"] == 50
    assert props["summary"]["minLength"] == 1
    assert props["summary"]["maxLength"] == 255
    assert str_branch(props["description"]) == {"maxLength": 4000, "minLength": 1, "type": "string"}
    assert props["description"]["default"] is None
    assert str_branch(props["issue_type"]) == {"maxLength": 50, "minLength": 1, "type": "string"}
    assert props["issue_type"]["default"] is None


def test_get_myself_returns_compact_user(tracker_server, fake_tracker):
    is_error, text = call_tool(tracker_server, "yandex_tracker_get_myself")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "uid": 1200001,
        "login": "username",
        "display": "Иван Петров",
        "email": "ivan@example.invalid",
        "first_name": "Иван",
        "last_name": "Петров",
        "admin": False,
        "has_license": True,
        "dismissed": False,
        "organization": "Ромашка",
    }
    request = fake_tracker.requests[-1]
    assert request.path == f"{API_PREFIX}/myself"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["x-org-id"] == TEST_ORG_ID


def test_list_issues_returns_compact_page_with_filter(tracker_server, fake_tracker):
    is_error, text = call_tool(tracker_server, "yandex_tracker_list_issues", {"queue": "TEST", "limit": 2})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "page": 1,
        "total": 3,
        "pages": 2,
        "has_more": True,
        "issues": [ISSUE_TEST_1_REF, ISSUE_TEST_2_REF],
    }
    request = fake_tracker.requests[-1]
    assert request.http_method == "POST"
    assert request.path == f"{API_PREFIX}/issues/_search"
    assert request.query == {"perPage": "2", "page": "1"}
    assert request.json_body == {"filter": {"queue": "TEST"}}


def test_list_issues_with_query_and_page(tracker_server, fake_tracker):
    is_error, text = call_tool(
        tracker_server,
        "yandex_tracker_list_issues",
        {"query": "интеграцию", "limit": 1, "page": 1},
    )
    assert is_error is False
    assert json.loads(text) == {
        "count": 1,
        "page": 1,
        "total": 1,
        "pages": 1,
        "has_more": False,
        "issues": [ISSUE_TEST_2_REF],
    }
    request = fake_tracker.requests[-1]
    assert request.query == {"perPage": "1", "page": "1"}
    assert request.json_body == {"query": "интеграцию"}


def test_list_issues_rejects_query_combined_with_filter(tracker_server, fake_tracker):
    is_error, text = call_tool(
        tracker_server,
        "yandex_tracker_list_issues",
        {"query": "Queue: TEST", "queue": "TEST"},
    )
    assert is_error is True
    assert "Pass either query or queue/status/assignee filter fields, not both" in text
    assert fake_tracker.requests == []


def test_get_issue_returns_compact_issue(tracker_server, fake_tracker):
    is_error, text = call_tool(tracker_server, "yandex_tracker_get_issue", {"issue_key": "TEST-1"})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "key": "TEST-1",
        "id": "600000000000000000000001",
        "summary": "Настроить выгрузку отчёта",
        "status": "Открыт",
        "queue": "TEST",
        "type": "Задача",
        "priority": "Средний",
        "assignee": "Иван Петров",
        "created_by": "Иван Петров",
        "created_at": "2026-01-10T09:00:00.000+0000",
        "updated_at": "2026-01-12T10:30:00.000+0000",
        "tags": ["отчёт"],
        "description": "Собрать данные из CRM и выгрузить в отчёт.",
    }
    assert fake_tracker.requests[-1].path == f"{API_PREFIX}/issues/TEST-1"


def test_get_issue_not_found_is_a_tool_error(tracker_server, fake_tracker):
    is_error, text = call_tool(tracker_server, "yandex_tracker_get_issue", {"issue_key": "TEST-999"})
    assert is_error is True
    assert text == (
        "Yandex Tracker API error 404: Issue not found "
        "(check YANDEX_TRACKER_API_BASE, the resource path and the issue key)"
    )
    assert fake_tracker.requests[-1].path == f"{API_PREFIX}/issues/TEST-999"


def test_create_issue_sends_fields_and_returns_compact_issue(tracker_server, fake_tracker):
    is_error, text = call_tool(
        tracker_server,
        "yandex_tracker_create_issue",
        {
            "queue": "TEST",
            "summary": "Новая задача",
            "description": "Проверить настройки",
            "issue_type": "bug",
        },
    )
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "key": "TEST-4",
        "id": "600000000000000000000005",
        "summary": "Новая задача",
        "status": "Открыт",
        "queue": "TEST",
        "type": "Ошибка",
        "priority": "Средний",
        "created_by": "Иван Петров",
        "created_at": "2026-12-20T09:00:00.000+0000",
        "updated_at": "2026-12-20T09:00:00.000+0000",
        "description": "Проверить настройки",
    }
    request = fake_tracker.requests[-1]
    assert request.http_method == "POST"
    assert request.path == f"{API_PREFIX}/issues"
    assert request.json_body == {
        "queue": "TEST",
        "summary": "Новая задача",
        "description": "Проверить настройки",
        "type": "bug",
    }
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["x-org-id"] == TEST_ORG_ID


def test_create_issue_minimal_body(tracker_server, fake_tracker):
    is_error, text = call_tool(
        tracker_server,
        "yandex_tracker_create_issue",
        {"queue": "DEV", "summary": "Вторая задача"},
    )
    assert is_error is False
    data = json.loads(text)
    assert data["key"] == "DEV-2"
    assert data["type"] == "Задача"
    assert "description" not in data
    assert fake_tracker.requests[-1].json_body == {"queue": "DEV", "summary": "Вторая задача"}


def test_create_issue_surfaces_queue_not_found(tracker_server, fake_tracker):
    is_error, text = call_tool(
        tracker_server,
        "yandex_tracker_create_issue",
        {"queue": "NOPE", "summary": "Задача"},
    )
    assert is_error is True
    assert text == (
        "Yandex Tracker API error 404: Queue not found "
        "(check YANDEX_TRACKER_API_BASE, the resource path and the issue key)"
    )


def test_list_queues_returns_compact_page(tracker_server, fake_tracker):
    is_error, text = call_tool(tracker_server, "yandex_tracker_list_queues", {"limit": 1})
    assert is_error is False
    assert json.loads(text) == {
        "count": 1,
        "page": 1,
        "total": 2,
        "pages": 2,
        "has_more": True,
        "queues": [
            {
                "key": "TEST",
                "id": "3",
                "name": "Test",
                "description": "Тестовая очередь",
                "lead": "Иван Петров",
            }
        ],
    }
    request = fake_tracker.requests[-1]
    assert request.path == f"{API_PREFIX}/queues"
    assert request.query == {"perPage": "1", "page": "1"}


def test_tool_surfaces_authorization_error_without_token(fake_tracker):
    fake_tracker.override(
        "/myself",
        status=401,
        body=json.dumps(
            {
                "errors": "Unauthorized",
                "errorMessages": [f"Unauthorized: token {TEST_TOKEN} is invalid"],
                "statusCode": 401,
            },
            ensure_ascii=False,
        ),
    )
    client = YandexTrackerClient(token=TEST_TOKEN, org_id=TEST_ORG_ID, api_base=fake_tracker.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "yandex_tracker_get_myself")
    finally:
        client.close()
    assert is_error is True
    assert TEST_TOKEN not in text
    assert text == (
        "Yandex Tracker API error 401: Unauthorized: token *** is invalid "
        "(check YANDEX_TRACKER_TOKEN and YANDEX_TRACKER_ORG_ID: the token is invalid or expired, "
        "or the organization header does not match)"
    )


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("yandex_tracker_list_issues", {"limit": 0}),
        ("yandex_tracker_list_issues", {"limit": 51}),
        ("yandex_tracker_list_issues", {"limit": "many"}),
        ("yandex_tracker_list_issues", {"page": 0}),
        ("yandex_tracker_list_issues", {"page": "first"}),
        ("yandex_tracker_list_issues", {"queue": ""}),
        ("yandex_tracker_list_issues", {"queue": "x" * 51}),
        ("yandex_tracker_list_issues", {"status": ""}),
        ("yandex_tracker_list_issues", {"assignee": ""}),
        ("yandex_tracker_list_issues", {"query": ""}),
        ("yandex_tracker_list_issues", {"query": "x" * 1001}),
        ("yandex_tracker_list_queues", {"limit": 0}),
        ("yandex_tracker_list_queues", {"limit": 51}),
        ("yandex_tracker_list_queues", {"page": 0}),
        ("yandex_tracker_get_issue", {}),
        ("yandex_tracker_get_issue", {"issue_key": ""}),
        ("yandex_tracker_get_issue", {"issue_key": "TEST/1"}),
        ("yandex_tracker_get_issue", {"issue_key": "ТЕСТ-1"}),
        ("yandex_tracker_create_issue", {}),
        ("yandex_tracker_create_issue", {"queue": "TEST"}),
        ("yandex_tracker_create_issue", {"summary": "Задача"}),
        ("yandex_tracker_create_issue", {"queue": "TEST", "summary": ""}),
        ("yandex_tracker_create_issue", {"queue": "TEST", "summary": "x" * 256}),
        ("yandex_tracker_create_issue", {"queue": "", "summary": "Задача"}),
        ("yandex_tracker_create_issue", {"queue": "TEST/1", "summary": "Задача"}),
        ("yandex_tracker_create_issue", {"queue": "TEST", "summary": "Задача", "description": ""}),
        ("yandex_tracker_create_issue", {"queue": "TEST", "summary": "Задача", "issue_type": ""}),
    ],
)
def test_tools_reject_invalid_arguments(tracker_server, fake_tracker, tool, arguments):
    is_error, text = call_tool(tracker_server, tool, arguments)
    assert is_error is True
    assert text
    assert fake_tracker.requests == []


def test_missing_env_fails_clearly_on_tool_call(monkeypatch, fake_tracker):
    for name in (
        "YANDEX_TRACKER_TOKEN",
        "YANDEX_TRACKER_ORG_ID",
        "YANDEX_TRACKER_ORG_HEADER",
        "YANDEX_TRACKER_AUTH_SCHEME",
        "YANDEX_TRACKER_API_BASE",
    ):
        monkeypatch.delenv(name, raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "yandex_tracker_get_myself")
    assert is_error is True
    assert "Environment variable YANDEX_TRACKER_TOKEN is not set" in text
    assert fake_tracker.requests == []
    monkeypatch.setenv("YANDEX_TRACKER_TOKEN", TEST_TOKEN)
    server = build_server()
    is_error, text = call_tool(server, "yandex_tracker_get_myself")
    assert is_error is True
    assert "Environment variable YANDEX_TRACKER_ORG_ID is not set" in text
    assert fake_tracker.requests == []


def test_default_server_reads_env_with_default_headers(fake_tracker, monkeypatch):
    monkeypatch.setenv("YANDEX_TRACKER_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("YANDEX_TRACKER_ORG_ID", TEST_ORG_ID)
    monkeypatch.setenv("YANDEX_TRACKER_API_BASE", fake_tracker.base_url)
    monkeypatch.delenv("YANDEX_TRACKER_ORG_HEADER", raising=False)
    monkeypatch.delenv("YANDEX_TRACKER_AUTH_SCHEME", raising=False)
    server = build_server()
    is_error, text = call_tool(server, "yandex_tracker_get_myself")
    assert is_error is False
    assert json.loads(text)["login"] == "username"
    request = fake_tracker.requests[-1]
    assert request.path == f"{API_PREFIX}/myself"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["x-org-id"] == TEST_ORG_ID


def test_default_server_reads_cloud_org_header_and_bearer_scheme(monkeypatch):
    with FakeYandexTrackerServer(TEST_TOKEN, TEST_ORG_ID, org_header="X-Cloud-Org-ID", auth_scheme="Bearer") as server:
        monkeypatch.setenv("YANDEX_TRACKER_TOKEN", TEST_TOKEN)
        monkeypatch.setenv("YANDEX_TRACKER_ORG_ID", TEST_ORG_ID)
        monkeypatch.setenv("YANDEX_TRACKER_API_BASE", server.base_url)
        monkeypatch.setenv("YANDEX_TRACKER_ORG_HEADER", "X-Cloud-Org-ID")
        monkeypatch.setenv("YANDEX_TRACKER_AUTH_SCHEME", "Bearer")
        tracker = build_server()
        is_error, text = call_tool(tracker, "yandex_tracker_get_myself")
        assert is_error is False
        assert json.loads(text)["login"] == "username"
        request = server.requests[-1]
        assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"
        assert request.headers["x-cloud-org-id"] == TEST_ORG_ID
        assert "x-org-id" not in request.headers

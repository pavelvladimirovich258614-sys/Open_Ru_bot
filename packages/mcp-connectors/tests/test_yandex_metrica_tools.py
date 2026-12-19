from __future__ import annotations

import json

import pytest

from fake_yandex_metrica import COUNTER_ID, SECOND_COUNTER_ID, TEST_TOKEN, FakeYandexMetricaServer
from helpers import call_tool, list_tools
from agentsfera_mcp.yandex_metrica.client import YandexMetricaClient
from agentsfera_mcp.yandex_metrica.server import build_server

ALL_TOOLS = {
    "yandex_metrica_get_counter",
    "yandex_metrica_get_stats",
    "yandex_metrica_list_counters",
    "yandex_metrica_list_goals",
}

COMPACT_COUNTER = {
    "id": COUNTER_ID,
    "name": "Сайт агентства",
    "site": "agency.example",
    "status": "Active",
    "type": "simple",
    "permission": "own",
    "owner_login": "test-user",
    "time_zone_name": "Europe/Moscow",
    "create_time": "2024-01-15T10:00:00Z",
}

COMPACT_SECOND_COUNTER = {
    "id": SECOND_COUNTER_ID,
    "name": "Интернет-магазин",
    "site": "shop.example",
    "status": "Active",
    "type": "simple",
    "permission": "view",
    "owner_login": "test-user",
    "time_zone_name": "Asia/Yekaterinburg",
    "create_time": "2024-06-01T08:30:00Z",
}

COMPACT_GOALS = {
    "count": 3,
    "goals": [
        {
            "id": 1001,
            "name": "Заявка отправлена",
            "type": "action",
            "status": "Active",
            "goal_source": "user",
            "is_favorite": True,
            "default_price": 500.0,
            "conditions": [{"type": "contain", "url": "/thanks"}],
        },
        {
            "id": 1002,
            "name": "Посещение страницы контактов",
            "type": "url",
            "status": "Active",
            "goal_source": "user",
            "is_favorite": False,
            "conditions": [{"type": "contain", "url": "/contacts"}],
        },
        {
            "id": 1003,
            "name": "Звонок",
            "type": "visit_duration",
            "status": "Archived",
            "goal_source": "auto",
            "is_favorite": False,
        },
    ],
}


@pytest.fixture
def fake_metrica():
    with FakeYandexMetricaServer(TEST_TOKEN) as server:
        yield server


@pytest.fixture
def metrica_server(fake_metrica):
    client = YandexMetricaClient(token=TEST_TOKEN, api_base=fake_metrica.base_url)
    yield build_server(lambda: client)
    client.close()


def str_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "string")


def test_tools_are_registered_with_annotations(metrica_server):
    tools = {tool.name: tool for tool in list_tools(metrica_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("yandex_metrica_")
        assert tool.description
        annotations = tool.annotations
        assert annotations.readOnlyHint is True
        assert annotations.destructiveHint is False
        assert annotations.openWorldHint is True


def test_tool_schemas_have_limits_and_patterns(metrica_server):
    tools = {tool.name: tool for tool in list_tools(metrica_server)}
    stats = tools["yandex_metrica_get_stats"].inputSchema
    assert set(stats["required"]) == {"counter_id", "metrics"}
    props = stats["properties"]
    assert props["counter_id"]["type"] == "integer"
    assert props["counter_id"]["minimum"] == 1
    assert props["metrics"]["type"] == "string"
    assert "pattern" in props["metrics"]
    assert props["date1"]["default"] == "6daysAgo"
    assert props["date2"]["default"] == "today"
    assert "pattern" in props["date1"]
    assert props["limit"]["type"] == "integer"
    assert props["limit"]["minimum"] == 1
    assert props["limit"]["maximum"] == 100
    assert props["limit"]["default"] == 20
    dimensions_branch = str_branch(props["dimensions"])
    assert dimensions_branch["maxLength"] == 1000
    assert "pattern" in dimensions_branch
    assert props["dimensions"]["default"] is None
    filters_branch = str_branch(props["filters"])
    assert filters_branch == {"maxLength": 10000, "minLength": 1, "type": "string"}
    assert props["filters"]["default"] is None
    for name in ("yandex_metrica_get_counter", "yandex_metrica_list_goals"):
        schema = tools[name].inputSchema
        assert schema["required"] == ["counter_id"]
        assert schema["properties"]["counter_id"]["minimum"] == 1
    counters = tools["yandex_metrica_list_counters"].inputSchema
    assert counters.get("required", []) == []
    assert counters["properties"]["limit"]["maximum"] == 100
    assert counters["properties"]["limit"]["default"] == 20
    assert str_branch(counters["properties"]["search"]) == {"maxLength": 255, "minLength": 1, "type": "string"}


def test_list_counters_returns_compact_page(metrica_server, fake_metrica):
    is_error, text = call_tool(metrica_server, "yandex_metrica_list_counters")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "total": 2,
        "counters": [COMPACT_COUNTER, COMPACT_SECOND_COUNTER],
    }
    request = fake_metrica.requests[-1]
    assert request.path == "/management/v1/counters"
    assert request.query == {"per_page": "20"}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_list_counters_with_search_and_limit(metrica_server, fake_metrica):
    is_error, text = call_tool(
        metrica_server,
        "yandex_metrica_list_counters",
        {"search": "магазин", "limit": 1},
    )
    assert is_error is False
    assert json.loads(text) == {"count": 1, "total": 1, "counters": [COMPACT_SECOND_COUNTER]}
    request = fake_metrica.requests[-1]
    assert request.query == {"per_page": "1", "search_string": "магазин"}
    assert request.raw_query.isascii()


def test_list_counters_search_matches_site(metrica_server, fake_metrica):
    is_error, text = call_tool(metrica_server, "yandex_metrica_list_counters", {"search": "agency.example"})
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert data["total"] == 1
    assert data["counters"] == [COMPACT_COUNTER]
    assert fake_metrica.requests[-1].query == {"per_page": "20", "search_string": "agency.example"}


def test_get_counter_returns_compact_counter(metrica_server, fake_metrica):
    is_error, text = call_tool(metrica_server, "yandex_metrica_get_counter", {"counter_id": COUNTER_ID})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == COMPACT_COUNTER
    request = fake_metrica.requests[-1]
    assert request.path == f"/management/v1/counter/{COUNTER_ID}"
    assert request.query == {}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_list_goals_returns_compact_goals(metrica_server, fake_metrica):
    is_error, text = call_tool(metrica_server, "yandex_metrica_list_goals", {"counter_id": COUNTER_ID})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == COMPACT_GOALS
    request = fake_metrica.requests[-1]
    assert request.path == f"/management/v1/counter/{COUNTER_ID}/goals"
    assert request.query == {}


def test_get_stats_returns_compact_table(metrica_server, fake_metrica):
    is_error, text = call_tool(
        metrica_server,
        "yandex_metrica_get_stats",
        {
            "counter_id": COUNTER_ID,
            "metrics": "ym:s:visits,ym:s:users",
            "date1": "2026-12-01",
            "date2": "2026-12-07",
            "dimensions": "ym:s:trafficSource",
            "filters": "ym:s:trafficSource=='organic'",
            "limit": 10,
        },
    )
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "total_rows": 2,
        "date1": "2026-12-01",
        "date2": "2026-12-07",
        "sampled": False,
        "contains_sensitive_data": False,
        "sample_share": 1.0,
        "totals": [1234, 1236],
        "rows": [
            {
                "dimensions": [{"name": "Переходы из поисковых систем", "id": "organic"}],
                "metrics": [800, 801],
            },
            {
                "dimensions": [{"name": "Прямые заходы", "id": "direct"}],
                "metrics": [434, 435],
            },
        ],
    }
    request = fake_metrica.requests[-1]
    assert request.path == "/stat/v1/data"
    assert request.query == {
        "ids": str(COUNTER_ID),
        "metrics": "ym:s:visits,ym:s:users",
        "date1": "2026-12-01",
        "date2": "2026-12-07",
        "limit": "10",
        "dimensions": "ym:s:trafficSource",
        "filters": "ym:s:trafficSource=='organic'",
    }
    assert request.raw_query.isascii()
    assert " " not in request.raw_query


def test_get_stats_without_dimensions_returns_single_row(metrica_server, fake_metrica):
    is_error, text = call_tool(
        metrica_server,
        "yandex_metrica_get_stats",
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits"},
    )
    assert is_error is False
    assert json.loads(text) == {
        "count": 1,
        "total_rows": 1,
        "date1": "6daysAgo",
        "date2": "today",
        "sampled": False,
        "contains_sensitive_data": False,
        "sample_share": 1.0,
        "totals": [1234],
        "rows": [{"metrics": [1234]}],
    }
    request = fake_metrica.requests[-1]
    assert request.query == {
        "ids": str(COUNTER_ID),
        "metrics": "ym:s:visits",
        "date1": "6daysAgo",
        "date2": "today",
        "limit": "20",
    }
    assert "dimensions" not in request.query
    assert "filters" not in request.query


def test_get_stats_limit_truncates_rows_but_keeps_total_rows(metrica_server, fake_metrica):
    is_error, text = call_tool(
        metrica_server,
        "yandex_metrica_get_stats",
        {
            "counter_id": COUNTER_ID,
            "metrics": "ym:s:visits",
            "dimensions": "ym:s:trafficSource,ym:s:regionCountry",
            "limit": 1,
        },
    )
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert data["total_rows"] == 2
    assert data["totals"] == [1234]
    assert data["rows"] == [
        {
            "dimensions": [
                {"name": "Переходы из поисковых систем", "id": "organic"},
                {"name": "group-1", "id": "g1"},
            ],
            "metrics": [800],
        }
    ]
    assert fake_metrica.requests[-1].query == {
        "ids": str(COUNTER_ID),
        "metrics": "ym:s:visits",
        "date1": "6daysAgo",
        "date2": "today",
        "limit": "1",
        "dimensions": "ym:s:trafficSource,ym:s:regionCountry",
    }


def test_tool_surfaces_authorization_error_without_token(fake_metrica):
    fake_metrica.override(
        "/management/v1/counters",
        status=401,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error_type": "unauthorized",
                        "message": f"Неавторизованный пользователь: токен {TEST_TOKEN}",
                    }
                ],
                "code": 401,
                "message": "Неавторизованный пользователь",
            },
            ensure_ascii=False,
        ),
    )
    client = YandexMetricaClient(token=TEST_TOKEN, api_base=fake_metrica.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "yandex_metrica_list_counters")
    finally:
        client.close()
    assert is_error is True
    assert TEST_TOKEN not in text
    assert text == (
        "Yandex Metrica API error 401: [unauthorized] Неавторизованный пользователь: токен *** "
        "(check YANDEX_METRICA_TOKEN: the OAuth token is missing, expired or invalid)"
    )


def test_tool_surfaces_not_found_error(metrica_server):
    is_error, text = call_tool(metrica_server, "yandex_metrica_get_counter", {"counter_id": 999})
    assert is_error is True
    assert text == (
        "Yandex Metrica API error 404: [not_found] Счетчик не найден "
        "(check counter_id and YANDEX_METRICA_API_BASE: the counter or goal was not found)"
    )


def test_tool_surfaces_validation_error_from_api(fake_metrica):
    fake_metrica.override(
        "/stat/v1/data",
        status=400,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error_type": "invalid_parameter",
                        "message": "Неверно задан параметр",
                        "location": "metrics",
                    }
                ],
                "code": 400,
                "message": "Неверно задан параметр",
            },
            ensure_ascii=False,
        ),
    )
    client = YandexMetricaClient(token=TEST_TOKEN, api_base=fake_metrica.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(
            server,
            "yandex_metrica_get_stats",
            {"counter_id": COUNTER_ID, "metrics": "ym:s:visits"},
        )
    finally:
        client.close()
    assert is_error is True
    assert text == (
        "Yandex Metrica API error 400: [invalid_parameter] Неверно задан параметр "
        "(check the query parameters: counter_id, metrics, dimensions, date1, date2, limit and filters)"
    )


def test_tool_surfaces_quota_error(fake_metrica):
    fake_metrica.override(
        "/stat/v1/data",
        status=429,
        body=json.dumps(
            {
                "errors": [{"error_type": "quota_requests_by_uid", "message": "Превышен лимит запросов"}],
                "code": 429,
                "message": "Превышен лимит запросов",
            },
            ensure_ascii=False,
        ),
    )
    client = YandexMetricaClient(token=TEST_TOKEN, api_base=fake_metrica.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(
            server,
            "yandex_metrica_get_stats",
            {"counter_id": COUNTER_ID, "metrics": "ym:s:visits"},
        )
    finally:
        client.close()
    assert is_error is True
    assert "Yandex Metrica API quota exceeded; wait and retry later" in text


TOO_MANY_METRICS = ",".join(f"ym:s:metric{i}" for i in range(21))
TOO_MANY_DIMENSIONS = ",".join(f"ym:s:dimension{i}" for i in range(11))


@pytest.mark.parametrize(
    "arguments",
    [
        {"counter_id": 0, "metrics": "ym:s:visits"},
        {"counter_id": "abc", "metrics": "ym:s:visits"},
        {"counter_id": COUNTER_ID},
        {"metrics": "ym:s:visits"},
        {"counter_id": COUNTER_ID, "metrics": ""},
        {"counter_id": COUNTER_ID, "metrics": "visits"},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits,"},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits, ym:s:users"},
        {"counter_id": COUNTER_ID, "metrics": TOO_MANY_METRICS},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "dimensions": "trafficSource"},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "dimensions": TOO_MANY_DIMENSIONS},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "limit": 0},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "limit": 101},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "limit": "many"},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "date1": "2026/12/01"},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "date1": "5 days ago"},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "date2": "tomorrow"},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "filters": ""},
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits", "filters": "x" * 10001},
    ],
)
def test_stats_rejects_invalid_arguments(metrica_server, fake_metrica, arguments):
    is_error, text = call_tool(metrica_server, "yandex_metrica_get_stats", arguments)
    assert is_error is True
    assert text
    assert fake_metrica.requests == []


@pytest.mark.parametrize(
    "arguments",
    [{"counter_id": 0}, {"counter_id": -5}, {"counter_id": "first"}, {}],
)
@pytest.mark.parametrize("tool", ["yandex_metrica_get_counter", "yandex_metrica_list_goals"])
def test_counter_tools_reject_invalid_arguments(metrica_server, fake_metrica, tool, arguments):
    is_error, text = call_tool(metrica_server, tool, arguments)
    assert is_error is True
    assert text
    assert fake_metrica.requests == []


@pytest.mark.parametrize(
    "arguments",
    [{"limit": 0}, {"limit": 101}, {"limit": "many"}, {"search": ""}, {"search": "x" * 256}],
)
def test_list_counters_rejects_invalid_arguments(metrica_server, fake_metrica, arguments):
    is_error, text = call_tool(metrica_server, "yandex_metrica_list_counters", arguments)
    assert is_error is True
    assert text
    assert fake_metrica.requests == []


def test_stats_accepts_hit_and_ad_prefixes(metrica_server, fake_metrica):
    is_error, _ = call_tool(
        metrica_server,
        "yandex_metrica_get_stats",
        {
            "counter_id": COUNTER_ID,
            "metrics": "ym:pv:pageviews,ym:pv:users",
            "dimensions": "ym:dl:URLPath",
            "date1": "yesterday",
            "date2": "today",
        },
    )
    assert is_error is False
    is_error, _ = call_tool(
        metrica_server,
        "yandex_metrica_get_stats",
        {
            "counter_id": COUNTER_ID,
            "metrics": "ym:ad:clicks,ym:ad:impressions",
            "date1": "2026-01-01",
            "date2": "2026-01-31",
        },
    )
    assert is_error is False
    assert fake_metrica.requests[-2].query["metrics"] == "ym:pv:pageviews,ym:pv:users"
    assert fake_metrica.requests[-1].query["metrics"] == "ym:ad:clicks,ym:ad:impressions"


def test_missing_token_fails_clearly_on_tool_call(monkeypatch, fake_metrica):
    monkeypatch.delenv("YANDEX_METRICA_TOKEN", raising=False)
    monkeypatch.delenv("YANDEX_METRICA_API_BASE", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "yandex_metrica_list_counters")
    assert is_error is True
    assert "Environment variable YANDEX_METRICA_TOKEN is not set" in text
    is_error, text = call_tool(
        server,
        "yandex_metrica_get_stats",
        {"counter_id": COUNTER_ID, "metrics": "ym:s:visits"},
    )
    assert is_error is True
    assert "Environment variable YANDEX_METRICA_TOKEN is not set" in text
    assert fake_metrica.requests == []


def test_default_server_reads_env_and_api_base(fake_metrica, monkeypatch):
    monkeypatch.setenv("YANDEX_METRICA_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("YANDEX_METRICA_API_BASE", fake_metrica.base_url)
    server = build_server()
    is_error, text = call_tool(server, "yandex_metrica_list_counters")
    assert is_error is False
    assert json.loads(text)["total"] == 2
    request = fake_metrica.requests[-1]
    assert request.path == "/management/v1/counters"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"

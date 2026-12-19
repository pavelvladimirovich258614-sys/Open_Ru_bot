from __future__ import annotations

import json
import socket

import pytest

from fake_vk import GROUP, TEST_TOKEN, FakeVkServer
from agentsfera_mcp.runtime import ConfigError, ConnectorError, USER_AGENT
from agentsfera_mcp.vk.client import (
    API_BASE_ENV,
    API_VERSION_ENV,
    DEFAULT_API_BASE,
    DEFAULT_API_VERSION,
    GROUP_FIELDS,
    TOKEN_ENV,
    USER_FIELDS,
    VkClient,
)


@pytest.fixture
def fake_vk():
    with FakeVkServer(TEST_TOKEN) as server:
        yield server


def make_client(server: FakeVkServer, **kwargs) -> VkClient:
    return VkClient(token=TEST_TOKEN, api_base=server.base_url, **kwargs)


def test_get_me_posts_form_with_version_and_bearer_header(fake_vk):
    client = make_client(fake_vk)
    try:
        me = client.get_me()
    finally:
        client.close()
    assert me["id"] == 1001
    assert me["screen_name"] == "ivan_test"
    assert len(fake_vk.requests) == 1
    request = fake_vk.requests[0]
    assert request.http_method == "POST"
    assert request.path == "/method/users.get"
    assert request.form == {"fields": USER_FIELDS, "v": "5.199"}
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"
    assert request.headers["user-agent"] == USER_AGENT
    assert request.headers["content-type"].startswith("application/x-www-form-urlencoded")
    assert TEST_TOKEN not in request.path
    assert TEST_TOKEN not in json.dumps(request.form)


def test_get_user_with_ids(fake_vk):
    client = make_client(fake_vk)
    try:
        users = client.get_user("1001,1002")
    finally:
        client.close()
    assert [user["id"] for user in users] == [1001, 1002]
    assert fake_vk.requests[-1].path == "/method/users.get"
    assert fake_vk.requests[-1].form == {
        "user_ids": "1001,1002",
        "fields": USER_FIELDS,
        "v": "5.199",
    }


def test_get_group_by_screen_name(fake_vk):
    client = make_client(fake_vk)
    try:
        group = client.get_group("agentsfera_test")
    finally:
        client.close()
    assert group["id"] == 555
    assert group["name"] == "AgentSfera Test Community"
    assert fake_vk.requests[-1].path == "/method/groups.getById"
    assert fake_vk.requests[-1].form == {
        "group_id": "agentsfera_test",
        "fields": GROUP_FIELDS,
        "v": "5.199",
    }


@pytest.mark.parametrize(
    "response",
    [
        [dict(GROUP)],
        {"count": 1, "items": [dict(GROUP)]},
        {"groups": [dict(GROUP)], "profiles": []},
    ],
)
def test_get_group_accepts_documented_response_shapes(fake_vk, response):
    fake_vk.override("groups.getById", status=200, body=json.dumps({"response": response}))
    client = make_client(fake_vk)
    try:
        group = client.get_group("555")
    finally:
        client.close()
    assert group["id"] == 555


def test_send_message_generates_random_id_when_omitted(fake_vk):
    client = make_client(fake_vk)
    try:
        message_id = client.send_message(peer_id=2000000001, message="Привет!")
    finally:
        client.close()
    assert message_id == 12345
    request = fake_vk.requests[-1]
    assert request.path == "/method/messages.send"
    form = dict(request.form)
    random_id = int(form.pop("random_id"))
    assert 1 <= random_id <= 2**31 - 1
    assert form == {"peer_id": "2000000001", "message": "Привет!", "v": "5.199"}


def test_send_message_with_user_id_and_options(fake_vk):
    client = make_client(fake_vk)
    try:
        message_id = client.send_message(
            user_id=1001,
            message="hi",
            random_id=777,
            dont_parse_links=True,
            disable_mentions=True,
        )
    finally:
        client.close()
    assert message_id == 12345
    assert fake_vk.requests[-1].form == {
        "user_id": "1001",
        "message": "hi",
        "random_id": "777",
        "dont_parse_links": "1",
        "disable_mentions": "1",
        "v": "5.199",
    }


def test_send_message_false_flags_are_omitted(fake_vk):
    client = make_client(fake_vk)
    try:
        client.send_message(user_id=1001, message="hi", random_id=1, dont_parse_links=False, disable_mentions=False)
    finally:
        client.close()
    assert fake_vk.requests[-1].form == {
        "user_id": "1001",
        "message": "hi",
        "random_id": "1",
        "v": "5.199",
    }


def test_send_message_requires_exactly_one_target(fake_vk):
    client = make_client(fake_vk)
    try:
        with pytest.raises(ConnectorError) as neither:
            client.send_message(message="hi")
        with pytest.raises(ConnectorError) as both:
            client.send_message(message="hi", peer_id=2000000001, user_id=1001)
    finally:
        client.close()
    assert "exactly one of peer_id or user_id" in str(neither.value)
    assert "exactly one of peer_id or user_id" in str(both.value)
    assert fake_vk.requests == []


def test_authorization_error_is_actionable_and_redacts_token(fake_vk):
    fake_vk.override(
        "users.get",
        status=200,
        body=json.dumps(
            {"error": {"error_code": 5, "error_msg": f"User authorization failed: invalid access_token ({TEST_TOKEN})."}}
        ),
    )
    client = make_client(fake_vk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "VK API error 5: User authorization failed: invalid access_token (***). "
        "(user authorization failed: check VK_ACCESS_TOKEN)"
    )
    assert TEST_TOKEN not in message


def test_rate_limit_error_has_retry_hint(fake_vk):
    fake_vk.override(
        "users.get",
        status=200,
        body=json.dumps({"error": {"error_code": 6, "error_msg": "Too many requests per second"}}),
    )
    client = make_client(fake_vk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "VK API error 6: Too many requests per second (VK limits request rate; wait and retry later)"
    )


def test_captcha_error_has_hint(fake_vk):
    fake_vk.override(
        "messages.send",
        status=200,
        body=json.dumps({"error": {"error_code": 14, "error_msg": "Captcha needed"}}),
    )
    client = make_client(fake_vk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.send_message(user_id=1001, message="hi", random_id=5)
    finally:
        client.close()
    assert str(excinfo.value) == (
        "VK API error 14: Captcha needed (VK requires captcha; wait and retry later or reduce request rate)"
    )


def test_dialog_error_from_fake_server_has_hint(fake_vk):
    client = make_client(fake_vk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.send_message(user_id=999999, message="hi", random_id=5)
    finally:
        client.close()
    assert str(excinfo.value) == (
        "VK API error 901: Can't send messages for users without dialogs "
        "(the user has no dialog with the community, so the message was not sent)"
    )


def test_non_json_server_error_is_actionable_and_redacted(fake_vk):
    fake_vk.override("users.get", status=502, body="<html>Bad Gateway</html>")
    client = make_client(fake_vk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "VK API error 502: unexpected non-JSON response (Bad Gateway)"
    assert TEST_TOKEN not in message


def test_response_without_envelope_is_reported(fake_vk):
    fake_vk.override("users.get", status=200, body=json.dumps({"unexpected": True}))
    client = make_client(fake_vk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    assert str(excinfo.value) == "VK API error 200: unexpected response without response or error fields (OK)"


@pytest.mark.parametrize(
    ("method", "response"),
    [
        ("users.get", "not-a-list"),
        ("messages.send", ["array-instead-of-id"]),
        ("groups.getById", "not-a-list-or-object"),
        ("groups.getById", {"groups": []}),
    ],
)
def test_unexpected_result_shape_is_reported(fake_vk, method, response):
    fake_vk.override(method, status=200, body=json.dumps({"response": response}))
    client = make_client(fake_vk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            if method == "users.get":
                client.get_me()
            elif method == "messages.send":
                client.send_message(user_id=1001, message="hi", random_id=5)
            else:
                client.get_group("555")
    finally:
        client.close()
    message = str(excinfo.value)
    if method == "groups.getById" and response == {"groups": []}:
        assert message == "VK API returned no group for 555"
    else:
        assert message == f"VK API returned an unexpected {method} result"


def test_network_error_on_refused_connection():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    client = VkClient(token=TEST_TOKEN, api_base=f"http://127.0.0.1:{port}/method")
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert f"Could not connect to VK API at http://127.0.0.1:{port}/method while calling users.get" in message


def test_from_env_requires_token(monkeypatch):
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        VkClient.from_env()
    message = str(excinfo.value)
    assert "VK_ACCESS_TOKEN" in message
    assert "not set" in message
    assert "community access key" in message


def test_from_env_uses_token_version_and_api_base_override(fake_vk, monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(API_BASE_ENV, fake_vk.base_url)
    monkeypatch.setenv(API_VERSION_ENV, "5.131")
    client = VkClient.from_env()
    try:
        me = client.get_me()
    finally:
        client.close()
    assert me["id"] == 1001
    request = fake_vk.requests[-1]
    assert request.form["v"] == "5.131"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"


def test_defaults_are_verified_official_values():
    assert DEFAULT_API_BASE == "https://api.vk.ru/method"
    assert DEFAULT_API_VERSION == "5.199"


def test_blank_token_is_rejected():
    with pytest.raises(ConfigError) as excinfo:
        VkClient(token="   ")
    assert "VK_ACCESS_TOKEN" in str(excinfo.value)

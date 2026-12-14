"""Unit tests for the LLM router engine and its MCP gateway, with the database accessors mocked."""

import httpx
import pytest

from api.llm_router.engine import Engine, UpstreamError
from api.llm_router.gateway import build_mcp_gateway

UPSTREAM_OK = {
    "id": "chatcmpl-1",
    "object": "chat.completion",
    "choices": [
        {"index": 0, "message": {"role": "assistant", "content": "hello from mock"}, "finish_reason": "stop"}
    ],
    "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
}

ROUTES = [
    {
        "provider_name": "primary",
        "base_url": "http://primary.test/v1",
        "api_key_env": "PRIMARY_KEY",
        "model_id": "free-a",
        "context_window": 8192,
    },
    {
        "provider_name": "secondary",
        "base_url": "http://secondary.test/v1",
        "api_key_env": "SECONDARY_KEY",
        "model_id": "free-a",
        "context_window": 8192,
    },
]


def _transport(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _mock_routes(monkeypatch):
    async def fake_routes(model):
        return ROUTES

    monkeypatch.setattr("db.accessors.router_models.list_routes", fake_routes)


async def test_complete_uses_the_first_route(monkeypatch):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json=UPSTREAM_OK)

    _mock_routes(monkeypatch)
    engine = Engine(client=_transport(handler))
    data = await engine.complete(messages=[{"role": "user", "content": "hi"}], model="auto")

    assert data["choices"][0]["message"]["content"] == "hello from mock"
    assert data["router"] == {"provider": "primary", "model": "free-a"}
    assert seen == ["http://primary.test/v1/chat/completions"]


async def test_complete_fails_over_to_the_next_route(monkeypatch):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        if request.url.host == "primary.test":
            return httpx.Response(500, json={"error": "boom"})
        return httpx.Response(200, json=UPSTREAM_OK)

    _mock_routes(monkeypatch)
    engine = Engine(client=_transport(handler))
    data = await engine.complete(messages=[{"role": "user", "content": "hi"}], model="auto")

    assert data["router"] == {"provider": "secondary", "model": "free-a"}
    assert seen == ["primary.test", "secondary.test"]


async def test_complete_raises_when_every_route_fails(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={})

    _mock_routes(monkeypatch)
    engine = Engine(client=_transport(handler))
    with pytest.raises(UpstreamError) as excinfo:
        await engine.complete(messages=[{"role": "user", "content": "hi"}], model="auto")
    assert "all routes failed" in str(excinfo.value)


async def test_complete_without_routes_raises(monkeypatch):
    async def fake_routes(model):
        return []

    monkeypatch.setattr("db.accessors.router_models.list_routes", fake_routes)
    engine = Engine(client=_transport(lambda request: httpx.Response(200, json=UPSTREAM_OK)))
    with pytest.raises(UpstreamError) as excinfo:
        await engine.complete(messages=[{"role": "user", "content": "hi"}], model="ghost")
    assert "no enabled route" in str(excinfo.value)


async def test_gateway_exposes_router_tools():
    engine = Engine(client=_transport(lambda request: httpx.Response(200, json=UPSTREAM_OK)))
    gateway = build_mcp_gateway(engine)

    tools = await gateway.list_tools()
    assert {"list_models", "list_providers", "chat_completion"} <= {t.name for t in tools}

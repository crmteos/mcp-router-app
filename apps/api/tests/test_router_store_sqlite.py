"""The router's database accessors against a real SQLite store.

The accessors speak SQLModel sessions (``session.exec``), so the store contract is exercised
end-to-end here on the standalone runtime's database rather than with mocked sessions.
"""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from db import engine, metadata
from db.accessors import router_models, router_providers
from env.db import Env


@pytest.fixture
async def sqlite_store(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[None]:
    url = f"sqlite+aiosqlite:///{tmp_path / 'router.db'}"
    monkeypatch.setattr(engine, "env", Env(database_url=url, _env_file=None))
    monkeypatch.setattr(engine, "_engine", None)
    monkeypatch.setattr(engine, "_session_maker", None)
    monkeypatch.setattr(engine, "_readiness_engine", None)
    async with engine.get_engine().begin() as connection:
        await connection.run_sync(metadata.create_all)
    yield
    await engine.dispose_engine()


@pytest.mark.usefixtures("sqlite_store")
async def test_provider_upsert_inserts_then_updates() -> None:
    first = await router_providers.upsert_provider("p1", "https://a.example/v1", api_key_env="KEY_A", priority=10)
    again = await router_providers.upsert_provider("p1", "https://b.example/v1", api_key_env="KEY_B", priority=5)
    assert first == again == 1
    providers = await router_providers.list_providers()
    assert [(p.name, p.base_url, p.api_key_env, p.priority) for p in providers] == [
        ("p1", "https://b.example/v1", "KEY_B", 5)
    ]


@pytest.mark.usefixtures("sqlite_store")
async def test_models_and_routes_order_and_filter() -> None:
    await router_providers.upsert_provider("low", "https://low.example/v1", priority=50)
    await router_providers.upsert_provider("high", "https://high.example/v1", priority=10)
    await router_models.upsert_model("low", "model-a", context_window=1000)
    await router_models.upsert_model("high", "model-a", context_window=2000)
    await router_models.upsert_model("high", "model-off", enabled=False)
    await router_models.upsert_model("low", "model-b")

    models = await router_models.list_models()
    assert [(m["provider_name"], m["model_id"]) for m in models] == [
        ("high", "model-a"),
        ("high", "model-off"),
        ("low", "model-a"),
        ("low", "model-b"),
    ]

    routes = await router_models.list_routes("model-a")
    assert [r["provider_name"] for r in routes] == ["high", "low"]
    assert routes[0]["base_url"] == "https://high.example/v1"
    assert all(r["model_id"] == "model-a" for r in routes)

    assert [r["provider_name"] for r in await router_models.list_routes()] == [
        "high",
        "low",
        "low",
    ]

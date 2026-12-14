"""Shared fixtures for the generated API tests."""

from typing import Any

import pytest
from api.routers.api.internal.health import draining
from env.telemetry import env as telemetry_env
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from opentelemetry.metrics import set_meter_provider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader, Metric

telemetry_env.telemetry_enabled = False


class _TotalingReader:
    """An InMemoryMetricReader whose total(name, dims) sums matching data points.

    A histogram contributes each point's count (one recorded measurement); a counter
    or gauge its value. dims is a subset filter on the point's attributes.
    """

    def __init__(self, reader: InMemoryMetricReader):
        self._reader = reader

    def total(self, name: str, dims: dict[str, Any] | None = None) -> int:
        data = self._reader.get_metrics_data()
        total = 0
        for resource in data.resource_metrics if data else []:
            for scope in resource.scope_metrics:
                for metric in scope.metrics:
                    if metric.name == name:
                        total += _point_total(metric, dims or {})
        return total


def _point_total(metric: Metric, dims: dict[str, Any]) -> int:
    total = 0
    for point in getattr(metric.data, "data_points", []):
        attributes = dict(point.attributes or {})
        if any(attributes.get(key) != value for key, value in dims.items()):
            continue
        count = getattr(point, "count", None)
        total += int(count) if count is not None else int(getattr(point, "value", 0) or 0)
    return total


@pytest.fixture
def metric_reader() -> _TotalingReader:
    reader = InMemoryMetricReader()
    provider = MeterProvider(metric_readers=[reader])
    set_meter_provider(provider)
    try:
        yield _TotalingReader(reader)
    finally:
        provider.shutdown()


def build_app(
    *,
    hooks: FastAPIHooks | None = None,
    routers: str = "api.routers",
    prefix: str = "",
) -> FastAPI:
    # Importing api.main constructs its module-level app, so do it only after telemetry is disabled.
    from api.main import create_app

    app = create_app(hooks=hooks if hooks is not None else FastAPIHooks.empty())
    if routers != "api.routers" or prefix:
        from mistralai_capabilities.fastapi.routing import create_api_router

        app.router.routes.clear()
        app.include_router(create_api_router(routers, prefix=prefix))
    app.dependency_overrides[draining] = lambda: False
    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(build_app())

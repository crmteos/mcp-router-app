import os
from typing import Any

import httpx

from db.accessors import router_models, router_providers


class UpstreamError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class Engine:
    """Routes chat completions to the providers registered in the router database."""

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client

    async def list_models(self) -> list[dict]:
        return await router_models.list_models()

    async def list_providers(self) -> list[dict]:
        rows = await router_providers.list_providers()
        return [
            {
                "name": row.name,
                "base_url": row.base_url,
                "api_key_env": row.api_key_env,
                "kind": row.kind,
                "priority": row.priority,
                "enabled": row.enabled,
            }
            for row in rows
        ]

    async def register_provider(self, **kwargs: Any) -> int:
        return await router_providers.upsert_provider(**kwargs)

    async def register_model(self, **kwargs: Any) -> int:
        return await router_models.upsert_model(**kwargs)

    async def complete(
        self,
        messages: list[dict[str, Any]],
        model: str = "auto",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        routes = await router_models.list_routes(model)
        if not routes:
            raise UpstreamError(f"no enabled route for model {model!r}")

        timeout = float(os.environ.get("ROUTER_UPSTREAM_TIMEOUT", "60"))
        errors: list[str] = []
        client = self._client or httpx.AsyncClient(timeout=timeout)
        try:
            for route in routes:
                try:
                    return await self._complete_on_route(
                        client, route, messages, temperature, max_tokens
                    )
                except UpstreamError as exc:
                    errors.append(f"{route['provider_name']}/{route['model_id']}: {exc}")
        finally:
            if self._client is None:
                await client.aclose()

        raise UpstreamError("all routes failed: " + "; ".join(errors))

    async def _complete_on_route(
        self,
        client: httpx.AsyncClient,
        route: dict[str, Any],
        messages: list[dict[str, Any]],
        temperature: float | None,
        max_tokens: int | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"model": route["model_id"], "messages": messages}
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        headers: dict[str, str] = {}
        api_key = os.environ.get(route["api_key_env"], "") if route["api_key_env"] else ""
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        url = route["base_url"].rstrip("/") + "/chat/completions"
        try:
            response = await client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise UpstreamError(f"upstream unreachable: {exc}") from exc

        if response.status_code >= 400:
            raise UpstreamError(
                f"upstream returned {response.status_code}", status_code=response.status_code
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise UpstreamError("upstream returned invalid JSON") from exc

        data.setdefault("model", route["model_id"])
        data["router"] = {"provider": route["provider_name"], "model": route["model_id"]}
        return data

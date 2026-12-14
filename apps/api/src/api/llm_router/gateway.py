from mcp.server.mcpserver import MCPServer

from api.llm_router.engine import Engine, UpstreamError


def build_mcp_gateway(engine: Engine) -> MCPServer:
    server = MCPServer(
        name="mcp-router",
        instructions=(
            "Gateway to an LLM router that aggregates free LLMs from multiple providers "
            "stored in its database. Agents connect here to discover available models "
            "and run chat completions through the routed providers."
        ),
    )

    @server.tool()
    async def list_models() -> list[dict]:
        """List every model the router can reach, with its provider and status."""
        return await engine.list_models()

    @server.tool()
    async def list_providers() -> list[dict]:
        """List the configured providers with their priority and enabled flag."""
        return await engine.list_providers()

    @server.tool()
    async def chat_completion(
        messages: list[dict],
        model: str = "auto",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict:
        """Run one chat completion through the router.

        messages: OpenAI-style list like [{"role": "user", "content": "hi"}].
        model: a model id from list_models, or "auto" to let the router pick
        by provider priority with failover.
        """
        try:
            return await engine.complete(
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except UpstreamError as exc:
            raise ValueError(str(exc)) from exc

    return server

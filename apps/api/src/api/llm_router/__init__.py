from mcp.server.mcpserver import MCPServer

from api.llm_router.engine import Engine
from api.llm_router.gateway import build_mcp_gateway

_engine: Engine | None = None
_gateway: MCPServer | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = Engine()
    return _engine


def get_gateway() -> MCPServer:
    global _gateway
    if _gateway is None:
        _gateway = build_mcp_gateway(get_engine())
    return _gateway

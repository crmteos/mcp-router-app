from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from api.llm_router import get_engine
from api.llm_router.engine import UpstreamError

router = APIRouter()


class ModelIn(BaseModel):
    provider_name: str
    model_id: str
    display_name: str = ""
    context_window: int = Field(default=131072, gt=0)
    enabled: bool = True


@router.get("", operation_id="router_list_models", summary="Models the router can reach")
async def list_models() -> list[dict[str, Any]]:
    return await get_engine().list_models()


@router.post("", operation_id="router_register_model", summary="Register or update a model")
async def register_model(body: ModelIn) -> dict[str, Any]:
    try:
        model_id = await get_engine().register_model(**body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"id": model_id, **body.model_dump()}


@router.post(
    "/completions",
    operation_id="router_chat_completions",
    summary="OpenAI-compatible chat completion routed by provider priority with failover",
)
async def chat_completions(body: dict[str, Any]) -> dict[str, Any]:
    messages = body.get("messages")
    if not isinstance(messages, list) or not messages:
        raise HTTPException(status_code=400, detail="messages must be a non-empty list")
    try:
        return await get_engine().complete(
            messages=messages,
            model=body.get("model", "auto"),
            temperature=body.get("temperature"),
            max_tokens=body.get("max_tokens"),
        )
    except UpstreamError as exc:
        status = 502 if exc.status_code is None else exc.status_code
        raise HTTPException(status_code=status, detail=str(exc)) from exc

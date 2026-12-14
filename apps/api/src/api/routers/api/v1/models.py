from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from api.llm_router import get_engine
from api.llm_router.engine import UpstreamError
from api.routers.api.v1.schemas import (
    ChatCompletionOut,
    CompletionIn,
    ModelOut,
    ModelRegistered,
)

router = APIRouter()


class ModelIn(BaseModel):
    provider_name: str
    model_id: str
    display_name: str = ""
    context_window: int = Field(default=131072, gt=0)
    enabled: bool = True


@router.get("", operation_id="router_list_models", summary="Models the router can reach")
async def list_models() -> list[ModelOut]:
    return [ModelOut(**row) for row in await get_engine().list_models()]


@router.post("", operation_id="router_register_model", summary="Register or update a model")
async def register_model(body: ModelIn) -> ModelRegistered:
    try:
        model_id = await get_engine().register_model(**body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ModelRegistered(id=model_id, **body.model_dump())


@router.post(
    "/completions",
    operation_id="router_chat_completions",
    summary="OpenAI-compatible chat completion routed by provider priority with failover",
)
async def chat_completions(body: CompletionIn) -> ChatCompletionOut:
    try:
        data = await get_engine().complete(
            messages=[message.model_dump() for message in body.messages],
            model=body.model,
            temperature=body.temperature,
            max_tokens=body.max_tokens,
        )
    except UpstreamError as exc:
        status = 502 if exc.status_code is None else exc.status_code
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    return ChatCompletionOut.model_validate(data)

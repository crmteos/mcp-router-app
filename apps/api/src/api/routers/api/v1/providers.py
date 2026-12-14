from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from api.llm_router import get_engine

router = APIRouter()


class ProviderOut(BaseModel):
    name: str
    base_url: str
    api_key_env: str
    kind: str
    priority: int
    enabled: bool


class ProviderRegistered(BaseModel):
    id: int
    name: str
    base_url: str
    api_key_env: str
    kind: str
    priority: int
    enabled: bool


class ProviderIn(BaseModel):
    name: str
    base_url: str
    api_key_env: str = ""
    kind: str = "openai"
    priority: int = 100
    enabled: bool = True


@router.get("", operation_id="router_list_providers", summary="Configured providers")
async def list_providers() -> list[ProviderOut]:
    return [ProviderOut(**row) for row in await get_engine().list_providers()]


@router.post("", operation_id="router_register_provider", summary="Register or update a provider")
async def register_provider(body: ProviderIn) -> ProviderRegistered:
    try:
        provider_id = await get_engine().register_provider(**body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ProviderRegistered(id=provider_id, **body.model_dump())

from sqlmodel import select

from db.engine import get_session_maker
from db.models.router_models import Model
from db.models.router_providers import Provider


async def upsert_model(
    provider_name: str,
    model_id: str,
    display_name: str = "",
    context_window: int = 131072,
    enabled: bool = True,
) -> int:
    async with get_session_maker()() as session:
        existing = (
            await session.exec(
                select(Model).where(
                    Model.provider_name == provider_name,
                    Model.model_id == model_id,
                )
            )
        ).first()
        if existing is None:
            row = Model(
                provider_name=provider_name,
                model_id=model_id,
                display_name=display_name or model_id,
                context_window=context_window,
                enabled=enabled,
            )
            session.add(row)
        else:
            row = existing
            row.display_name = display_name or model_id
            row.context_window = context_window
            row.enabled = enabled
        await session.commit()
        await session.refresh(row)
        return int(row.id)


async def list_models() -> list[dict]:
    async with get_session_maker()() as session:
        rows = (
            await session.exec(
                select(Model, Provider)
                .join(Provider, Provider.name == Model.provider_name)
                .order_by(Provider.priority, Provider.name, Model.model_id)
            )
        ).all()
    return [
        {
            "model_id": m.model_id,
            "display_name": m.display_name,
            "context_window": m.context_window,
            "enabled": m.enabled,
            "provider_name": p.name,
            "priority": p.priority,
            "provider_enabled": p.enabled,
        }
        for m, p in rows
    ]


async def list_routes(model: str | None = None) -> list[dict]:
    query = (
        select(Model, Provider)
        .join(Provider, Provider.name == Model.provider_name)
        .where(Model.enabled == True, Provider.enabled == True)  # noqa: E712
    )
    if model and model != "auto":
        query = query.where(Model.model_id == model)
    query = query.order_by(Provider.priority, Provider.name, Model.model_id)
    async with get_session_maker()() as session:
        rows = (await session.exec(query)).all()
    return [
        {
            "provider_name": p.name,
            "base_url": p.base_url,
            "api_key_env": p.api_key_env,
            "model_id": m.model_id,
            "context_window": m.context_window,
        }
        for m, p in rows
    ]

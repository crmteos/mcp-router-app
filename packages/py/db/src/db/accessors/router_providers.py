from sqlmodel import select

from db.engine import get_session_maker
from db.models.router_providers import Provider


async def upsert_provider(
    name: str,
    base_url: str,
    api_key_env: str = "",
    kind: str = "openai",
    priority: int = 100,
    enabled: bool = True,
) -> int:
    async with get_session_maker()() as session:
        existing = (await session.exec(select(Provider).where(Provider.name == name))).first()
        if existing is None:
            provider = Provider(
                name=name,
                base_url=base_url,
                api_key_env=api_key_env,
                kind=kind,
                priority=priority,
                enabled=enabled,
            )
            session.add(provider)
        else:
            provider = existing
            provider.base_url = base_url
            provider.api_key_env = api_key_env
            provider.kind = kind
            provider.priority = priority
            provider.enabled = enabled
        await session.commit()
        await session.refresh(provider)
        return int(provider.id)


async def list_providers() -> list[Provider]:
    async with get_session_maker()() as session:
        rows = (
            await session.exec(select(Provider).order_by(Provider.priority, Provider.name))
        ).all()
        return list(rows)

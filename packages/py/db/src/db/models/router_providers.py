from sqlmodel import Field, SQLModel


class Provider(SQLModel, table=True):
    __tablename__ = "router_providers"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True)
    base_url: str
    api_key_env: str = ""
    kind: str = "openai"
    priority: int = 100
    enabled: bool = True

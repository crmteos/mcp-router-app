from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class Model(SQLModel, table=True):
    __tablename__ = "router_models"
    __table_args__ = (UniqueConstraint("provider_name", "model_id"),)

    id: int | None = Field(default=None, primary_key=True)
    provider_name: str = Field(index=True)
    model_id: str = Field(index=True)
    display_name: str = ""
    context_window: int = 131072
    enabled: bool = True

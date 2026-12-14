from typing import Any

from pydantic import BaseModel, Field


class ModelOut(BaseModel):
    model_id: str
    display_name: str
    context_window: int
    enabled: bool
    provider_name: str
    priority: int
    provider_enabled: bool


class ModelRegistered(BaseModel):
    id: int
    provider_name: str
    model_id: str
    display_name: str
    context_window: int
    enabled: bool


class ChatMessage(BaseModel):
    role: str
    content: Any = None


class ChatChoiceMessage(BaseModel):
    role: str = "assistant"
    content: str | None = None


class ChatChoice(BaseModel):
    index: int = 0
    message: ChatChoiceMessage
    finish_reason: str | None = None


class RouterMeta(BaseModel):
    provider: str
    model: str


class ChatCompletionOut(BaseModel):
    model_config = {"extra": "allow"}

    model: str
    choices: list[ChatChoice]
    router: RouterMeta


class CompletionIn(BaseModel):
    model: str = "auto"
    messages: list[ChatMessage] = Field(min_length=1)
    temperature: float | None = None
    max_tokens: int | None = None

from typing import Literal

from pydantic import BaseModel, Field


MessageRole = Literal["developer", "system", "user", "assistant"]


class ChatMessage(BaseModel):
    role: MessageRole
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = Field(
        default=None,
        description="Existing session ID. If omitted, a new session is created.",
    )


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    model: str
    response_id: str | None = None


class SessionResponse(BaseModel):
    session_id: str
    summary: str | None = None
    summarized_message_count: int = 0
    history: list[ChatMessage]


class CreateSessionResponse(BaseModel):
    session_id: str

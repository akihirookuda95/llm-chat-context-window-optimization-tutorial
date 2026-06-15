from fastapi import FastAPI, HTTPException, status

from chatbot.config import Settings, get_settings
from chatbot.llm_client import (
    LLMConfigurationError,
    LLMRequestError,
    OpenAIChatClient,
)
from chatbot.schemas import (
    ChatRequest,
    ChatResponse,
    ChatMessage,
    CreateSessionResponse,
    SessionResponse,
)
from chatbot.session_store import (
    InMemorySessionStore,
    SessionNotFoundError,
    SessionState,
)


app = FastAPI(title="Simple LLM Chatbot Backend", version="0.1.0")
session_store = InMemorySessionStore()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/sessions", response_model=CreateSessionResponse)
def create_session() -> CreateSessionResponse:
    return CreateSessionResponse(session_id=session_store.create())


@app.get("/sessions/{session_id}", response_model=SessionResponse)
def get_session(session_id: str) -> SessionResponse:
    try:
        state = session_store.get_state(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        ) from exc

    return SessionResponse(
        session_id=session_id,
        summary=state.summary,
        summarized_message_count=state.summarized_message_count,
        history=state.history,
    )


@app.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: str) -> None:
    try:
        session_store.delete(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        ) from exc


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """セッション履歴を引き継いでユーザーの質問に対するLLM回答を生成する。"""
    settings = get_settings()
    session_id = request.session_id or session_store.create()

    try:
        state = session_store.get_state(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        ) from exc

    recent_messages = _get_recent_messages(state.history, settings.recent_turns)

    try:
        client = OpenAIChatClient(settings)
        reply, response_id = client.chat(
            message=request.message,
            summary=state.summary,
            recent_messages=recent_messages,
            system_prompt=settings.system_prompt,
            max_output_tokens=settings.max_output_tokens,
        )
        session_store.append_exchange(session_id, request.message, reply)
        _update_summary_if_needed(session_id, client, settings)
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except LLMRequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return ChatResponse(
        session_id=session_id,
        reply=reply,
        model=settings.openai_model,
        response_id=response_id,
    )


def _get_recent_messages(
    history: list[ChatMessage],
    recent_turns: int,
) -> list[ChatMessage]:
    recent_message_count = max(0, recent_turns * 2)
    if recent_message_count == 0:
        return []
    return history[-recent_message_count:]


def _update_summary_if_needed(
    session_id: str,
    client: OpenAIChatClient,
    settings: Settings,
) -> None:
    state = session_store.get_state(session_id)
    messages_to_summarize, summarized_message_count = _get_messages_to_summarize(
        state,
        recent_turns=settings.recent_turns,
        summary_trigger_turns=settings.summary_trigger_turns,
    )

    if not messages_to_summarize:
        return

    summary = client.summarize(
        existing_summary=state.summary,
        messages=messages_to_summarize,
        summary_prompt=settings.summary_prompt,
        max_output_tokens=settings.summary_max_output_tokens,
    )
    session_store.update_summary(
        session_id,
        summary,
        summarized_message_count,
    )


def _get_messages_to_summarize(
    state: SessionState,
    *,
    recent_turns: int,
    summary_trigger_turns: int,
) -> tuple[list[ChatMessage], int]:
    turn_count = len(state.history) // 2
    if turn_count <= summary_trigger_turns:
        return [], state.summarized_message_count

    recent_message_count = max(0, recent_turns * 2)
    cutoff = max(0, len(state.history) - recent_message_count)
    start = state.summarized_message_count

    if cutoff <= start:
        return [], state.summarized_message_count

    return state.history[start:cutoff], cutoff

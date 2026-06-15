from dataclasses import dataclass, field
from threading import RLock
from uuid import uuid4

from chatbot.schemas import ChatMessage


class SessionNotFoundError(KeyError):
    pass


@dataclass
class SessionState:
    history: list[ChatMessage] = field(default_factory=list)
    summary: str | None = None
    summarized_message_count: int = 0


class InMemorySessionStore:
    def __init__(self) -> None:
        """ロックで保護されたインメモリのセッション管理領域を初期化する。"""
        self._sessions: dict[str, SessionState] = {}
        self._lock = RLock()

    def create(self) -> str:
        """空のチャットセッションを作成し、セッションIDを返す。"""
        session_id = str(uuid4())
        with self._lock:
            self._sessions[session_id] = SessionState()
        return session_id

    def get_state(self, session_id: str) -> SessionState:
        """指定されたセッションIDの状態のコピーを返す。"""
        with self._lock:
            state = self._sessions.get(session_id)
            if state is None:
                raise SessionNotFoundError(session_id)
            return SessionState(
                history=list(state.history),
                summary=state.summary,
                summarized_message_count=state.summarized_message_count,
            )

    def get_history(self, session_id: str) -> list[ChatMessage]:
        """指定されたセッションIDの会話履歴のコピーを返す。"""
        return self.get_state(session_id).history

    def append_exchange(
        self,
        session_id: str,
        user_message: str,
        assistant_reply: str,
    ) -> None:
        """ユーザーの発話とアシスタントの回答をセッション履歴に追加する。"""
        with self._lock:
            state = self._sessions.get(session_id)
            if state is None:
                raise SessionNotFoundError(session_id)

            state.history.extend(
                [
                    ChatMessage(role="user", content=user_message),
                    ChatMessage(role="assistant", content=assistant_reply),
                ]
            )

    def update_summary(
        self,
        session_id: str,
        summary: str,
        summarized_message_count: int,
    ) -> None:
        """セッションの要約と、要約済みメッセージ数を更新する。"""
        with self._lock:
            state = self._sessions.get(session_id)
            if state is None:
                raise SessionNotFoundError(session_id)

            state.summary = summary
            state.summarized_message_count = summarized_message_count

    def delete(self, session_id: str) -> None:
        """既存のセッションと保存済みの会話履歴を削除する。"""
        with self._lock:
            if session_id not in self._sessions:
                raise SessionNotFoundError(session_id)
            del self._sessions[session_id]

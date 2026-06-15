from openai import OpenAI, OpenAIError

from chatbot.config import Settings
from chatbot.schemas import ChatMessage


class LLMConfigurationError(RuntimeError):
    pass


class LLMRequestError(RuntimeError):
    pass


class OpenAIChatClient:
    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise LLMConfigurationError("OPENAI_API_KEY is not set.")

        self._model = settings.openai_model
        self._client = OpenAI(api_key=settings.openai_api_key)

    def chat(
        self,
        *,
        message: str,
        summary: str | None,
        recent_messages: list[ChatMessage],
        system_prompt: str,
        max_output_tokens: int,
    ) -> tuple[str, str | None]:
        input_messages: list[dict[str, str]] = [
            {"role": "system", "content": system_prompt}
        ]

        if summary:
            input_messages.append(
                {
                    "role": "developer",
                    "content": f"これまでの会話要約:\n{summary}",
                }
            )

        input_messages.extend(
            {"role": item.role, "content": item.content} for item in recent_messages
        )
        input_messages.append({"role": "user", "content": message})

        request_kwargs: dict[str, object] = {
            "model": self._model,
            "input": input_messages,
            "max_output_tokens": max_output_tokens,
        }

        try:
            response = self._client.responses.create(**request_kwargs)
        except OpenAIError as exc:
            raise LLMRequestError(str(exc)) from exc

        reply = response.output_text.strip()
        return reply, response.id

    def summarize(
        self,
        *,
        existing_summary: str | None,
        messages: list[ChatMessage],
        summary_prompt: str,
        max_output_tokens: int,
    ) -> str:
        input_messages = [{"role": "system", "content": summary_prompt}]

        if existing_summary:
            input_messages.append(
                {
                    "role": "user",
                    "content": f"既存の要約:\n{existing_summary}",
                }
            )

        input_messages.append(
            {
                "role": "user",
                "content": (
                    "追加で要約に統合する会話履歴:\n"
                    f"{_format_messages(messages)}"
                ),
            }
        )

        request_kwargs: dict[str, object] = {
            "model": self._model,
            "input": input_messages,
            "max_output_tokens": max_output_tokens,
        }

        try:
            response = self._client.responses.create(**request_kwargs)
        except OpenAIError as exc:
            raise LLMRequestError(str(exc)) from exc

        return response.output_text.strip()


def _format_messages(messages: list[ChatMessage]) -> str:
    return "\n".join(f"{message.role}: {message.content}" for message in messages)

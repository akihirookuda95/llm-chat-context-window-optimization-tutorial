import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    openai_api_key: str | None
    openai_model: str
    system_prompt: str
    max_output_tokens: int
    recent_turns: int
    summary_trigger_turns: int
    summary_prompt: str
    summary_max_output_tokens: int


def get_settings() -> Settings:
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-5-mini"),
        system_prompt=os.getenv(
            "SYSTEM_PROMPT",
            "あなたは簡潔で正確に回答するアシスタントです。",
        ),
        max_output_tokens=int(os.getenv("MAX_OUTPUT_TOKENS", "4096")),
        recent_turns=int(os.getenv("RECENT_TURNS", "5")),
        summary_trigger_turns=int(os.getenv("SUMMARY_TRIGGER_TURNS", "8")),
        summary_prompt=os.getenv(
            "SUMMARY_PROMPT",
            (
                "あなたはチャット履歴を要約するアシスタントです。"
                "既存の要約と追加の会話履歴を統合し、今後の回答に必要な情報だけを簡潔に残してください。"
                "ユーザーの明示した要望、好み、重要な前提、未完了の話題、訂正事項を優先してください。"
            ),
        ),
        summary_max_output_tokens=int(os.getenv("SUMMARY_MAX_OUTPUT_TOKENS", "1024")),
    )

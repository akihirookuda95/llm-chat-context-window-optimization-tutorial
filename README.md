# Simple LLM Chatbot Backend

Python/FastAPI だけで動く簡易的な LLM チャットボット API です。フロントエンドは含みません。

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`.env` または環境変数で `OPENAI_API_KEY` を設定してください。必要に応じて `OPENAI_MODEL`、`SYSTEM_PROMPT`、`MAX_OUTPUT_TOKENS`、`RECENT_TURNS`、`SUMMARY_TRIGGER_TURNS`、`SUMMARY_PROMPT`、`SUMMARY_MAX_OUTPUT_TOKENS` も変更できます。

`.env` を使う場合は、リポジトリ直下に作成して次のように設定します。

```env
OPENAI_API_KEY=sk-your-api-key
```

## Run

```bash
export OPENAI_API_KEY="sk-..."
uvicorn chatbot.main:app --reload
```

## API

### `GET /health`

```json
{"status": "ok"}
```

### `POST /chat`

`session_id` を省略すると新しいセッションが作成されます。2回目以降はレスポンスに含まれる `session_id` を渡すと、セッション要約と直近の会話履歴が次のリクエストのコンテキストに含まれます。

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "こんにちは。短く自己紹介して"
  }'
```

レスポンス例:

```json
{
  "session_id": "d6e3e989-8c9f-46a1-b4ef-82d6cba05d37",
  "reply": "こんにちは。私は質問への回答や文章作成を手伝うAIアシスタントです。",
  "model": "gpt-5-mini",
  "response_id": "resp_..."
}
```

同じセッションで続ける例:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "session_id": "d6e3e989-8c9f-46a1-b4ef-82d6cba05d37",
    "message": "さっきの自己紹介をもっと短くして"
  }'
```

### `POST /sessions`

空のセッションを明示的に作成します。

### `GET /sessions/{session_id}`

セッションに保存されている要約と会話履歴を取得します。

### `DELETE /sessions/{session_id}`

セッションを削除します。

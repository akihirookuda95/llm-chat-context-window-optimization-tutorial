# Session Summary 更新ロジック

## 目的

会話履歴が長くなったときに、すべての過去メッセージを毎回LLMへ渡さないようにする。

直近の会話は生のメッセージとして残し、直近範囲から外れた古い会話だけを `session_summary` に統合する。

## 基本方針

LLMへの通常回答リクエストでは、次の順番でコンテキストを渡す。

```text
system_prompt
session_summary
recent_conversation_messages
current_user_message
```

`session_summary` は毎回LLM入力に含めるが、毎回更新しない。

要約処理は、会話履歴が一定量を超え、かつ未要約の古いメッセージが存在するときだけ実行する。

## 管理する状態

セッションごとに次の状態を持つ。

```text
history
summary
summarized_message_count
```

### history

セッション内の全会話履歴。

ユーザー発話とアシスタント回答を、毎回 `history` に追加する。

### summary

古い会話履歴を圧縮した要約。

直近会話から外れたメッセージを、既存の `summary` に統合して更新する。

### summarized_message_count

`history` の先頭から何件目までがすでに `summary` に統合済みかを表す数値。

同じ古いメッセージを何度も要約しないために使う。

## 要約処理が走る条件

要約処理が走る条件は2つある。

```text
1. turn_count > SUMMARY_TRIGGER_TURNS
2. 直近 RECENT_TURNS から外れた、まだ要約していない古い messages が存在する
```

`turn_count` は、`history` 内のメッセージ数を2で割って計算する。

```python
turn_count = len(state.history) // 2
```

`SUMMARY_TRIGGER_TURNS=8` の場合、8往復目までは要約しない。9往復目以降で、要約対象があるかを確認する。

## 要約対象の決め方

要約対象は次の範囲で決まる。

```python
recent_message_count = recent_turns * 2
cutoff = len(state.history) - recent_message_count
start = state.summarized_message_count

messages_to_summarize = state.history[start:cutoff]
```

### cutoff

`cutoff` は、直近会話として残す範囲との境界。

`RECENT_TURNS=5` の場合、直近5往復、つまり10 messages は要約せずに残す。

### start

`start` は、すでに要約済みの範囲との境界。

`state.summarized_message_count` より前の messages は、すでに `summary` に統合済みなので再要約しない。

### messages_to_summarize

`state.history[start:cutoff]` が、今回新しく `summary` に統合する対象。

この範囲が空の場合、要約処理は実行しない。

## 具体例

前提は以下。

```text
RECENT_TURNS=5
SUMMARY_TRIGGER_TURNS=8
```

### 9往復目が終わった時点

`history` は18 messages。

直近5往復は `turn5〜turn9` なので、生のメッセージとして残す。

直近から外れた `turn1〜turn4` が初回の要約対象になる。

```text
summary = turn1〜turn4 の要約
recent_conversation_messages = turn5〜turn9
summarized_message_count = 8
```

ここで `summarized_message_count=8` になるのは、`turn1〜turn4` が8 messagesだから。

### 10往復目が終わった時点

直近5往復は `turn6〜turn10`。

直近から外れた範囲は `turn1〜turn5` だが、`turn1〜turn4` はすでに要約済み。

そのため、新しく要約対象になるのは `turn5` の user / assistant messages だけ。

要約LLMには次の情報を渡す。

```text
既存の要約:
turn1〜turn4 の要約

追加で要約に統合する会話履歴:
turn5 の user / assistant messages
```

LLMは、これらを統合して `turn1〜turn5` を含む新しい要約を返す。

```text
summary = turn1〜turn5 の要約
recent_conversation_messages = turn6〜turn10
summarized_message_count = 10
```

## 既存 summary の扱い

一度作られた `summary` は破棄されない。

次回以降の要約処理では、既存の `summary` と、新しく直近範囲から外れた messages をLLMに渡す。

LLMの出力で `summary` 全体を置き換える。

つまり、古い raw messages を毎回再要約するのではなく、次の形で段階的に要約を更新する。

```text
既存 summary + 新しく直近範囲から外れた raw messages
=> 新しい summary
```

## コード上の対応箇所

通常回答後に要約更新が必要か確認する処理は、`chatbot/main.py` の `_update_summary_if_needed()` にある。

要約対象の messages を決める処理は、`chatbot/main.py` の `_get_messages_to_summarize()` にある。

実際に既存 summary と追加 messages をLLMへ渡す処理は、`chatbot/llm_client.py` の `summarize()` にある。

要約結果を保存する処理は、`chatbot/session_store.py` の `update_summary()` にある。

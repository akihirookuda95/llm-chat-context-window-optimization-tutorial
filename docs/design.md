# チャットボットのコンテキスト管理設計

## 第一段階の方針

過去の会話履歴をすべて毎回LLMへ渡すのではなく、古い会話は要約し、直近の会話は生のメッセージとして渡す。

この段階では、ツール呼び出し履歴やRAGによる外部知識は扱わない。対象は、ユーザーとアシスタントの会話履歴のみとする。

## LLM入力の順番

LLMには次の順番で入力する。

```text
system_prompt
session_summary
recent_conversation_messages
current_user_message
```

### system_prompt

アプリケーション全体で固定するシステムプロンプト。

例: 「あなたは簡潔で正確に回答するアシスタントです。」

毎回同じ内容になるため、LLM入力の先頭に置く。

### session_summary

直近の会話から外れた古い会話履歴を圧縮した要約。

古い会話の流れ、ユーザーが明示した要望、未完了の話題、重要な前提などを保持するために使う。

### recent_conversation_messages

直近Nターン分のユーザーメッセージとアシスタント回答。

直近の文脈は回答品質に強く影響するため、要約せずにそのままLLMへ渡す。

### current_user_message

今回のユーザー入力。

LLMが最終的に回答すべき対象なので、入力の最後に置く。

## 更新対象

### 毎回更新するもの

#### full history

セッション内の全会話履歴。

LLMの回答生成後に、今回のユーザーメッセージとアシスタント回答を追加する。

full history は確認、デバッグ、将来的な再要約のために保持する。ただし、LLMへ毎回すべて渡すわけではない。

#### recent_conversation_messages の対象範囲

full history から直近Nターン分を毎回取り出す。

新しい会話が追加されるたびに、recent_conversation_messages の対象範囲は自然に更新される。

### 条件付きで更新するもの

#### session_summary

session_summary は毎回更新しない。

会話履歴が一定量を超え、直近Nターンから外れる古い会話が発生したタイミングで更新する。

更新時は、既存の session_summary と、直近範囲から外れた古い会話をLLMに渡して、新しい session_summary を生成する。

## 推奨する処理フロー

```text
1. session_id がなければ新規セッションを作成する
2. セッションの full history と session_summary を取得する
3. full history から recent_conversation_messages を取り出す
4. system_prompt、session_summary、recent_conversation_messages、current_user_message の順でLLM入力を組み立てる
5. LLMから回答を取得する
6. current_user_message と assistant reply を full history に追加する
7. 履歴が一定量を超えていれば、古い会話を session_summary に統合する
8. session_id と LLM回答を返す
```

## 設定値

設定値は `config.py` で管理する。

想定する設定値は以下。

```text
RECENT_TURNS
SUMMARY_TRIGGER_TURNS
```

### RECENT_TURNS

LLMへ生のメッセージとして渡す直近会話のターン数。

例: `RECENT_TURNS=5` の場合、直近5往復の user / assistant messages をLLMへ渡す。

### SUMMARY_TRIGGER_TURNS

session_summary の更新を検討する会話ターン数の閾値。

例: `SUMMARY_TRIGGER_TURNS=8` の場合、会話が8往復を超えたタイミングで、直近範囲から外れた古い会話を summary に統合する。

## 重要な設計判断

session_summary は、LLM回答処理のたびに毎回更新しない。

毎回要約すると、回答生成とは別に要約用のLLM呼び出しが必要になり、コストとレイテンシが増える。また、要約を頻繁に書き換えることで、重要情報が少しずつ失われる可能性もある。

そのため、第一段階では「毎回更新するのは full history」「LLMへ渡すのは session_summary と recent_conversation_messages」「session_summary は条件付きで更新する」という方針にする。

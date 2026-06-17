# LLMチャットボットのコンテキストウインドウ最適化調査

調査日: 2026-06-15

## 結論

2026年6月15日時点で、LLMチャットボットのコンテキストウインドウ最適化には単一の標準仕様や万能な設計パターンはまだ存在しない。

一方で、実装上のベストプラクティスはかなり固まっている。中心となる考え方は、長い会話履歴をそのまま毎回コンテキストに詰め込むのではなく、短期履歴、要約、長期記憶、外部検索、ツール結果、キャッシュ、評価を分けて管理することである。

## 実務上のベストプラクティス

### 1. コンテキストを役割ごとに分離する

チャットボットの入力を、少なくとも次の要素に分けて扱う。

- 直近の会話履歴
- 古い会話の要約
- ユーザー設定や永続的な事実を保持する長期記憶
- RAGや検索で取得した外部知識
- ツール呼び出し結果
- system prompt、ツール定義、few-shot例などの静的コンテキスト

これにより、不要な情報を毎回モデルへ渡すことを避けつつ、必要な情報は失わない設計にできる。

### 2. 長い会話は trim / summarize / compaction で管理する

会話履歴が増え続ける場合、古いメッセージをそのまま保持し続けると、コスト、レイテンシ、注意散漫、コンテキスト上限超過のリスクが増える。

実装では次の戦略を組み合わせる。

- 直近N件だけを保持する
- 古い履歴を要約に置き換える
- 重要なユーザー設定や決定事項は構造化メモリへ移す
- APIが提供する compaction 機能を使う
- ツール呼び出しとツール結果の対応関係を壊さないように pruning する

### 3. 外部知識は必要な部分だけ検索して渡す

ナレッジベース、PDF、社内文書、コードベースなどは、会話履歴へ常時詰め込むより、必要なタイミングで検索して関連部分だけを渡す方が扱いやすい。

RAGを使う場合は、単純なベクトル検索だけでなく、次の要素も検討する。

- query rewriting
- hybrid search
- metadata filtering
- reranking
- chunk size と overlap の調整
- retrieval hit / answer groundedness の評価

### 4. 静的コンテキストは先頭に固定してキャッシュを効かせる

system prompt、ツール定義、長い方針、few-shot例、共通ドキュメントなど、複数リクエストで再利用される情報はプロンプトの先頭に置く。

OpenAI、Anthropic、Googleはいずれも prompt/context caching を提供しており、安定した prefix を再利用する設計がコストとレイテンシの削減に有効である。

### 5. 可変情報は後段に置く

ユーザーの最新入力、検索結果、ツール結果、セッション固有の情報などは変化しやすい。これらを静的コンテキストの前に置くと、キャッシュが効きにくくなる。

基本構成は次の順序が扱いやすい。

1. ツール定義
2. system prompt
3. 安定した共通知識やfew-shot例
4. 要約済み履歴や長期記憶からの注入情報
5. 直近会話
6. 検索結果やツール結果
7. 最新のユーザー入力

### 6. 長文コンテキストモデルでも不要なトークンは削る

1M tokens級のコンテキストウインドウを持つモデルでも、不要なトークンを渡すことはコスト、レイテンシ、注意散漫の原因になる。

長文コンテキストが有効なのは、次のようなケースである。

- 少数の大きな資料を深く読む
- ユーザーがアップロードした文書全体にまたがる質問に答える
- 多数の例を使った in-context learning を行う
- RAGのchunkingで全体構造が失われると困る

一方で、頻繁に変わる大規模ナレッジや反復的な質問には、RAGやcontext cachingの方が適する場合が多い。

### 7. 重要な指示や質問は末尾近くにも置く

長いコンテキストでは、関連情報の位置によってモデル性能が変わることが報告されている。特に重要なユーザー質問、最終制約、回答形式は末尾近くに明示するとよい。

### 8. ツール定義を動的に絞る

エージェント型チャットボットでは、利用可能なツールをすべて毎回渡すと、コンテキストを消費し、誤ったツール選択のリスクも上がる。

次の条件でツールを絞る。

- ユーザー権限
- 認証状態
- 現在の会話フェーズ
- ユーザー意図
- 機能フラグ
- コストやレイテンシ制約

### 9. 評価と観測を前提にする

コンテキスト最適化はモデル、API、ドメイン、ユーザー行動で最適解が変わる。そのため、実装時には次をログ化し、評価セットで回帰テストする。

- input / output tokens
- cached tokens
- cache hit rate
- retrieval hit rate
- answer groundedness
- latency / time to first token
- tool call 数
- context overflow や truncation の発生
- 要約後に失われた重要情報

## 根拠

### 一次情報: OpenAI公式

- Conversation state: OpenAI APIは、会話状態を手動で渡す方法に加えて、Responses API、Conversations API、`previous_response_id` による状態管理を提供している。  
  https://developers.openai.com/api/docs/guides/conversation-state

- Compaction: 長時間会話では、必要な状態を少ないトークンに圧縮し、品質、コスト、レイテンシを調整するための server-side compaction / standalone compaction が案内されている。  
  https://developers.openai.com/api/docs/guides/compaction

- Prompt caching: 静的で再利用される prompt prefix をキャッシュし、コストとレイテンシを削減する機能が公式に説明されている。  
  https://developers.openai.com/api/docs/guides/prompt-caching

- Retrieval: 外部知識は semantic search、keyword search、filtering、ranking options などで必要部分を取得して使う設計が案内されている。  
  https://developers.openai.com/api/docs/guides/retrieval

### 一次情報: Anthropic公式

- Prompt caching: Claude APIでは、自動キャッシュと明示的な cache breakpoint が提供されている。公式ドキュメントでは、安定した再利用コンテンツをプロンプト先頭に置き、system instructions、background information、large contexts、tool definitions をキャッシュ対象にすることが推奨されている。  
  https://platform.claude.com/docs/en/build-with-claude/prompt-caching

### 一次情報: Google公式

- Long context: Geminiの長文コンテキストは、1M tokens以上の入力を扱えるモデルで新しいユースケースを可能にしている。一方で、不要なトークンは避けるべきであり、長い入力は time to first token を増やすと説明されている。  
  https://ai.google.dev/gemini-api/docs/long-context

- Context caching: Gemini APIでは implicit caching と explicit caching が提供され、長い共通コンテキストを繰り返し使うチャットボット、長文動画分析、大規模文書セット、コードリポジトリ分析などに適すると説明されている。  
  https://ai.google.dev/gemini-api/docs/caching

### 論文・研究一次情報

- Lost in the Middle: 長いコンテキスト内で関連情報の位置が中央にある場合、モデル性能が下がりやすいことを示している。長文コンテキストに入れれば常に正しく使える、という前提は危険である。  
  https://arxiv.org/abs/2307.03172

- RULER: 単純な needle-in-a-haystack 評価だけでは長文理解を測れず、複数needle、multi-hop、aggregationなどで性能が大きく落ちるモデルが多いことを示している。  
  https://arxiv.org/abs/2404.06654

- LongBench v2: 現実的な長文タスクでは、単なる検索能力だけでなく、深い理解、推論、長い対話履歴、コードリポジトリ理解、構造化データ理解が必要であることを示している。  
  https://arxiv.org/abs/2412.15204

- A Survey of Context Engineering for Large Language Models: context engineeringを、context retrieval / generation、context processing、context management、RAG、memory systems、tool-integrated reasoning、multi-agent systemsとして体系化している。  
  https://arxiv.org/abs/2507.13334

- Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks: RAGの基礎論文。パラメトリック知識だけでなく、外部の非パラメトリックメモリを検索して生成に使う枠組みを示した。  
  https://arxiv.org/abs/2005.11401

- Retrieval-Augmented Generation for Large Language Models: A Survey: RAGが、hallucination、古い知識、非透明な推論過程への対策として使われること、またNaive RAG、Advanced RAG、Modular RAGなどの発展を整理している。  
  https://arxiv.org/abs/2312.10997

### 補助情報: 実装フレームワーク公式

- LangChain Short-term memory: 長い会話では full history がコンテキストウインドウに収まらず、たとえ収まっても多くのLLMは長文で性能低下、注意散漫、レイテンシ増、コスト増が起きるため、trim、delete、summarize が共通パターンとして案内されている。  
  https://docs.langchain.com/oss/python/langchain/short-term-memory

- LangChain Context engineering in agents: context engineeringを、model context、tool context、life-cycle contextに分け、system prompt、messages、tools、model、response formatを制御対象として扱う設計が説明されている。  
  https://docs.langchain.com/oss/python/langchain/context-engineering

## 推奨アーキテクチャ

LLMチャットボットの基本構成として、次のような責務分離が望ましい。

```text
User message
  -> Query contextualization
  -> Retrieval need check
  -> RAG / tool selection
  -> Context assembler
       - system prompt
       - cached static context
       - short-term memory
       - summarized history
       - long-term memory
       - retrieved evidence
       - latest user request
  -> LLM response
  -> Memory update
  -> Evaluation / logging
```

重要なのは、context assemblerを明示的なコンポーネントとして設計することである。ここで、どの情報を何トークンまで、どの順序で、どの根拠付きでモデルへ渡すかを制御する。

## 注意点

- 「巨大コンテキスト」と「RAG」は二者択一ではない。短い反復質問には caching、大規模かつ更新頻度の高い知識には RAG、少数の長大資料を深く読む用途には long context が向く。
- 要約は情報を失う。ユーザー名、制約、決定事項、未完了タスクなどは自然文要約だけでなく、構造化メモリとして保持する方が安全である。
- キャッシュ仕様はプロバイダごとに異なる。TTL、課金、最小トークン数、prefix条件、ZDR対応、usage metadata の扱いを確認する必要がある。
- ツール呼び出し履歴を pruning するときは、assistant tool call と tool result の対応関係を壊さない。
- 長文コンテキストに入れた情報をモデルが常に正しく使うとは限らない。重要な情報は検索、再配置、重複明示、評価で補強する。
- 最終的な設計判断は、対象ドメインの評価セットで測る必要がある。

## まとめ

コンテキストウインドウ最適化の現在のベストプラクティスは、単なる「トークン削減」ではなく、コンテキストを管理対象のエンジニアリング資産として扱うことである。

実装では、会話状態、検索、要約、長期記憶、ツール、キャッシュ、評価を分けて設計し、ユースケースごとにコスト、レイテンシ、品質、根拠性のバランスを測定しながら調整する。

## 追記: 2026-06-17 追加調査と現実的な実装案

### 追加調査の結論

追加調査でも、実務上の結論は変わらない。コンテキストウインドウは「会話履歴を保存する場所」ではなく、「各LLM呼び出しでモデルに見せる作業領域」として扱うべきである。

特に重要なのは次の3点である。

- 長い会話履歴を毎回そのまま渡す設計は、単純だがコスト、レイテンシ、精度劣化、上限超過に弱い。
- 長文コンテキスト対応モデルでも、関連情報を常に均等に使えるとは限らない。
- 実装では、自然文要約だけでなく、構造化状態、検索、直近履歴、評価ログを分けて管理する方が安全である。

OpenAI公式では、会話状態は手動で渡す方法、Responses APIの`previous_response_id`、Conversation objectなどで管理できる。ただし、`previous_response_id`を使っても過去入力トークンは入力トークンとして課金され得るため、状態管理APIは「無料の無限記憶」ではない。

Anthropic公式では、context windowはモデルの作業メモリであり、トークン数が増えるとaccuracyやrecallが劣化する「context rot」が起こり得ると説明されている。また、20k tokens以上の長文入力では、長文データを上側に置き、質問や指示を末尾側に置く構成が有効な場合がある。

LangChain公式でも、長い会話ではfull historyがcontext windowに収まらないだけでなく、収まったとしてもstale/off-topic contentによる性能低下、レイテンシ増、コスト増が問題になるため、trim、delete、summarizeが共通パターンとして整理されている。

### 現実的な最小実装

最初から複雑なmemory agentを作るより、まずは次の5コンポーネントに分けるのが現実的である。

```text
Chat API endpoint
  -> Conversation store
  -> Context assembler
  -> LLM provider adapter
  -> Memory updater
  -> Observability logger
```

各責務は次の通り。

- Conversation store: 生の会話履歴、要約、構造化状態、tool result、添付ファイル参照を保存する。
- Context assembler: 今回のLLM呼び出しに入れる情報を、優先度とtoken budgetに基づいて選ぶ。
- LLM provider adapter: OpenAI、Anthropic、GoogleなどのAPI差分、token counting、prompt caching、tool形式を吸収する。
- Memory updater: 応答後に、要約、長期記憶、ユーザー設定、未完了タスクを更新する。
- Observability logger: token数、cache hit、retrieval結果、latency、tool call、overflowを記録する。

### 推奨データモデル

自然文の会話履歴だけに依存すると、要約時に重要情報を落としやすい。最低限、次のような構造化状態を別に持つ。

```json
{
  "conversation_id": "conv_123",
  "user_id": "user_456",
  "summary": "古い会話の要約",
  "current_goal": "ユーザーが今達成したいこと",
  "user_preferences": {
    "language": "ja",
    "answer_style": "concise_first"
  },
  "constraints": [
    "回答はまず結論から書く",
    "実装手順では数値と条件を省略しない"
  ],
  "decisions": [
    {
      "date": "2026-06-17",
      "decision": "短期履歴、要約、RAG、構造化状態を分ける"
    }
  ],
  "open_questions": [],
  "important_facts": [],
  "last_compacted_at_message_id": "msg_100"
}
```

会話メッセージは別テーブルまたは別コレクションに保存する。

```json
{
  "id": "msg_101",
  "conversation_id": "conv_123",
  "role": "user",
  "content": "...",
  "token_count": 120,
  "created_at": "2026-06-17T10:00:00+09:00",
  "metadata": {
    "has_tool_call": false,
    "source": "chat"
  }
}
```

### Context assemblerの実装順序

LLMへ渡すコンテキストは、固定順序ではなく、優先度とprovider仕様の両方で決める。ただし基本方針は次でよい。

```text
1. system/developer instructions
2. toolsまたはtool definitions
3. 安定したfew-shot examples / policy / static context
4. structured state
5. old conversation summary
6. relevant long-term memory
7. retrieved evidence
8. recent conversation turns
9. latest user message
```

注意点:

- OpenAIやAnthropicでは、toolsはprompt本文ではなくAPIパラメータとして渡す場合がある。その場合も、静的で再利用されるtool定義はキャッシュ対象になり得るため、安定した順序で渡す。
- 最新ユーザー入力、最終制約、回答形式は末尾近くにも明示する。長文コンテキストでは末尾側の指示が効きやすい場合がある。
- RAGの検索結果は多すぎると逆効果になり得る。原則として、少数の高関連chunkを根拠ID付きで渡す。

### Token budgetの現実的な配分

たとえば128k tokenのモデルで、最大出力を4k tokensにしたい場合、入力側は安全マージンを含めて110k tokens程度に抑える。

初期実装では、入力budgetを次のように配分する。

```text
total_context_window: 128000
reserved_output_tokens: 4000
safety_margin_tokens: 4000
input_budget: 120000

static_context_budget: 10000
structured_state_budget: 3000
summary_budget: 8000
recent_history_budget: 20000
retrieval_budget: 30000
tool_result_budget: 15000
spare_budget: 34000
```

実際には、ドメインごとに調整する。一般的なチャットではrecent historyとsummaryを重視し、社内文書QAではretrieval budgetを増やし、エージェント型処理ではtool result budgetを監視する。

overflow時の削除優先順位は次が扱いやすい。

```text
1. 古い低重要度tool result
2. retrieval scoreが低いchunk
3. 直近履歴より古い会話メッセージ
4. 詳細すぎるsummary
5. few-shot examples
6. 長期記憶の低関連項目
```

削ってはいけないもの:

- system/developer instructions
- 最新ユーザー入力
- 出力形式の制約
- 安全性や権限に関わる制約
- assistant tool callとtool resultの対応関係
- ユーザーが明示した数値、日付、契約、API仕様、未解決の決定事項

### 会話が長くなったときの処理

会話履歴は、一定条件でcompactionまたはsummary updateを実行する。

推奨トリガー:

- 入力予定tokenがcontext windowの60-70%を超えた
- recent historyが指定件数または指定token数を超えた
- tool resultが一定量を超えた
- ユーザーがトピックを切り替えた
- セッション終了時または一定時間アイドルになった

summaryは単なる短縮文ではなく、次の項目を含める。

```text
- 現在の目的
- ユーザーの好み
- 明示された制約
- 決定済み事項
- 未解決の質問
- 重要な数値、日付、識別子
- 参照したファイル、URL、データソース
- 次にやるべきこと
```

要約後は、元メッセージを削除するのではなく、DBには保持したまま、LLMへ渡す対象から外す。これにより、監査、再要約、デバッグが可能になる。

### RAGを入れる判断

RAGは常に必要ではない。次の条件に当てはまる場合に使う。

- 質問が外部文書、社内ナレッジ、過去チケット、PDF、コードベースに依存する
- 情報が頻繁に更新される
- 回答に根拠提示が必要
- 会話履歴だけでは答えられない
- ユーザーが「資料に基づいて」「この文書では」などと指定している

逆に、雑談、文章生成、一般的な説明、直近会話だけで完結する依頼では、RAGを毎回走らせる必要はない。

RAGの最小実装は次でよい。

```text
1. user messageをqueryにする
2. 必要ならquery rewritingする
3. vector search + keyword searchを実行する
4. metadata filterで対象範囲を絞る
5. rerankする
6. top-k chunkをcontextに入れる
7. answerにsource idを紐づける
```

初期値の目安:

- chunk size: 500-1000 tokens
- overlap: chunk sizeの10-30%
- retrieval top-k: 5-12
- rerank後にLLMへ渡すchunk: 3-8

ただし、コード、契約書、仕様書ではchunk境界で意味が壊れやすい。関数、クラス、見出し、章、条項など構造単位でchunkingする方がよい。

### Prompt cachingの設計

prompt cachingを効かせるには、静的prefixを安定させる。

キャッシュしやすいもの:

- system prompt
- tool definitions
- few-shot examples
- 長い共通方針
- 変化しないプロダクト仕様
- 共通の出力ルール

キャッシュを壊しやすいもの:

- 最新ユーザー入力
- retrieval結果
- tool result
- 現在時刻
- セッション固有ID
- ランダムに並ぶJSON

実装上は、promptを次のように分離する。

```text
cached_prefix:
  - system/developer instructions
  - stable tool definitions
  - stable examples

dynamic_context:
  - structured state
  - summary
  - retrieved evidence
  - recent messages
  - latest user message
```

providerごとに、明示的cache breakpoint、最小token数、TTL、課金、ZDR対応、usage metadataが異なるため、adapter層で吸収する。

### 評価とログ

コンテキスト最適化は、感覚で調整すると壊れやすい。最低限、各LLM呼び出しで次を記録する。

```json
{
  "conversation_id": "conv_123",
  "model": "gpt-5.5",
  "input_tokens": 24000,
  "output_tokens": 1200,
  "cached_tokens": 12000,
  "latency_ms": 3200,
  "time_to_first_token_ms": 900,
  "retrieval_used": true,
  "retrieved_chunk_count": 6,
  "tool_call_count": 2,
  "summary_used": true,
  "compaction_triggered": false,
  "overflow_prevented": false
}
```

品質評価では、次のテストセットを用意する。

- 直近会話の参照に答えられるか
- 古い会話の決定事項を維持できるか
- 要約後もユーザー制約を守れるか
- RAGの根拠に基づいて答えられるか
- 関連情報が長文の中央にある場合でも答えられるか
- 不要な古いtool resultに引きずられないか
- context overflow時に破綻しないか

### 段階的な実装ロードマップ

#### Phase 1: 最小安全版

- 会話履歴をDBに保存する
- 直近NターンだけLLMへ渡す
- token countを記録する
- 出力token分を予約する
- context overflow前に古いメッセージをtrimする

この段階では、長期記憶やRAGはまだ不要である。

#### Phase 2: Summaryと構造化状態

- 古い履歴をsummaryに圧縮する
- ユーザー設定、制約、決定事項、未解決事項をstructured stateに保存する
- 要約更新のテストを追加する
- 重要情報が失われた場合に検知できるログを残す

#### Phase 3: RAG

- 外部文書をchunkingしてindex化する
- query rewriting、hybrid search、rerankingを追加する
- 回答にsource idを紐づける
- retrieval hitとgroundednessを評価する

#### Phase 4: Tool context management

- tool definitionsを動的に絞る
- 古いtool resultを削除または要約する
- assistant tool callとtool resultの対応関係を検証する
- tool resultのtoken使用量を監視する

#### Phase 5: Cachingと最適化

- 静的prefixを安定化する
- providerごとのprompt cachingを有効化する
- cached tokens、cache hit rate、latencyを測る
- モデル別にcontext budgetを調整する

### 実装判断の目安

用途ごとの初期選択は次が現実的である。

| 用途 | 推奨 |
| --- | --- |
| 一般的なチャット | recent turns + summary + structured state |
| 社内文書QA | RAG + short recent history + source citation |
| 長いPDFや契約書レビュー | long context + chapter-aware chunking + citation |
| コードベースQA | repository-aware retrieval + symbol/chunk metadata |
| 長時間エージェント | tool result pruning + compaction + structured state |
| パーソナルAI | long-term memory + user preference store + consent管理 |

最初に作るべきなのは、高度な自律memoryではなく、明示的なcontext assemblerである。どの情報を、何トークンまで、どの順序で、どの根拠付きで渡したかを説明できる状態にしておくことが、後の品質改善とデバッグに最も効く。

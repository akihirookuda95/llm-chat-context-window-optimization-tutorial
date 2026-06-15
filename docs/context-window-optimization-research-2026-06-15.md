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

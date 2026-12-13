# llm-pareto

目的に合うAIを、無駄な費用をかけずに選ぶ。

- Webサイト制作・ゲーム制作・汎用能力など、必要な成果に近い評価で候補を探す。
- 同じ評価の候補から、性能と入力・出力料金で比較優位のあるモデルを選ぶ。
- 料金や評価の出典を開き、自分で選択を確かめる。

更新後は `data/export/index.html` をブラウザで開く。用途と料金体系ごとに候補を表示し、内部ID・測定条件は詳細に置く。総合ランキングや仮定のタスク単価は作らない。データ取得・変換は公開APIとdbtに集約する。

## 実行（mise・uv、Python 3.12以上）

```sh
git clone https://github.com/KAFKA2306/llm-pareto.git
cd llm-pareto
# Artificial Analysisを利用する場合のみ AA_API_KEY を環境変数に設定
mise run refresh
```

`data/export/index.html` に比較画面、同じフォルダにJSONとParquetを出力する。画面はローカルファイルとして開き、外部サイトへデータを送らない。GitHub Actionsでは非公開リポジトリのみ6時間ごとに取得する。外部APIの実データ・キーをGitにコミットしない。GitHub Actionsの出力は7日保持であり、永続履歴のストレージへの連携は未実装。ローカルでは `data/snapshots/` に各レスポンスの原本と取得記録が蓄積する。必要ソースの取得失敗時は最新マニフェストを更新しない。任意ソースの欠落は `data/last_attempt.json` に明示され、旧値で穴埋めしない。

## 取得・変換状況

| ソース | 取得実装 | 変換先 | 条件 |
|---|---|---|---|
| Models.dev v1 | JSON | offers | MIT（原著作権表示を保持） |
| OpenRouter | JSON | offers, benchmarks (Design Arena) | 再配布条件要確認 |
| LiteLLM | JSON | offers | データ利用条件要確認 |
| Artificial Analysis | ページングJSON | offers, benchmarks | AA_API_KEY必須、内部利用向け |
| Arena text / agent | Parquet | benchmarks | CC BY 4.0、比較条件未確認のためフロントから除外 |
| Benchmarks Tracker | インデックスと個別結果JSON | benchmarks | 個別の原典を保持、フロントから除外 |
| API Price Index | JSON | offers, benchmarks | CC BY 4.0、Epoch AIにも帰属表示 |
| LLM Price Index | JSON | 原本のみ | フィールド・利用条件要確認 |
| TopLLM benchmarks / pricing | JSON | 原本のみ | CC BY 4.0、実データ構造要確認 |
| Simon Willison llm-prices | JSON | offers | 利用条件要確認 |
| API Price Index deals | JSON | 原本のみ | 割引期限・価格を別途検証 |
| Models.dev v2 plan catalog | JSON | 原本のみ | 実データ構造要確認 |

正確なURLと規約は `sources.json` に記録。原本JSONは一度だけ保存し、マニフェストはパス・ハッシュ・来歴のみを持つ。dbtはDuckDBの read_text で原本を読み、ハッシュを検証する。取得コードの実装済みと実API疎通済みは区別する。公開APIの実レスポンスでOpenRouterのDesign Arenaフィールドを確認した。実データの変換成否はActionsの実行結果を参照する。AAの構造は公式API文書に従う。API Price IndexのECIは公式説明に基づく `intelligence.score` の抽出を実装したが、実レスポンスによる確認は未実施。欠落はNULLとなり、coverageで確認できる。Arenaは最新Parquetのファイル名が変わる場合がある。失敗はエラー表示し、古いデータを混入しない。

## テーブル

APIキーなしの比較経路はOpenRouterの `benchmarks.design_arena` と価格を同一のモデルIDで結合する。モデル部門のみ、評価カテゴリと取得時点をそろえ、ゼロ単価・有料・明示的な派生ルートを分離する。評価未掲載のモデルはフロントから除外する。OpenRouterが掲載する評価に基づく比較であり、Design Arenaの全モデルを網羅するものではない。仕様: https://github.com/OpenRouterTeam/docs/blob/main/guides/overview/models.mdx#benchmarks-object

- `stg_snapshots__sources`: 取得元・取得時刻・ハッシュ・原本位置・利用条件
- `offers`: USD/100万テキストトークン、入力・出力・キャッシュ別。料金体系の違いを保持。
- `benchmarks`: 評価指標・版・出典・測定条件。異種の得点は合成しない。
- `comparable_offers`: ソース内の正確なID、または証拠付き手動対応表（`seeds/model_aliases.csv`）。日付、量子化、effortを勝手に取り除かない。異なるモデルや料金条件を同じIDにしない。
- `pareto_frontier`: 知能最大・入力単価最小・出力単価最小の3目的。比較するベンチマーク・版・価格ソース・料金体系が同一の場合だけ比較する。
- `pareto_by_axis`: 入力、出力、キャッシュ読込・書込単価それぞれの2目的フロント。キャッシュ価格不明は除外。
- `subscription_terms`: 公開文書から確認できた月額と利用上限。非公表はNULL。契約の利用枠を架空のトークン数に換算しない。現時点は手動シードであり自動取得ではない。
- `coverage`: ソースごとの価格・性能変換行数。未変換・欠測を見える化。

各ソースの料金条件が完全に一致するとは限らない。公式価格が安くても、推論トークン消費や契約上限が異なれば成果当たり費用は逆転し得る。従って単価別のフロントは選択候補であり、タスク成功率・費用の最適解そのものではない。初期版ではソース・tariff別にフロントを分け、条件不明のキャッシュ・バッチ・長文・無料上限を別表で管理する。AAの価格はベンチマーク提供元の代表値で、販売事業者別の見積もりではない。ECIのソース内紐付けは元の提供者による照合に依存する。実測タスク単価を主要指標に採用しない。推論速度・VRAM実測とローカルLLM、Orca Botsの利用実績連携は別途必要。

## データ利用条件

公開リポジトリにはソースコードと手動登録した契約条件だけを置く。公開APIは再配布許諾を意味しない。AAの無料APIは内部利用、再配布は別契約。CC BY 4.0のデータには出典・ライセンス・変更内容を表示する。その他のデータは利用条件の確定まで公開・外部同期しない。Hugging Faceへの自動配布は組み込んでいない。実データの定期取得ワークフローは公開リポジトリでは実行しない。

- https://artificialanalysis.ai/data-api
- https://apipriceindex.com/use-this-data/
- https://topllm.dev/docs/api
- https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset
- https://github.com/anomalyco/models.dev/blob/dev/LICENSE

## 検証

```sh
mise run check
```

原本とハッシュの一致、取得失敗、無効レスポンス、ソース定義、SQLによる支配関係を検査する。CIは別途合成フィクスチャで `dbt build` とParquet/JSON出力まで確認する。合成データは実測値ではない。mainへのpushと手動実行ではModels.dev・OpenRouterの実APIを使い、価格・評価・比較可能な候補・パレート結果が空でないことも確認する。公開ログに残すのは件数と成否のみで、取得データ・出力ファイルはアップロードしない。検証結果: https://github.com/KAFKA2306/llm-pareto/actions/workflows/check.yml

非公開リポジトリで定期取得を使う場合は、GitHub Actionsのリポジトリシークレットに必要に応じて `AA_API_KEY` を設定。CI成功を確認してから手動refreshを実行する。

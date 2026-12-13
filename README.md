# llm-pareto

目的に合うAIを、無駄な費用をかけずに選ぶ。[性能 × トークン単価の散布図](https://kafka2306.github.io/llm-pareto/)で比較する。

用途ごとに性能、入力料金、出力料金を比較する。同等以上の性能で両料金が安い候補があれば、高い方を除く。性能や料金にそれぞれ強みがある候補を残す。これがパレートフロント。

## 使う

```sh
git clone https://github.com/KAFKA2306/llm-pareto.git
cd llm-pareto
mise run refresh
```

`data/export/index.html` を開く。入力・出力単価別の散布図。点を選択するとモデル・料金・性能が見られる。青は比較優位、灰はその他。契約条件はJSONに保存する。JSON・Parquetは同じフォルダに出力する。Python 3.12以上、mise、uvを使用。Artificial Analysisは環境変数 `AA_API_KEY` を設定したときに取得する。

## 選ぶ

同じ評価・版・価格元・料金体系で比較する。例えば、同じ評価で入力1ドル・出力10ドルのAは、入力2ドル・出力11ドルのBに優位。評価が高いCや出力だけ安いDは残る。単位は100万トークン当たりのUSD。

入力・出力比率を仮定した総合順位は作らない。無料枠と通常料金は分ける。定額契約は月額と公表上限、ローカル実行は実機性能、実タスクは成功率と消費量で判断する。未公表値はNULL。

## データ

| 出力 | 用途 |
|---|---|
| pareto_frontier | 性能・両単価で比較優位のある候補 |
| pareto_by_axis | 入力・出力・キャッシュ単価別の候補 |
| comparable_offers | 同じ比較条件の候補全体 |
| offers / benchmarks | 元の価格・評価 |
| subscription_terms | 定額契約条件 |
| coverage | 取得・変換状況 |

取得先・利用条件の正本は [sources.json](sources.json)、変換の正本は [dbt models](models/) 。原本は `data/snapshots/` に保存し、ハッシュと出典を保持する。未変換の5ソースは通常更新から外し、`python fetch.py --sources ID` で個別取得できる。モデル照合は同一IDまたは根拠付きの [対応表](seeds/model_aliases.csv) のみ。

取得失敗は `data/last_attempt.json` に残す。必須ソースに失敗したら更新を止める。実データ検証: [Actions](https://github.com/KAFKA2306/llm-pareto/actions/workflows/check.yml)。

## 配布

GitHub Pagesで毎日6:37（JST）に更新。検証した成果物をそのまま配信する。

公開ビルドは [API Price Index](https://apipriceindex.com/use-this-data/) と [Epoch AI](https://epoch.ai/) のCC BY 4.0データのみ。出典・加工内容・取得時点を表示する。非公開ソースと混ぜない。公開ビルドはクリーンなcheckoutで実行する。

```sh
uv run python fetch.py --public
uv run dbt build --profiles-dir . --vars "$(uv run python export.py --vars --public)"
uv run python export.py --public
```

出力は `public/index.html`、`public/pareto_frontier.json`、`public/subscription_terms.json`。サブスクの料金・枠は公式資料を参照した手動シードで、確認日は更新時に書き換えない。他の取得データは公開しない。非公開リポジトリの定期更新は6時間ごと、出力保持は7日。永続履歴はローカルで保存する。

`mise run check` で取得・比較のテストを実行する。

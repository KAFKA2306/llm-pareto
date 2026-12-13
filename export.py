"""Export only after successful dbt build. Local/private by default."""
import json
from html import escape
from itertools import groupby
from urllib.parse import urlsplit
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    rows = [json.loads(x) for x in (ROOT/'data/latest.ndjson').read_text().splitlines()]
    variables = {"json_paths": [row["path"] for row in rows if row["format"] == "json"]}
    for row in rows:
        if row['format'] == 'parquet':
            variables[row['source']] = True
            variables[row['source']+'_path'] = row['path']
    print(json.dumps(variables))


def report(out):
    """Render the dbt result, without recalculating or ranking unlike scores."""
    rows = json.loads((out/'pareto_frontier.json').read_text())
    esc = lambda value: escape(str(value if value is not None else '不明'))
    def link(url, label):
        if isinstance(url, str) and urlsplit(url).scheme in ('https', 'http') and urlsplit(url).netloc:
            return f'<a href="{esc(url)}" rel="noreferrer">{esc(label)}</a>'
        return esc(label)
    def group_key(row):
        return tuple(str(row[k]) for k in ('metric','benchmark_source','benchmark_version','source','tariff'))
    purposes = {
        'design_arena_elo:website': 'Webサイト制作',
        'design_arena_elo:gamedev': 'ゲーム制作',
        'artificial_analysis_intelligence_index': '汎用知能（複数課題）',
        'epoch_capabilities_index': '汎用能力（Epoch AI）',
    }
    tariffs = {
        'marketplace_listing': '通常掲載価格',
        'marketplace_zero_price': 'ゼロ単価・無料枠',
        'benchmark_source_quote': '評価元の代表価格',
    }
    stamp = max((str(r['price_observed_at']) for r in rows), default='なし')
    parts = ['''<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>LLMの選び方 | llm-pareto</title>
<style>body{font:16px/1.65 system-ui,sans-serif;max-width:1120px;margin:auto;padding:1rem;color:#18232b;background:#f8fafc}h1{font-size:1.8rem}h2{font-size:1.25rem;margin-top:2rem}section{background:white;border:1px solid #d8e0e8;padding:1rem;margin:1rem 0;border-radius:8px}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:.6rem;border-bottom:1px solid #e2e8f0}th{white-space:nowrap}td:nth-child(n+2):nth-child(-n+4){text-align:right}a{color:#1759a3}small{color:#445462}summary{cursor:pointer}.scroll{overflow:auto}nav a{display:inline-block;margin:.3rem .7rem .3rem 0}code{overflow-wrap:anywhere}</style>
<h1>目的に合うAIを、無駄な費用をかけずに選ぶ</h1>
<p>作りたいものに近い評価を選び、必要な能力と入力・出力の料金を比べてください。性能・両単価のすべてで他の候補に劣るモデルは表示しません。</p>
<p>性能優先なら評価が高い候補、費用優先なら利用量に応じて入力・出力が安い候補を選びます。総合順位や仮定のタスク単価は作りません。</p>''',
        f'<p><small>価格取得時点（最新）：{esc(stamp)}。保存済みの比較結果です。現在の価格・利用可否は出典で確認してください。</small></p>']
    groups = [(key,list(items)) for key,items in groupby(sorted(rows,key=group_key),key=group_key)]
    if not groups:
        parts.append('<p>比較可能な候補がありません。取得状況と評価の対応を確認してください。</p>')
    else:
        parts.append('<nav aria-label="用途を選ぶ">' + ' '.join(f'<a href="#g{i}">{esc(purposes.get(k[0],k[0]))} / {esc(tariffs.get(k[4],k[4]))}</a>' for i,(k,_) in enumerate(groups)) + '</nav>')
    for i,((metric, benchmark_source, version, source, tariff), items) in enumerate(groups):
        parts.append(f'<section id="g{i}"><h2>{esc(purposes.get(metric,metric))}</h2><p>{esc(tariffs.get(tariff,tariff))} ・ {len(items)}候補</p><div class="scroll"><table><thead><tr><th>モデル</th><th>評価 ↑</th><th>入力 $/100万</th><th>出力 $/100万</th><th>根拠</th></tr></thead><tbody>')
        for row in sorted(items,key=lambda r:(-float(r['score']),float(r['input_usd_mtok']),float(r['output_usd_mtok']),str(r['source_model_id']))):
            evidence = link(row['score_url'],'性能') + ' / ' + link(row['price_url'],'料金')
            details = f'<details><summary>条件・ID</summary><code>{esc(row["source_model_id"])}</code><br>性能取得: {esc(row["score_observed_at"])}<br>料金取得: {esc(row["price_observed_at"])}<br>キャッシュ読込 $/100万: {esc(row["cached_input_usd_mtok"])}<br>キャッシュ書込 $/100万: {esc(row["cache_write_usd_mtok"])}</details>'
            parts.append(f'<tr><td>{esc(row["model_name"] or row["source_model_id"])}</td><td>{esc(row["score"])}</td><td>{esc(row["input_usd_mtok"])}</td><td>{esc(row["output_usd_mtok"])}</td><td>{evidence}{details}</td></tr>')
        parts.append(f'</tbody></table></div><small>評価: {esc(metric)} / {esc(benchmark_source)} / {esc(version)}。価格元: {esc(source)}。異なる評価・料金体系とは直接比較しません。</small></section>')
    parts.append('<h2>比較できない場合</h2><p>定額契約・無料枠の上限、速度、ローカル実行、実際の仕事の成功率は別の判断材料です。不明な値を補完せず、能力や料金の確認できないモデルを候補にしません。</p><p>機械処理用: <a href="pareto_frontier.json">比較候補</a> · <a href="offers.json">全価格</a> · <a href="benchmarks.json">評価</a> · <a href="subscription_terms.json">定額契約条件</a> · <a href="coverage.json">取得・変換状況</a></p></html>')
    (out/'index.html').write_text('\n'.join(parts), encoding='utf-8')


if __name__ == '__main__':
    import sys
    if '--vars' in sys.argv:
        main()
    else:
        import duckdb
        out = ROOT/'data/export'
        out.mkdir(parents=True,exist_ok=True)
        with duckdb.connect(str(ROOT/'data/llm_pareto.duckdb'),read_only=True) as con:
            for table in ('offers','benchmarks','comparable_offers','pareto_frontier','pareto_by_axis','coverage','subscription_terms'):
                for fmt in ('parquet','json'):
                    path = out/f'{table}.{fmt}'
                    safe = str(path).replace("'","''")
                    con.execute(f"copy main.{table} to '{safe}' (format {fmt}{', array true' if fmt == 'json' else ''})")

        report(out)

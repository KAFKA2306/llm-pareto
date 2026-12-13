"""Export only after successful dbt build. Local/private by default."""
import json
import sys
from html import escape
from itertools import groupby
from urllib.parse import urlsplit
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def manifest(public=False):
    rows = [json.loads(x) for x in (ROOT/'data/latest.ndjson').read_text().splitlines()]
    if public and {r['source'] for r in rows} != {'api_price_index'}:
        raise SystemExit('Public export requires API Price Index only')
    return rows


def main(public=False):
    rows = manifest(public)
    variables = {"json_paths": [row["path"] for row in rows if row["format"] == "json"]}
    for row in rows:
        if row['format'] == 'parquet':
            variables[row['source']] = True
            variables[row['source']+'_path'] = row['path']
    if public:
        variables['public_only'] = True
    print(json.dumps(variables))



def subscriptions(plans):
    e = lambda v: escape(str(v if v is not None else '非公表'))
    money = lambda v: 'USD ' + format(float(v), 'g')
    colors = {'OpenCode':'#107c62','Codex':'#2856a5','Antigravity':'#a14b24'}
    plans = sorted(plans,key=lambda p: float(p['monthly_price']))
    mx = max(float(p['monthly_price']) for p in plans)
    parts = ['<section><h2>毎月いくら払うか</h2><p>月払いの米ドル価格。地域・税・契約期間で実際の支払額は変わる。</p>']
    for p in plans:
        parts.append(f'<div class="price-row"><span>{e(p["service"])}</span><div class="track"><i style="width:{100*float(p["monthly_price"])/mx:.2f}%;background:{colors[p["family"]]}"></i></div><strong>{money(p["monthly_price"])}</strong></div>')
    parts.append('</section>')
    for unit in sorted({p['limit_unit'] for p in plans if p['limit_value'] is not None}):
        pts = [p for p in plans if p['limit_unit'] == unit and p['limit_value'] is not None]
        mx = max(float(p['monthly_price']) for p in pts)
        my = max(float(p['limit_value']) for p in pts)
        svg = ['<svg viewBox="0 0 420 240" role="img" aria-label="月額と公表利用枠の散布図" style="width:100%;max-width:640px"><path d="M45 18V192H398" fill="none" stroke="#8b98a3"/>']
        for i in range(5):
            x,y = 45+i*325/4,192-i*160/4
            svg.append(f'<path d="M45 {y}H398 M{x} 192v4" stroke="#dce3e9" fill="none"/><text x="39" y="{y+4}" text-anchor="end" font-size="10">{my*i/4:g}</text><text x="{x}" y="207" text-anchor="middle" font-size="10">{mx*i/4:g}</text>')
        for p in pts:
            x,y = 45+325*float(p['monthly_price'])/mx,192-160*float(p['limit_value'])/my
            anchor = 'end' if x>220 else 'start'
            svg.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{colors[p["family"]]}"/><text x="{x-7 if x>220 else x+7}" y="{y-9}" text-anchor="{anchor}" font-size="11">{e(p["service"])}</text>')
        svg.append('<text x="222" y="229" text-anchor="middle" font-size="11">月額 USD</text></svg>')
        parts.append(f'<section><h2>{e(unit)}</h2><p>同一単位だけを比較。利用量は成果数ではない。</p>{"".join(svg)}</section>')
    parts.append('<section><h2>契約の判断材料</h2><p>Codexの現行絶対利用量は非公表。OpenCodeはモデル別上限を合算できない。Antigravity倍率は発表時点の値。</p><div class="scroll"><table><thead><tr><th>プラン</th><th>月額</th><th>更新枠</th><th>特徴</th><th>根拠</th></tr></thead><tbody>')
    for p in plans:
        parts.append(f'<tr><td>{e(p["service"])}</td><td>{money(p["monthly_price"])}</td><td>{e(p["limit_window"])}</td><td>{e(p["details"])}</td><td><a href="{e(p["source_url"])}">料金</a> / <a href="{e(p["limit_source_url"])}">利用条件</a><br><small>{e(p["observed_at"])}</small></td></tr>')
    parts.append('</tbody></table></div><p><a href="subscription_terms.json">比較データ JSON</a></p></section>')
    return ''.join(parts)


def report(out, rows, public=False):
    """Render the dbt result, without recalculating or ranking unlike scores."""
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
<style>body{font:16px/1.65 system-ui,sans-serif;max-width:1120px;margin:auto;padding:1rem;color:#18232b;background:#f8fafc}h1{font-size:1.8rem}h2{font-size:1.25rem;margin-top:2rem}section{background:white;border:1px solid #d8e0e8;padding:1rem;margin:1rem 0;border-radius:8px}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:.6rem;border-bottom:1px solid #e2e8f0}th{white-space:nowrap}td:nth-child(n+2):nth-child(-n+4){text-align:right}a{color:#1759a3}small{color:#445462}summary{cursor:pointer}.scroll{overflow:auto}nav a{display:inline-block;margin:.3rem .7rem .3rem 0}code{overflow-wrap:anywhere}.price-row{display:grid;grid-template-columns:minmax(110px,1fr) 2fr 85px;align-items:center;gap:.5rem;margin:.6rem 0}.track{height:15px;background:#e5eaf0;border-radius:3px}.track i{display:block;height:100%;border-radius:3px}.price-row strong{text-align:right}</style>
<h1>目的に合うAIを、無駄な費用をかけずに選ぶ</h1><h2>どのAIサブスクを契約するか</h2>
<p>用途を選び、性能と料金を比べる。性能・入力料金・出力料金のどれも劣らず、一つ以上で優れる別候補があれば除外します。</p>''',
        f'<p><small>価格取得：{esc(stamp)}</small></p>']
    parts.append(subscriptions(json.loads((out/'subscription_terms.json').read_text())))
    parts.append('<h2>従量APIを選ぶ場合</h2>')
    groups = [(key,list(items)) for key,items in groupby(sorted(rows,key=group_key),key=group_key)]
    if not groups:
        parts.append('<p>比較可能な候補がありません。取得状況と評価の対応を確認してください。</p>')
    else:
        parts.append('<nav aria-label="用途を選ぶ">' + ' '.join(f'<a href="#g{i}">{esc(purposes.get(k[0],k[0]))} / {esc(tariffs.get(k[4],k[4]))}</a>' for i,(k,_) in enumerate(groups)) + '</nav>')
    for i,((metric, benchmark_source, version, source, tariff), items) in enumerate(groups):
        parts.append(f'<section id="g{i}"><h2>{esc(purposes.get(metric,metric))}</h2><p>{esc(tariffs.get(tariff,tariff))} ・ {len(items)}候補</p><div class="scroll"><table><thead><tr><th>モデル・提供元</th><th>性能 ↑</th><th>入力 $/100万</th><th>出力 $/100万</th><th>根拠</th></tr></thead><tbody>')
        for row in sorted(items,key=lambda r:(-float(r['score']),float(r['input_usd_mtok']),float(r['output_usd_mtok']),str(r['source_model_id']))):
            evidence = link(row['score_url'],'性能') + ' / ' + link(row['price_url'],'料金')
            details = f'<details><summary>条件・ID</summary><code>{esc(row["source_model_id"])}</code><br>性能取得: {esc(row["score_observed_at"])}<br>料金取得: {esc(row["price_observed_at"])}<br>キャッシュ読込 $/100万: {esc(row["cached_input_usd_mtok"])}<br>キャッシュ書込 $/100万: {esc(row["cache_write_usd_mtok"])}</details>'
            parts.append(f'<tr><td>{esc(row["model_name"] or row["source_model_id"])}<br><small>{esc(row["provider"])}</small></td><td>{esc(row["score"])}</td><td>{esc(row["input_usd_mtok"])}</td><td>{esc(row["output_usd_mtok"])}</td><td>{evidence}{details}</td></tr>')
        parts.append(f'</tbody></table></div><small>評価: {esc(metric)} / {esc(benchmark_source)} / {esc(version)}。価格元: {esc(source)}。異なる評価・料金体系とは直接比較しません。</small></section>')
    if public:
        parts.append('<p>出典：<a href="https://apipriceindex.com/use-this-data/">API Price Index</a>、<a href="https://epoch.ai/">Epoch AI (ECI)</a>、<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>。価格・評価を抽出し比較優位を判定した派生データ。</p>')
    parts.append('<p>定額契約・速度・実タスクの成功率は別の判断材料。性能と料金が不明な候補は比較に含めません。</p>')
    links = [('pareto_frontier.json','比較候補'),('offers.json','全価格'),('benchmarks.json','評価'),('subscription_terms.json','定額契約条件'),('coverage.json','取得状況')]
    parts.append('<p>' + ' · '.join(f'<a href="{name}">{label}</a>' for name,label in links if (out/name).exists()) + '</p></html>')
    (out/'index.html').write_text('\n'.join(parts), encoding='utf-8')


if __name__ == '__main__':
    public = '--public' in sys.argv
    if '--vars' in sys.argv:
        main(public)
    else:
        import duckdb
        if public:
            manifest(public)
        out = ROOT/('public' if public else 'data/export')
        out.mkdir(parents=True,exist_ok=not public)
        with duckdb.connect(str(ROOT/'data/llm_pareto.duckdb'),read_only=True) as con:
            tables = ('pareto_frontier','subscription_terms') if public else ('offers','benchmarks','comparable_offers','pareto_frontier','pareto_by_axis','coverage','subscription_terms')
            for table in tables:
                for fmt in ('json',) if public else ('parquet','json'):
                    path = out/f'{table}.{fmt}'
                    safe = str(path).replace("'","''")
                    con.execute(f"copy main.{table} to '{safe}' (format {fmt}{', array true' if fmt == 'json' else ''})")

        path = out/'pareto_frontier.json'
        rows = json.loads(path.read_text())
        if public:
            if not rows or any(r['source'] != 'api_price_index' or r['benchmark_source'] != 'api_price_index' for r in rows):
                raise SystemExit('Public export contains no authorized comparable data')
            path.write_text(json.dumps({
                'attribution': 'API Price Index (https://apipriceindex.com), Epoch AI (https://epoch.ai/)',
                'license': 'https://creativecommons.org/licenses/by/4.0/',
                'changes': 'Price and ECI extraction, Pareto filtering',
                'data': rows
            }, ensure_ascii=False), encoding='utf-8')
        report(out, rows, public)

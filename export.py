"""Export only after successful dbt build. Local/private by default."""
import json
import sys
from html import escape
from itertools import groupby
from math import log10, floor, ceil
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

GROUP = ('metric','benchmark_source','benchmark_version','source','tariff')
AXES = ('input_usd_mtok','output_usd_mtok')


def group(row):
    return tuple(row[k] for k in GROUP)


def point_key(row, axis):
    return (axis, *group(row), row['variant_id'], row['source_model_id'], row['provider'], row['score'], row[axis])


def plot(rows, axis, frontier):
    esc = escape
    label = '入力単価' if axis == AXES[0] else '出力単価'
    prices = [float(r[axis]) for r in rows]
    scores = [float(r['score']) for r in rows]
    positive = [p for p in prices if p > 0]
    lo = floor(log10(min(positive))) if positive else 0
    hi = max(lo + 1, ceil(log10(max(positive)))) if positive else 1
    zero = 0 in prices
    left = 88 if zero and positive else 60
    bottom, right, top = 292, 700, 24
    ymin, ymax = min(scores), max(scores)
    if ymin == ymax:
        ymin -= 1
        ymax += 1

    def x(price):
        return 60 if price == 0 else left + (log10(price)-lo)/(hi-lo)*(right-left)

    def y(score):
        return bottom - (score-ymin)/(ymax-ymin)*(bottom-top)

    parts = [f'<figure><svg viewBox="0 0 730 345" role="group" aria-label="AI性能 × {label}"><path d="M60 {top}V{bottom}H{right}" fill="none" stroke="currentColor"/>']
    for i in range(5):
        score = ymin + i*(ymax-ymin)/4
        yy = y(score)
        parts.append(f'<path class="grid" d="M60 {yy:.2f}H{right}"/><text x="53" y="{yy+4:.2f}" text-anchor="end">{score:.5g}</text>')
    ticks = ([0] if zero else []) + ([10**n for n in range(lo,hi+1,max(1,ceil((hi-lo)/7)))] if positive else [])
    for price in ticks:
        xx = x(price)
        parts.append(f'<path class="grid" d="M{xx:.2f} {top}V{bottom}"/><text x="{xx:.2f}" y="310" text-anchor="middle">{price:g}</text>')
    parts.append(f'<text x="380" y="335" text-anchor="middle">{label} (USD / 100万トークン)</text><text transform="translate(15 158) rotate(-90)" text-anchor="middle">AI性能</text>')
    # dbt determines dominance; the renderer only maps coordinates and marks points.
    ordered = sorted(rows,key=lambda r: point_key(r,axis) in frontier)
    for row in ordered:
        price, score = float(row[axis]), float(row['score'])
        best = point_key(row,axis) in frontier
        name = str(row['model_name'] or row['source_model_id'])
        info = esc(f"{name} / {row['provider'] or row['source']} | {score:g} | USD {price:g}/M | {row['source_model_id']}", quote=True)
        parts.append(f'<circle class="{"best" if best else "other"}" cx="{x(price):.2f}" cy="{y(score):.2f}" r="{5 if best else 3.5}" tabindex="0" role="button" aria-label="{info}" data-point="{info}"><title>{info}</title></circle>')
    # Put visible names next to a small number of frontier points; all points are selectable.
    labels = [r for r in ordered if point_key(r,axis) in frontier]
    if len(labels) <= 8:
        occupied = []
        for row in sorted(labels,key=lambda r:y(float(r['score']))):
            xx, yy = x(float(row[axis])), y(float(row['score']))
            ly = min(bottom-3,max(top+9,yy-8,occupied[-1]+13 if occupied else top+9))
            occupied.append(ly)
            anchor = 'end' if xx > 460 else 'start'
            tx = xx-8 if anchor == 'end' else xx+8
            name = esc(str(row['model_name'] or row['source_model_id']))
            parts.append(f'<text class="name" x="{tx:.2f}" y="{ly:.2f}" text-anchor="{anchor}">{name}</text>')
    parts.append('</svg><figcaption><span class="key">●</span> Pareto <span class="muted">●</span> その他 <output aria-live="polite">点を選択</output></figcaption></figure>')
    return ''.join(parts)


def report(out, rows, axis_rows, public=False):
    if public and (not rows or any(r['source'] != 'api_price_index' or r['benchmark_source'] != 'api_price_index' for r in rows + axis_rows)):
        raise SystemExit('No authorized comparable public data')
    frontier = {point_key(r,r['axis']) for r in axis_rows if r['axis'] in AXES}
    parts = ['''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LLM Pareto</title><style>body{font:15px system-ui,sans-serif;max-width:1400px;margin:auto;padding:12px;color:#18232b;background:#fff}h1{font-size:1.3rem;margin:0}h2{font-size:1rem;margin:1.2rem 0 .3rem}.plots{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr));gap:10px}figure{margin:0;border:1px solid #e1e5eb;border-radius:6px;padding:6px}svg{width:100%;height:auto;display:block}svg text{font-size:11px;fill:currentColor}.grid{stroke:#e3e7ec;fill:none}.name{font-size:10px;pointer-events:none;paint-order:stroke;stroke:white;stroke-width:2px}.best,.key{fill:#1264d1;color:#1264d1}.other,.muted{fill:#a7adb6;color:#a7adb6}circle{cursor:pointer}circle:focus,circle:hover{stroke:#18232b;stroke-width:2px;outline:none}figcaption{font-size:12px}output{display:block;min-height:1.4em;margin-top:5px;overflow-wrap:anywhere}footer{font-size:12px;margin-top:16px}a{color:#1264d1}</style>
<h1>AI性能 × トークン単価</h1>''']
    names = {'epoch_capabilities_index':'Epoch AI ECI','artificial_analysis_intelligence_index':'Artificial Analysis IQ','design_arena_elo:website':'Webサイト制作','design_arena_elo:gamedev':'ゲーム制作'}
    for key, items in groupby(sorted(rows,key=group),key=group):
        items = list(items)
        metric, benchmark, version, source, tariff = key
        parts.append(f'<h2>{escape(names.get(metric,metric))} · {escape(str(source))} · {escape(str(tariff))} ({len(items)})</h2><div class="plots">')
        parts.extend(plot(items,axis,frontier) for axis in AXES)
        parts.append('</div>')
    if not rows:
        parts.append('<p>比較可能なデータなし</p>')
    parts.append(f'<footer>{escape(str(max((r["price_observed_at"] for r in rows), default="未取得")))} · <a href="pareto_frontier.json">Pareto JSON</a> · <a href="subscription_terms.json">契約条件 JSON</a>')
    if public:
        parts.append(' · <a href="https://apipriceindex.com/use-this-data/">API Price Index</a> · <a href="https://epoch.ai/">Epoch AI</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> (抽出・比較・描画)')
    parts.append('</footer><script>function pick(e){const p=e.target.closest("[data-point]");if(p)p.closest("figure").querySelector("output").textContent=p.dataset.point}document.addEventListener("click",pick);document.addEventListener("focusin",pick);document.addEventListener("pointerover",pick);</script></html>')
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

            comparable, axes = (
                [json.loads(row[0]) for row in con.execute(f"select to_json(t) from {table} t").fetchall()]
                for table in ('comparable_offers','pareto_by_axis')
            )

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
        report(out, comparable, axes, public)

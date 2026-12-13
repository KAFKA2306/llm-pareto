"""Download public source snapshots; no model matching or derived estimates here."""
import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_bytes(data)
    temp.replace(path)


def validate(payload, shape):
    if not isinstance(payload, (dict, list)) or not payload:
        raise ValueError('empty or non-JSON collection')
    if shape == 'object' and not isinstance(payload, dict):
        raise ValueError('expected object')
    if shape in ('data', 'models', 'prices') and (not isinstance(payload, dict) or not isinstance(payload.get(shape), list) or not payload[shape]):
        raise ValueError(f'expected nonempty {shape} list')
    if shape == 'results_index' and (not isinstance(payload, dict) or not isinstance(payload.get('results'), dict) or not payload['results']):
        raise ValueError('expected nonempty results index')


def collect(spec, folder, stamp):
    name = spec['id']
    headers = {'User-Agent': 'llm-pareto/0.1 (public data client)', 'Accept': '*/*'}
    if spec.get('key'):
        key = os.environ.get(spec['key'])
        if not key:
            return [], {'source': name, 'status': 'missing_key', 'required': spec['required']}
        headers['x-api-key'] = key
    rows = []

    def get(url, suffix, shape, source=name):
        with urlopen(Request(url, headers=headers), timeout=45) as response:
            raw = response.read(64 * 1024 * 1024 + 1)
        if len(raw) > 64 * 1024 * 1024:
            raise ValueError('response exceeded 64 MiB')
        fmt = spec.get('format', 'json')
        if fmt == 'parquet':
            if not (raw.startswith(b'PAR1') and raw.endswith(b'PAR1')):
                raise ValueError('invalid parquet signature')
            payload = None
        else:
            payload = json.loads(raw)
            validate(payload, shape)
        path = folder / f'{name}{suffix}.{fmt}'
        atomic(path, raw)
        rows.append({'source': source, 'url': url, 'retrieved_at': stamp, 'sha256': hashlib.sha256(raw).hexdigest(), 'license': spec['license'], 'terms_url': spec['terms'], 'format': fmt, 'path': str(path.relative_to(ROOT))})
        return payload

    try:
        url = spec['url']
        payload = get(url, '', spec.get('shape', 'any'))
        if spec.get('paginated'):
            p = payload['pagination']
            total = int(p['total_pages'])
            if not 1 <= total <= 100 or p['page'] != 1:
                raise ValueError('invalid pagination')
            ids = [x['id'] for x in payload['data']]
            for page in range(2, total + 1):
                nxt = get(url + '?' + urlencode({'page': page}), f'-{page}', spec['shape'])
                if nxt['pagination']['page'] != page or nxt['pagination']['total_pages'] != total or nxt['intelligence_index_version'] != payload['intelligence_index_version']:
                    raise ValueError('pagination changed during collection')
                ids.extend(x['id'] for x in nxt['data'])
            if len(ids) != len(set(ids)):
                raise ValueError('duplicate IDs across pages')
        if spec.get('children'):
            for label, link in sorted(payload['results'].items()):
                parts = urlsplit(link)
                if parts.scheme != 'https' or parts.netloc != 'alloevil.github.io' or not parts.path.startswith('/llm-benchmarks-tracker/api/v1/results/') or not label.replace('-', '').isalnum():
                    raise ValueError('unexpected result URL or label')
                child = get(link, '-' + label, 'object', 'tracker_results')
                if child.get('benchmark') != label or not isinstance(child.get('results'), list):
                    raise ValueError('unexpected tracker result schema')
        return rows, {'source': name, 'status': 'ok', 'required': spec['required'], 'files': len(rows)}
    except Exception as exc:
        # Do not write URLs or secrets from arbitrary HTTP error bodies into reports.
        return [], {'source': name, 'status': 'error', 'required': spec['required'], 'error': type(exc).__name__, 'http_status': getattr(exc, 'code', None)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', nargs='+', help='diagnostic subset; never replaces the full latest dataset')
    parser.add_argument('--public', action='store_true', help='collect only the redistribution-licensed source in a clean checkout')
    args = parser.parse_args()
    if args.public and (args.sources or (ROOT/'data/latest.ndjson').exists()):
        parser.error('--public requires a clean checkout and no --sources')
    specs = json.loads((ROOT / 'sources.json').read_text())
    if args.sources:
        unknown = set(args.sources) - {s['id'] for s in specs}
        if unknown:
            parser.error(f'unknown sources: {sorted(unknown)}')
        specs = [s for s in specs if s['id'] in args.sources]
    elif args.public:
        specs = [s for s in specs if s['id'] == 'api_price_index']
    else:
        specs = [s for s in specs if not s.get('diagnostic_only')]
    stamp = datetime.now(timezone.utc).isoformat()
    folder = ROOT / 'data' / 'snapshots' / stamp.replace(':', '').replace('+', '_')
    with ThreadPoolExecutor(max_workers=4) as pool:
        collected = list(pool.map(lambda s: collect(s, folder, stamp), specs))
    rows = [row for result, _ in collected for row in result]
    status = [report for _, report in collected]
    atomic(folder / 'status.json', json.dumps(status, indent=2).encode())
    atomic(ROOT / 'data' / 'last_attempt.json', json.dumps({'retrieved_at':stamp, 'sources':status}, indent=2).encode())
    print(json.dumps(status, indent=2))
    if any(s['required'] and s['status'] != 'ok' for s in status):
        return 1
    if not rows:
        return 1
    manifest = b''.join((json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n').encode() for row in rows)
    atomic(folder / 'manifest.ndjson', manifest)
    if not args.sources:
        atomic(ROOT / 'data' / 'latest.ndjson', manifest)
    return 0


if __name__ == '__main__':
    sys.exit(main())

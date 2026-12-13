"""Export only after successful dbt build. Local/private by default."""
import json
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

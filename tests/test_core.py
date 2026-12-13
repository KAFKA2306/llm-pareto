import hashlib
import json
from io import BytesIO
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from jinja2 import Environment, StrictUndefined
import fetch

ROOT = Path(__file__).resolve().parents[1]


class CoreTests(unittest.TestCase):
    def test_fetch_failure_never_becomes_success(self):
        spec = {'id':'test','url':'https://example.com','required':True,'shape':'data','license':'test','terms':'https://example.com'}
        with tempfile.TemporaryDirectory(dir=ROOT) as d, patch('fetch.urlopen', side_effect=OSError('offline')):
            rows, status = fetch.collect(spec, Path(d), 'test')
            self.assertEqual(rows, [])
            self.assertEqual(status['status'], 'error')
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_source_original_and_manifest_integrity(self):
        spec = {'id':'test','url':'https://example.com','required':True,'shape':'data','license':'test','terms':'https://example.com'}
        raw = b'{"data": [{"id": "a"}]}\n'
        with tempfile.TemporaryDirectory(dir=ROOT) as d, patch('fetch.urlopen', return_value=BytesIO(raw)):
            rows, status = fetch.collect(spec, Path(d), 'test')
            self.assertEqual(status['status'], 'ok')
            self.assertEqual(len(rows), 1)
            self.assertEqual((ROOT / rows[0]['path']).read_bytes(), raw)
            self.assertEqual(rows[0]['sha256'], hashlib.sha256(raw).hexdigest())
            self.assertNotIn('payload', rows[0])

    def test_bad_payload_rejected(self):
        for value in ({'error':'denied'}, {'data':[]}, [], None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                fetch.validate(value, 'data')

    def test_sql_frontier_including_ties_and_incomparable_costs(self):
        con = sqlite3.connect(':memory:')
        con.execute('create table comparable_offers(id text,metric text,benchmark_version text,benchmark_source text,source text,tariff text,score real,input_usd_mtok real,output_usd_mtok real,cached_input_usd_mtok real,cache_write_usd_mtok real)')
        rows=[('A',80,1,10,None),('B',80,2,11,0.5),('C',90,3,12,1),('D',80,1,10,None),('E',70,0.5,15,0.1),('F',81,4,2,0.4)]
        for name, score, inp, out, cache in rows:
            con.execute('insert into comparable_offers values (?,\'iq\',\'5\',\'aa\',\'aa\',\'quote\',?,?,?,?,null)',(name,score,inp,out,cache))
        con.execute("insert into comparable_offers values ('G','iq','4','aa','aa','quote',99,0,0,0,null)")
        env=Environment(undefined=StrictUndefined)
        for file in ('pareto_frontier','pareto_by_axis'):
            sql=env.from_string((ROOT/'models'/'marts'/f'{file}.sql').read_text()).render(ref=lambda x:x)
            result=con.execute(sql).fetchall()
            if file=='pareto_frontier':
                self.assertEqual({r[0] for r in result},{'A','C','D','E','F','G'})
            else:
                self.assertEqual({r[0] for r in result if r[-2]=='cached_input_usd_mtok'},{'C','E','F','G'})

    def test_registry_unique(self):
        specs=json.loads((ROOT/'sources.json').read_text())
        self.assertEqual(len(specs),len({s['id'] for s in specs}))
        self.assertTrue(all(s['url'].startswith('https://') and s['terms'].startswith('https://') for s in specs))


if __name__=='__main__': unittest.main()

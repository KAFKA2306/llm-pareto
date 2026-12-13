"""Generate clearly synthetic input for CI; never run in a live data directory."""
import hashlib
import json
from pathlib import Path

p = Path('data/latest.ndjson')
if p.exists():
    raise SystemExit('refusing to replace existing data')
p.parent.mkdir(exist_ok=True)
models = [{'id':k,'name':k,'evaluations':{'artificial_analysis_intelligence_index':s},'pricing':{'price_1m_input_tokens':i,'price_1m_output_tokens':o}} for k,s,i,o in [('a',80,1,10),('b',80,2,11),('c',90,3,12)]]
fixtures={
 'modelsdev':{'vendor':{'models':{'a':{'name':'a','modalities':{'output':['text']},'cost':{'input':1,'output':10}}}}},
 'openrouter':{'data':[{'id':'vendor/a','name':'a','architecture':{'output_modalities':['text']},'pricing':{'prompt':'0.000001','completion':'0.000010'}}]},
 'artificial_analysis':{'intelligence_index_version':5,'data':models},
 'api_price_index':{'models':[{'id':'vendor:a','name':'a','provider':{'id':'vendor'},'pricing':{'currency':'USD','tier':'standard','input_per_mtok':1,'output_per_mtok':10},'intelligence':{'score':100}}]},
}
rows = []
for source, payload in fixtures.items():
    path = p.parent / f'{source}.json'
    raw = json.dumps(payload).encode()
    path.write_bytes(raw)
    rows.append({'source':source,'url':'https://example.invalid/'+source,'retrieved_at':'2000-01-01T00:00:00Z','sha256':hashlib.sha256(raw).hexdigest(),'license':'synthetic','terms_url':'https://example.invalid','format':'json','path':path.as_posix()})
p.write_text(''.join(json.dumps(row)+'\n' for row in rows))

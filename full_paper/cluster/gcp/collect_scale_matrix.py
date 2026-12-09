"""Fetch a finite campaign snapshot and only score completed model endpoints."""
import argparse,hashlib,json,re,subprocess,sys
from dataclasses import asdict
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from hardware.cc_systolic_replay import ArrayConfig
from hardware.scale_cc_systolic import endpoint_cost
from hardware.shared_candidate_cost import shared_packed_cost

BUCKET='gs://fcsn-report-cc-research-20261121'


def main():
    p=argparse.ArgumentParser();p.add_argument('--run-id',required=True)
    p.add_argument('--model-index',type=int,choices=(3,7),required=True)
    p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if not re.fullmatch(r'cc-scale-20261123[a-z]?-(opt|qwen)',a.run_id):raise ValueError('Unexpected run')
    a.out.mkdir(parents=True,exist_ok=False)
    remote=f'{BUCKET}/runs/{a.run_id}/output/model-{a.model_index}/result.json'
    # gcloud.cmd is the native subprocess executable on Windows; never shell=True.
    import shutil
    cli=shutil.which('gcloud.cmd') or shutil.which('gcloud')
    if not cli:raise RuntimeError('gcloud is unavailable')
    subprocess.run([cli,'storage','cp',remote,str(a.out/'result.json'),'--project=fcsn-report','--quiet'],check=True)
    data=json.loads((a.out/'result.json').read_text());cycles=[]
    methods=['dense'] if 'dense' in data else []
    methods += [m for m,v in data['methods'].items() if v.get('status')=='completed']
    for bw in (128,192,256):
        cfg=ArrayConfig(input_words=bw,value_bits=16)
        for tokens in (1,128,2048):
            if not methods:continue
            dense=endpoint_cost(data,'dense',tokens,cfg)
            for method in methods:
                base=endpoint_cost(data,method,tokens,cfg)
                cc=method!='dense' and all('candidate_blocks' in d for d in data['methods'][method]['layers'])
                for layout in (('independent','shared') if cc else ('dense' if method=='dense' else 'channel',)):
                    cost={k:v for k,v in base.items() if isinstance(v,int)}
                    if layout=='shared':
                        change={k:0 for k in base['components']['ffn_output']}
                        for d in data['methods'][method]['layers']:
                            entry=shared_packed_cost(*d['shape'],d['width'],tokens,cfg)
                            for k,v in entry.items():change[k]+=v
                        for k,v in change.items():cost[k]+=v-base['components']['ffn_output'][k]
                    quality=data['dense'] if method=='dense' else data['methods'][method]['compressed']
                    cycles.append(dict(model=data['model']['model_id'],method=method,layout=layout,
                        config=asdict(cfg),tokens=tokens,**cost,
                        cycle_change_percent=100*(cost['cold_cycles']/dense['cold_cycles']-1),
                        measured_gpu_ppl={d:dict(ppl=v['ppl'],relative_change_percent=100*(v['ppl']/data['dense'][d]['ppl']-1)) for d,v in quality.items()}))
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    meta=dict(collected_utc=datetime.now(timezone.utc).isoformat(),run=a.run_id,remote=remote,
        raw_sha256=sha(a.out/'result.json'),campaign_status=data['status'],
        completed_compressed_methods=methods[1:],
        layer_counts={m:len(v['layers']) for m,v in data['methods'].items()},
        cycle_records=len(cycles),scope='development PPL and conditional linear cycles; no physical speedup',
        analysis_source_sha256={n:sha(ROOT/n) for n in ['cluster/gcp/collect_scale_matrix.py',
            'hardware/scale_cc_systolic.py','hardware/shared_candidate_cost.py','hardware/cc_systolic_replay.py']})
    (a.out/'cycles.json').write_text(json.dumps(cycles,indent=2,allow_nan=False)+'\n')
    (a.out/'collection.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(json.dumps(meta,indent=2))


if __name__=='__main__':main()

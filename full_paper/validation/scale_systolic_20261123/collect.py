"""Collect 486 CPU cycle points from six hash-verified existing GPU endpoints."""
from dataclasses import asdict
import hashlib,json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from hardware.cc_systolic_replay import ArrayConfig
from hardware.scale_cc_systolic import endpoint_cost


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    out=ROOT/'validation/results/scale_systolic_20261123'
    out.mkdir(parents=True,exist_ok=True)
    if (out/'cycles.json').exists():raise RuntimeError('Preserve existing collection')
    summary=ROOT/'validation/results/gcp_scale_20261121/summary.json'
    parent=json.loads(summary.read_text())
    sources=['hardware/scale_cc_systolic.py','hardware/lm_cc_systolic.py',
             'hardware/cc_systolic_replay.py','hardware/weight_stationary_schedule.py',
             'validation/scale_systolic_20261123/collect.py','validation/scale_systolic_20261123/PROTOCOL.md']
    launch=dict(source_sha256={n:sha(ROOT/n) for n in sources},
                parent_sha256=sha(summary),input_sha256=parent['evidence_sha256'],
                new_gpu_jobs=0,new_ppl_evaluations=0,scope='conditional linear cycles')
    (out/'launch.json').write_text(json.dumps(launch,indent=2)+'\n')
    results=[]
    for name,digest in parent['evidence_sha256'].items():
        path=ROOT/name
        if sha(path)!=digest:raise RuntimeError('Raw parent changed: '+name)
        record=json.loads(path.read_text())
        if record['status']!='completed':raise ValueError('Incomplete parent')
        for size in (64,128,256):
            for bw in (size//2,size,2*size):
                config=ArrayConfig(rows=size,columns=size,input_words=bw,partial_words=size,value_bits=16)
                for tokens in (1,128,2048):
                    dense=endpoint_cost(record,'dense',tokens,config)
                    for method in ('dense','nm_wanda_lsa_ls','nm_ria_lsa_ls'):
                        cost=dense if method=='dense' else endpoint_cost(record,method,tokens,config)
                        quality=record['dense'] if method=='dense' else record['methods'][method]['compressed']
                        results.append(dict(model=record['model']['model_id'],method=method,
                            seed=record['config']['seed'],dtype=record['config'].get('dtype','float16'),
                            parent_sha256=digest,config=asdict(config),tokens=tokens,**cost,
                            cycle_change_percent=100*(cost['cold_cycles']/dense['cold_cycles']-1),
                            useful_mac_saving_percent=100*(1-cost['useful_macs']/dense['useful_macs']),
                            measured_gpu_ppl={d:dict(ppl=q['ppl'],relative_change_percent=100*(q['ppl']/record['dense'][d]['ppl']-1)) for d,q in quality.items()}))
        print('COLLECTED',record['model']['model_id'],flush=True)
    assert len(results)==486
    for name,digest in launch['source_sha256'].items():assert sha(ROOT/name)==digest
    (out/'cycles.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    lines=['# Transformer scale and systolic cost collection','',
        'This collection adds 486 conditional linear-cycle records to six completed GPU model experiments. No new model evaluation or GPU job was run. Each point retains its source hash and measured PPL. The full data keeps all array sizes, input interfaces, workloads, methods and slowdowns.','',
        'The following slice uses RIA plus LS, a 128 x 128 array, and 2048 tokens per projection. Quality refers to the previously measured development endpoints. Cycles assume common clocks and ideal conflict-free on-chip service; they are not end-to-end speed or equal-area measurements.','',
        '| Model | C4 PPL change | Useful linear MAC saving | Cycle change: 128 words/clock | Cycle change: 256 words/clock |',
        '|---|---:|---:|---:|---:|']
    for model in dict.fromkeys(r['model'] for r in results):
        group=[r for r in results if r['model']==model and r['method']=='nm_ria_lsa_ls' and r['tokens']==2048 and r['config']['rows']==128]
        by={r['config']['input_words']:r for r in group};r=by[256]
        lines.append(f"| {model} | {r['measured_gpu_ppl']['c4_development']['relative_change_percent']:+.3f}% | {r['useful_mac_saving_percent']:.3f}% | {by[128]['cycle_change_percent']:+.3f}% | {r['cycle_change_percent']:+.3f}% |")
    lines+=['','A favorable compression-quality trend does not imply a monotone hardware-speed trend. Tile rounding, vocabulary-head share, grouped-query attention and the extra gated producer change the fraction of total work affected by CC. Absolute PPL is not compared across the two model families.','',
        'The inherited data use one calibration seed and development documents. The [prior scale analysis](../gcp_scale_20261121/REPORT.md) includes paired descriptive intervals and nonmonotone results. BF16 cycle counts are word-level estimates; no BF16 RTL or full-model hardware-arithmetic PPL is measured.','',
        'New OPT-6.7B and Qwen2.5-7B experiments remain pending cloud reauthentication. Planned methods and resource caps are in the [protocol](../../scale_systolic_20261123/PROTOCOL.md). See [raw cycle records](cycles.json), [source/input hashes](launch.json), and [implementation](../../../hardware/scale_cc_systolic.py).','']
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    (out/'status.json').write_text(json.dumps(dict(status='completed',records=len(results),
        raw_sha256=sha(out/'cycles.json'),new_gpu_jobs=0,large_model_campaign='awaiting_reauthentication'),indent=2)+'\n')


if __name__=='__main__':main()

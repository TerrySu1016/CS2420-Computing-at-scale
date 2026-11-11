"""Joint head/FFN calibration screen using exact decoded-token schedule costs."""
import json,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from ccpack.moderate import partial_pairs
from ccpack.pareto_allocate import frontier,select
from validation.run_phase3 import load_cache
from validation.run_opt import CACHE,digest_tensor
from validation.run_strong_control_schedule_v2 import profile,cost,attention_head
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


def main():
    out=ROOT/'validation/results/head_packing_screen.json'
    if out.exists():raise RuntimeError('Preserve calibration screen')
    torch.set_num_threads(2)
    sources=['validation/screen_head_packing.py','validation/HEAD_PACKING_SCREEN_PROTOCOL.md',
        'ccpack/pareto_allocate.py','tests/test_pareto_allocate.py','ccpack/moderate.py',
        'validation/run_strong_control_schedule_v2.py','hardware/uniform_issue_schedule.py',
        'hardware/aperiodic_schedule.py','hardware/weight_stationary_schedule.py']
    rec={'source_sha256':snapshot([ROOT/p for p in sources]),'started_unix':time.time(),
        'new_quality_evaluations':0,'confirmation_opened':False,'source_records_sha256':{}}
    def read(name):
        p=ROOT/name;rec['source_records_sha256'][name]=digest(p);return json.loads(p.read_text())
    try:
        candidates=read('.cache/proposalc/direction_d/candidates_seed0.json')
        heads=read('validation/results/head_ffn_baseline.json');assert heads['status']=='completed'
        assert digest(CACHE/'direction_d/candidates_seed0.json')==heads['ffn_candidate_file_sha256']
        meta,moments=load_cache(0);assert meta['calibration_sha256']==candidates['calibration_sha256']==heads['calibration_sha256']
        rec['moment_sha256']=meta['moment_sha256']
        weights=torch.load(CACHE/'opt-125m/pytorch_model.bin',map_location='cpu',weights_only=True)
        rec['dense_weights_sha256']=digest(CACHE/'opt-125m/pytorch_model.bin')
        metrics=[read(f'validation/results/post_route_hold/k1_a{a}/record.json') for a in [1,2]]
        assert all(x['timing_closed'] and x['electrical_checks_passed'] for x in metrics)
        area=metrics[1]['physical']['cell_area_um2']/metrics[0]['physical']['cell_area_um2']
        lists=[];maps={}
        for i,options in enumerate(candidates['lists']):
            ffn=[c for c in options if c['kind']!='cc' or c['k']==1]
            w=weights[f'model.decoder.layers.{i}.fc2.weight'].half()
            h=moments[f'{i}.fc2'];score=w.float().abs()*h.diag().clamp_min(0).sqrt()
            combined=[]
            for c in ffn:
                width=c.get('producer_width',c.get('width',3072));groups=None
                if c['kind']=='cc':
                    original,mask=partial_pairs(score,meta['pairs'][f'{i}.fc2'],c['groups'])
                    assert digest_tensor(mask)==c['mask_sha256'],c['id']
                    used=mask.any(0).nonzero().flatten().tolist();remap={v:j for j,v in enumerate(used)}
                    groups=[[remap[v] for v in g if v in remap] for g in original]
                    assert len(used)==width and len(groups)==c['groups'] and all(groups)
                    maps[c['id']]={'original_groups':original,'compact_groups':groups,'used_inputs':used,
                        'mask_sha256':c['mask_sha256']}
                ffn_cycles=cost([profile('fc1',width,768),profile('fc2',768,width,groups)],1,128,1)['cycles']
                for a in heads['head_candidates'][i]:
                    count=len(a['heads']);hidden=count*64
                    attention=cost([profile('q',hidden,768),profile('k',hidden,768),profile('v',hidden,768),
                        profile('out',768,hidden)],1,128,1)['cycles']+count*attention_head(128,1,128,1)
                    combined.append({'block':i,'ffn':c,'heads':a['heads'],'cycles':ffn_cycles+attention,
                        'proxy':c['proxy']+a['head_proxy'],'uses_cc':c['kind']=='cc'})
            lists.append(combined);print('HEAD PACKING COST',i,len(combined),flush=True)
        rec['packing_maps']=maps;assert len(maps)==36
        fixed=cost([profile('lm_head',50272,768)],1,128,1)['cycles']
        dense=fixed+sum(next(c['cycles'] for c in ls if c['ffn']['kind']=='dense' and len(c['heads'])==12) for ls in lists)
        old=read('validation/results/strong_control_schedule_v2.json')
        expected=next(r['cycles'] for r in old['workloads'] if r['model']=='opt125' and r['method']=='dense'
            and r['kind']=='decode' and r['length']==128 and r['input_words_per_cycle']==128
            and r['cluster']==1 and r['final_query_only'])
        assert dense==expected
        paths=frontier(lists,dense-fixed);rec['frontier_size']=len(paths)
        results=[]
        for budget in [.95,.90,.85,.80]:
            direct=select(paths,budget*dense,fixed,1.,False)
            packed=select(paths,budget*dense,fixed,area,True)
            ratio=packed['proxy']/direct['proxy'] if packed and direct and direct['proxy']>0 else None
            results.append({'dense_cost_fraction':budget,'direct':direct,'hybrid':packed,'hybrid_to_direct_proxy_ratio':ratio})
        primary=next(r for r in results if r['dense_cost_fraction']==.85)
        triggered=primary['hybrid_to_direct_proxy_ratio'] is not None and primary['hybrid_to_direct_proxy_ratio']<=.95
        rec.update(status='completed',dense_cycles=dense,fixed_cycles=fixed,platform_area_ratio=area,
            candidate_lists=lists,results=results,pilot_triggered=triggered,
            selected_for_initialization=primary if triggered else None,main_result_gate_pass=False)
    except Exception as exc:
        rec.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    rec['finished_unix']=time.time();out.write_text(json.dumps(rec,indent=2)+'\n')
    if rec['status']!='completed':raise RuntimeError('Calibration screen failure retained')
    text='# Exact-cost head/FFN packing calibration screen\n\n'
    text+='This screen reads no new model-quality data. All 36 support maps matched the original candidate cache. Whole-platform area is charged, and the direct baseline jointly selects heads and FFN widths using the same candidate scores and cost budget. The exact frontier is checked against exhaustive enumeration in a targeted unit test.\n\n'
    text+='| Dense cost budget | Direct proxy | Hybrid proxy | Ratio | Hybrid CC blocks |\n|---:|---:|---:|---:|---:|\n'
    for r in results:
        p=r['hybrid'];g=r['direct'];ratio=r['hybrid_to_direct_proxy_ratio']
        text+=f"| {r['dense_cost_fraction']:.0%} | {g['proxy'] if g else None} | {p['proxy'] if p else None} | {ratio} | {sum(c['uses_cc'] for c in p['choices']) if p else 0} |\n"
    text+=f'\nThe prespecified 85% pilot branch is **{triggered}**. '
    text+='A passing branch authorizes an assembled-model development test of both newly allocated methods; it is not evidence of better perplexity, independent replication or hardware acceleration. The additive proxy omits interactions and may rank the assembled models incorrectly. The physical ratio remains a small-macro sensitivity assumption.\n\n'
    text+='[Protocol](HEAD_PACKING_SCREEN_PROTOCOL.md) | [Raw screen](results/head_packing_screen.json)\n'
    (ROOT/'validation/HEAD_PACKING_SCREEN_REPORT.md').write_text(text,encoding='utf8')
    print('HEAD PACKING SCREEN',triggered,[r['hybrid_to_direct_proxy_ratio'] for r in results],flush=True)


if __name__=='__main__':main()

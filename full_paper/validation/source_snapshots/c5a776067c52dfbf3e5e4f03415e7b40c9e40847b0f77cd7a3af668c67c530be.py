"""Audit the full fixed three-seed support and structural development studies."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


def main():
    sources={};families={}
    def read(path,lines=False):
        p=ROOT/path;sources[path]=digest(p)
        return list(map(json.loads,p.read_text().splitlines())) if lines else json.loads(p.read_text())
    dense=next(r for r in read('validation/results/opt350_phase4.jsonl',True)
        if r['status']=='completed' and r['config']['recipe']=='dense')
    reference={'validation':dense['validation']['ppl'],'c4_development':dense['c4_heldout']['ppl']}
    def audit_quality(point):
        for name in reference:
            q=point[name]
            assert math.isfinite(q['ppl']) and q['ppl']>0
            assert abs(math.log(q['ppl'])-sum(q['window_nll'])/len(q['window_nll']))<2e-7
        return {'quality':{k:point[k]['ppl'] for k in reference},
            'dense_ratios':{k:point[k]['ppl']/reference[k] for k in reference},
            'passes_both':all(point[k]['ppl']<=1.1*reference[k] for k in reference)}
    for stem,method in [('cheap','diagonal_obs_ls'),('batch','obs_parallel')]:
        launchpath=f'validation/opt350_{stem}_transfer_launch.json';launch=read(launchpath)
        for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
        raw=read(f'validation/results/opt350_{stem}_transfer.jsonl',True)
        assert len(raw)==3 and all(r['status']=='completed' for r in raw)
        assert sorted(r['config']['seed'] for r in raw)==[0,1,2]
        values=[]
        for r in sorted(raw,key=lambda r:r['config']['seed']):
            assert r['launch_sha256']==sources[launchpath] and r['config']['method']==method and r['config']['rho']==.875
            assert r['validation_sha256']==dense['validation_sha256'] and r['development_c4_sha256']==dense['heldout_sha256']
            assert len(r['layers'])==len(r['parent_initial_mask_checks'])==24
            assert digest(ROOT/r['endpoint_path'])==r['endpoint_sha256']
            for layer in r['layers']:
                solver=layer['solver']
                if stem=='batch':
                    assert solver['fits']==2 and solver['anchored_after']<=solver['anchored_before']*(1+1e-7)
                else:assert solver['kept_kkt_relative_residual']<1e-4
            values.append({'seed':r['config']['seed'],**audit_quality(r),
                'relative_to_original_cc':{k:r[k]['ppl']/r['parent_quality'][k]['ppl'] for k in reference},
                'compression_seconds':r['compression_seconds'],'endpoint_path':r['endpoint_path'],
                'endpoint_sha256':r['endpoint_sha256']})
        families[method+'|0.875']={'method':method,'rho':.875,'rows':values,'eligible':all(r['passes_both'] for r in values)}
    launchpath='validation/opt350_head_ffn_launch.json';launch=read(launchpath)
    for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
    for seed in [0,1,2]:
        r=read(f'validation/results/opt350_head_ffn_seed{seed}.json')
        assert r['status']=='completed' and r['seed']==seed and r['launch_sha256']==sources[launchpath]
        assert r['validation_sha256']==dense['validation_sha256'] and r['development_c4_sha256']==dense['heldout_sha256']
        assert digest(ROOT/r['candidate_path'])==r['candidate_sha256']
        assert len(r['candidate_tables'])==24 and [p['rho'] for p in r['points']]==[.90,.925,.935,.95]
        for p in r['points']:
            assert digest(ROOT/p['endpoint_path'])==p['endpoint_sha256']
            hw=p['hardware'];choices=p['choice']['choices']
            assert len(choices)==len(hw['heads_per_block'])==24
            assert hw['heads_per_block']==[len(c['heads']) for c in choices]
            assert sum(math.ceil(m/128)*math.ceil(n/128) for m,n in hw['shapes'].values())==hw['decoder_tiles']
            assert p['choice']['proxy']<=p['pure_ffn_proxy_control']['proxy']+1e-12
            key='heads_ffn|'+str(p['rho'])
            family=families.setdefault(key,{'method':'heads_ffn','rho':p['rho'],'rows':[]})
            family['rows'].append({'seed':seed,**audit_quality(p),'decoder_tiles':hw['decoder_tiles'],
                'remaining_heads':sum(hw['heads_per_block']),'endpoint_path':p['endpoint_path'],
                'endpoint_sha256':p['endpoint_sha256'],'candidate_scoring_seconds':r['candidate_seconds']})
    for family in families.values():
        assert len(family['rows'])==3
        family['eligible']=all(r['passes_both'] for r in family['rows'])
    out={'status':'audited','source_sha256':snapshot([Path(__file__)]),'source_records_sha256':sources,
        'dense_reference':reference,'families':families,'primary_cc_method':'obs_parallel',
        'primary_cc_development_gate':families['obs_parallel|0.875']['eligible'],
        'confirmation_opened':False,'main_result_gate_pass':False}
    (ROOT/'validation/results/opt350_extended_quality_summary.json').write_text(json.dumps(out,indent=2)+'\n')
    text='# OPT-350M: complete support-selection and stronger structural comparison\n\n'
    text+='All three development seeds were required at every declared point. The fixed batch-OBS finalist is the primary CC recipe; diagonal OBS is an ablation. All endpoint hashes, masks/solver audit fields, evaluation identities, NLL reductions and structural shapes were checked. These are old development seeds and text, not independent confirmation.\n\n'
    text+='| Method | Retention | Seed | WT PPL | C4 PPL | Both within dense +10% |\n|---|---:|---:|---:|---:|---|\n'
    for f in families.values():
        for r in f['rows']:
            text+=f"| {f['method']} | {f['rho']} | {r['seed']} | {r['quality']['validation']:.5f} | {r['quality']['c4_development']:.5f} | {r['passes_both']} |\n"
    text+='\nA method/retention point is eligible only if all three seeds pass both limits. No seed-specific best-method selection is allowed. A structural allocation proxy cannot establish held-out quality. Runtime includes concurrent CPU research work and is not a controlled implementation-speed benchmark.\n\n'
    text+=f"The primary batch-OBS development quality gate is **{out['primary_cc_development_gate']}**. Actual execution costs and the strongest eligible structural point are still required; nominal retention alone does not establish a hardware benefit.\n\n"
    text+='[Full audit](results/opt350_extended_quality_summary.json) | [Batch extension and history correction](OPT350_BATCH_SELECTION_EXTENSION.md) | [Stronger baseline protocol](OPT350_HEAD_FFN_PROTOCOL.md)\n'
    (ROOT/'validation/OPT350_EXTENDED_QUALITY_REPORT.md').write_text(text,encoding='utf8')
    print('OPT350 EXTENDED QUALITY AUDITED',out['primary_cc_development_gate'],flush=True)


if __name__=='__main__':main()

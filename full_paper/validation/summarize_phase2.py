"""Derive a bounded research report from completed phase-2 ledgers."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1];R=ROOT/'validation/results';V=ROOT/'validation'

def load(name):
    return [json.loads(l) for l in (R/name).read_text(encoding='utf-8').splitlines()]

def main():
    files=['phase2_opt125m.jsonl','phase2_saved.jsonl','phase2_channel.jsonl','phase2_vision.jsonl']
    all_rows={f:load(f) for f in files}
    data={f:[r for r in rows if r['status']=='completed'] for f,rows in all_rows.items()}
    runs={r['config']['name']:r for r in data[files[0]]}
    saved=data[files[1]];channel=data[files[2]];vision=data[files[3]]
    assert len(runs)==14 and len(saved)==7 and len(channel)==6 and len(vision)==4
    old=load('opt125m_g2_dev.jsonl');dense=next(r for r in old if r['config']['grouping']=='dense')
    dense_test=next(r for r in load('opt125m_g1.jsonl') if r['method']=='dense')
    names=['fc2_ria','fc2_ria_seed1','fc2_ria_seed2']
    ria_val=[runs[n] for n in names]
    ria_test=[next(r for r in saved if r['config']['source_name']==n and r['config']['mode']=='compensated') for n in names]
    ch_val=[next(r for r in channel if r['config']=={'seed':s,'eval_split':'validation'}) for s in range(3)]
    ch_test=[next(r for r in channel if r['config']=={'seed':s,'eval_split':'test'}) for s in range(3)]
    val_inc=[r['ppl']/dense['ppl']-1 for r in ria_val]
    test_inc=[r['ppl']/dense_test['ppl']-1 for r in ria_test]
    masked=next(r for r in saved if r['config']['mode']=='masked')
    local={r['config']['source_name']:r for r in saved if r['config']['mode']=='local'}
    oldvision=load('vision_exploratory.jsonl')
    vision_info=[]
    rng=np.random.default_rng(2420)
    for model in ['convnext_base.fb_in1k','deit_base_patch16_224.fb_in1k']:
        base=next(r for r in oldvision if r['model']==model and r['method']=='dense')
        a=next(r for r in vision if r['model']==model and r['method']=='fc2_fixed_none')
        b=next(r for r in vision if r['model']==model and r['method']=='fc2_fixed_exact_ls')
        assert base['labels']==a['labels']==b['labels']
        assert [z['mask_sha256'] for z in a['layers']]==[z['mask_sha256'] for z in b['layers']]
        improvement=np.asarray(b['correct'],float)-np.asarray(a['correct'],float)
        labels=np.asarray(base['labels']);groups=[np.flatnonzero(labels==i) for i in range(1000)]
        assert all(len(g)==8 for g in groups)
        matrix=np.stack([improvement[g] for g in groups])
        # Fixed-class paired bootstrap, conditional on this one calibration split.
        draws=[]
        for _ in range(2000):
            ix=rng.integers(0,8,size=(1000,8));draws.append(np.take_along_axis(matrix,ix,axis=1).mean())
        ci=np.quantile(draws,[.025,.975])*100
        vision_info.append({'model':model,'dense_accuracy':base['accuracy'],'masked_accuracy':a['accuracy'],
                            'ls_accuracy':b['accuracy'],'ls_gain_pp':(b['accuracy']-a['accuracy'])*100,
                            'ls_gain_ci_pp':ci.tolist(),'parameter_fraction_removed':b['total_parameter_fraction_removed']})
    summary={'completed_counts':{f:len(r) for f,r in data.items()},
             'failed_attempt_counts':{f:len(all_rows[f])-len(r) for f,r in data.items()},
             'dense_validation_ppl':dense['ppl'],'dense_test_ppl':dense_test['ppl'],
             'ria_validation_ppl':[r['ppl'] for r in ria_val],'ria_test_ppl':[r['ppl'] for r in ria_test],
             'ria_validation_relative_increases':val_inc,'ria_test_relative_increases':test_inc,
             'quality_gate_passes_validation':sum(x<=.1 for x in val_inc),'quality_gate_passes_test':sum(x<=.1 for x in test_inc),
             'channel_validation_ppl':[r['ppl'] for r in ch_val],'channel_test_ppl':[r['ppl'] for r in ch_test],
             'frozen_mask_without_compensation_ppl':masked['ppl'],
             'local_pooled_error_reduction':{k:r['pooled_error_reduction'] for k,r in local.items()},
             'vision':vision_info,'peak_allocated_MiB':max(r.get('peak_allocated_MiB',0) for rows in data.values() for r in rows),
             'language_head_tiles':2358,'block_dense_tiles':5184,'block_compressed_tiles':4320,
             'ideal_block_linear_speedup':1.2,'ideal_decode_with_head_speedup':7542/6678,
             'ledger_sha256':{f:hashlib.sha256((R/f).read_bytes()).hexdigest() for f in files}}
    (R/'phase2_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    lines=['# Phase 2 result tables','',f'Dense OPT-125M: validation PPL {dense["ppl"]:.6f}, test PPL {dense_test["ppl"]:.6f}.','',
           '## Prespecified operator-family screen','',
           '| Only compressed family | Validation PPL | Increase | Ideal block tile ratio | Mean calibration local NMSE |',
           '|---|---:|---:|---:|---:|']
    for family in ['fc1','fc2','self_attn.q_proj','self_attn.k_proj','self_attn.v_proj','self_attn.out_proj']:
        r=runs['diagnostic_'+family];ls=[x['calibration_local_nmse'] for x in r['layers'] if x['compressed']]
        lines.append(f'| {family} | {r["ppl"]:.6f} | {(r["ppl"]/dense["ppl"]-1)*100:.2f}% | {r["hardware"]["ideal_tile_speedup"]:.4f} | {np.mean(ls):.6f} |')
    lines+=['','## Common 4,320-tile development budget','',
            '| Configuration | Validation PPL | Increase | Compression seconds |','|---|---:|---:|---:|']
    for name in ['uniform_fixed_matched_tiles','diagnostic_fc2','fc2_swap','fc2_cov','fc2_ria','fc2_ria_mean','fc2_ria_affine']:
        r=runs[name];assert r['hardware']['packed_tiles']==4320
        lines.append(f'| {name} | {r["ppl"]:.6f} | {(r["ppl"]/dense["ppl"]-1)*100:.2f}% | {r["compression_seconds"]:.1f} |')
    lines.append(f'| Physically sliced FFN75 + shared LS | {ch_val[0]["ppl"]:.6f} | {(ch_val[0]["ppl"]/dense["ppl"]-1)*100:.2f}% | {ch_val[0]["compression_seconds"]:.1f} |')
    lines+=['','## Frozen recipe confirmation','',
            '| Seed | CC validation PPL | Channel validation PPL | CC test PPL | Channel test PPL | CC test increase |','|---:|---:|---:|---:|---:|---:|']
    for i in range(3):
        lines.append(f'| {i} | {ria_val[i]["ppl"]:.6f} | {ch_val[i]["ppl"]:.6f} | {ria_test[i]["ppl"]:.6f} | {ch_test[i]["ppl"]:.6f} | {test_inc[i]*100:.2f}% |')
    lines+=['','## Fixed-support mechanism controls','',f'Validation PPL without compensation on the exact seed-0 RIA mask: **{masked["ppl"]:.6f}**.','',
            '| Recovery rule | Pooled held-out local squared-error reduction vs masking |','|---|---:|']
    for name,r in local.items():lines.append(f'| {name} | {r["pooled_error_reduction"]*100:.2f}% |')
    lines+=['','The pooled metric weights layers by masked squared error. It uses the same fresh dense trajectories and disjoint C4 documents. It is not an accumulated-model error measure.','',
            '## Role-matched vision controls','',
            '| Model | Dense top-1 | FC2 masking | Same mask + LS | LS recovery (pp, conditional 95% CI) | Total parameter fraction removed |',
            '|---|---:|---:|---:|---:|---:|']
    for r in vision_info:
        lo,hi=r['ls_gain_ci_pp'];lines.append(f'| {r["model"]} | {100*r["dense_accuracy"]:.4f}% | {100*r["masked_accuracy"]:.4f}% | {100*r["ls_accuracy"]:.4f}% | {r["ls_gain_pp"]:.4f} [{lo:.4f}, {hi:.4f}] | {100*r["parameter_fraction_removed"]:.2f}% |')
    lines+=['','Intervals use 2,000 paired resamples within the fixed 1,000 classes, conditional on one calibration split and checkpoint pair. The models lose different fractions of total parameters.','']
    (V/'PHASE2_RESULT_TABLES.md').write_text('\n'.join(lines),encoding='utf-8')

    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    figdir=V/'figures/phase2';figdir.mkdir(parents=True,exist_ok=True)
    fig,ax=plt.subplots(1,2,figsize=(11,4.6),layout='constrained')
    labels=['Uniform\nfixed','FC2\nfixed','FC2\nswap','FC2\ncovariance','FC2\nRIA','Sliced\nFFN75']
    points=[runs[n]['ppl'] for n in ['uniform_fixed_matched_tiles','diagnostic_fc2','fc2_swap','fc2_cov','fc2_ria']]+[ch_val[0]['ppl']]
    ax[0].scatter(np.arange(6),points,s=65,color=['#8b939e']*4+['#286a9b','#d79252'],zorder=3)
    ax[0].set_xticks(np.arange(6),labels);ax[0].set_ylim(25,max(points)+2)
    ax[0].axhline(dense['ppl']*1.1,color='#555',ls='--',label='10% PPL increase limit')
    ax[0].set_ylabel('Validation perplexity');ax[0].set_title('Same 4,320 block-linear tiles, seed 0')
    ax[0].legend(fontsize=8)
    for i,v in enumerate(points):ax[0].text(i,v+.3,f'{v:.2f}',ha='center',fontsize=8)
    ax[1].plot(range(3),[r['ppl'] for r in ria_test],'o-',color='#286a9b',label='FC2 RIA + LS')
    ax[1].plot(range(3),[r['ppl'] for r in ch_test],'s-',color='#d79252',label='Physically sliced FFN75 + LS')
    ax[1].axhline(dense_test['ppl']*1.1,color='#555',ls='--',label='10% limit')
    ax[1].set_xticks(range(3));ax[1].set_xlabel('Calibration / pipeline seed');ax[1].set_ylabel('Test perplexity')
    ax[1].set_title('Frozen recipes on WikiText-2 test');ax[1].legend(fontsize=8)
    fig.savefig(figdir/'quality_and_confirmation.png',dpi=180);fig.savefig(figdir/'quality_and_confirmation.pdf');plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4.3),layout='constrained')
    for name,label in [('fc2_ria_mean','Mean only'),('fc2_ria','Homogeneous LS'),('fc2_ria_affine','Affine LS')]:
        values=local[name]['local_errors']
        style={'marker':'x','linestyle':'--','markersize':7} if name=='fc2_ria_affine' else {'marker':'o'}
        ax.plot(range(1,13),[values[f'{i}.fc2']['compensated_nmse'] for i in range(12)],label=label,**style)
    vals=local['fc2_ria']['local_errors']
    ax.plot(range(1,13),[vals[f'{i}.fc2']['masked_nmse'] for i in range(12)],'k--',label='Mask only')
    ax.set_yscale('log');ax.set_xlabel('Transformer block');ax.set_ylabel('Held-out local NMSE')
    ax.set_title('Same FC2 supports, disjoint C4 inputs, dense trajectories');ax.legend()
    fig.savefig(figdir/'local_recovery.png',dpi=180);fig.savefig(figdir/'local_recovery.pdf');plt.close(fig)
    fig,ax=plt.subplots(figsize=(7.4,4.4),layout='constrained')
    x=np.arange(2);width=.33
    ax.bar(x-width/2,[(r['dense_accuracy']-r['masked_accuracy'])*100 for r in vision_info],width,label='FC2 masking',color='#aaa')
    ax.bar(x+width/2,[(r['dense_accuracy']-r['ls_accuracy'])*100 for r in vision_info],width,label='Same mask + LS',color='#286a9b')
    ax.set_xticks(x,[f'ConvNeXt-B\n{vision_info[0]["parameter_fraction_removed"]*100:.2f}% params removed',f'DeiT-B\n{vision_info[1]["parameter_fraction_removed"]*100:.2f}% params removed'])
    ax.set_ylabel('Top-1 accuracy loss (percentage points)');ax.set_title('Only MLP contraction layers, fixed 1-of-2 groups')
    ax.set_ylim(0,4.8)
    ax.legend();fig.savefig(figdir/'vision_role_control.png',dpi=180);fig.savefig(figdir/'vision_role_control.pdf');plt.close(fig)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()

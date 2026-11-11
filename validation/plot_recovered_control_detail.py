"""Complement the complete-range plot with an explicitly labeled gate zoom."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest
from validation.summarize_recovered_controls import DENSE,LABELS

parser=argparse.ArgumentParser();parser.add_argument('--suite',choices=['teacher','context'],required=True)
args=parser.parse_args();path=ROOT/f'validation/results/{args.suite}_strong_controls_summary.json'
result=json.loads(path.read_text());assert result['status']=='audited'
rows=result['rows'];keys=list(dict.fromkeys((r['mode'],r['objective']) for r in rows))
fig,axes=plt.subplots(2,2,figsize=(11,7.2),sharex=True)
for index,key in enumerate(keys):
    selected=[r for r in rows if (r['mode'],r['objective'])==key]
    for col,dataset in enumerate(DENSE):
        for row in [0,1]:
            if row==1 and key[0]=='slice512':continue
            axes[row,col].plot([r['input_tokens']/2**20 for r in selected],[r['quality'][dataset] for r in selected],
                marker='o',color=f'C{index}',label=LABELS['_'.join(key)])
for col,(dataset,title) in enumerate(zip(DENSE,['WikiText-2 validation','C4 development'])):
    for row in [0,1]:
        ax=axes[row,col];ax.axhline(DENSE[dataset]*1.1,color='black',ls='--',label='Dense +10% limit')
        ax.set_ylabel('Perplexity');ax.grid(alpha=.2)
        ax.set_title(title+(' - complete range' if row==0 else ' - gate detail; SliceGPT outside view'),fontsize=10)
        ax.set_xticks(sorted({r['input_tokens']/2**20 for r in rows}))
    values=[r['quality'][dataset] for r in rows if r['mode']!='slice512']+[DENSE[dataset]*1.1]
    margin=.12*(max(values)-min(values))
    axes[1,col].set_ylim(min(values)-margin,max(values)+margin)
    axes[1,col].set_xlabel('Unique recovery input tokens (Mi tokens)')
handles,labels=axes[0,0].get_legend_handles_labels()
fig.legend(handles,labels,loc='lower center',ncol=4,fontsize=8)
fig.suptitle('Complete structural controls: full range and quality-gate detail')
fig.tight_layout(rect=[0,.10,1,.95])
out=ROOT/f'validation/figures/{args.suite}_strong_controls'
fig.savefig(out/'gate_detail.png',dpi=180);fig.savefig(out/'gate_detail.svg');plt.close(fig)
(out/'gate_detail_provenance.json').write_text(json.dumps({'summary_sha256':digest(path),
    'plot_source_sha256':digest(Path(__file__)),'new_model_evaluations':0,
    'zoom_scope':'SliceGPT retained in complete-range panels; omitted from explicitly labeled gate detail only.'},indent=2)+'\n')
print('CONTROL DETAIL PLOT',args.suite)

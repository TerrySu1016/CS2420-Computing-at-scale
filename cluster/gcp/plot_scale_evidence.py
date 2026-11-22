"""Scientific figures from audited summaries; no experiment selection or new fitting."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

COLORS = {'nm_wanda_lsa_ls':'#2673b8', 'nm_ria_lsa_ls':'#cf6628'}
LABELS = {'nm_wanda_lsa_ls':'Wanda-style grouping + LS', 'nm_ria_lsa_ls':'RIA-style grouping + LS'}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--scale',required=True)
    parser.add_argument('--matched',required=True)
    parser.add_argument('--frontier',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    scale=json.loads(Path(args.scale).read_text())
    matched=json.loads(Path(args.matched).read_text())
    frontier=json.loads(Path(args.frontier).read_text())
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.grid':True,'grid.alpha':.2,'axes.axisbelow':True})
    fig, axes=plt.subplots(2,2,figsize=(11,7.2),squeeze=False)
    for row,family in enumerate(('opt','qwen2')):
        for col,dataset in enumerate(('wikitext_validation','c4_development')):
            ax=axes[row,col]
            for method in COLORS:
                points=sorted([p for p in scale['rows'] if p['family']==family and p['method']==method
                               and p['dataset']==dataset],key=lambda p:p['parameters'])
                if not points:
                    continue
                x=[p['parameters']/1e9 for p in points]
                y=[p['relative_ppl_percent'] for p in points]
                ax.plot(x,y,'o-',color=COLORS[method],label=LABELS[method])
                # A descriptive bootstrap interval can miss the observed mean;
                # draw its endpoints directly, without clamping the interval.
                ax.vlines(x,[p['descriptive_relative_ppl_95_interval'][0] for p in points],
                          [p['descriptive_relative_ppl_95_interval'][1] for p in points],
                          color=COLORS[method],alpha=.65,lw=1.5)
            ax.axhline(0,color='#777777',lw=.8)
            ax.set_title(f'{"OPT / FP16" if family=="opt" else "Qwen2.5 / BF16"} — {"WikiText validation" if col==0 else "C4 development"}')
            ax.set_xlabel('Parameters (billions)')
            ax.set_ylabel('PPL change from own dense model (%)')
    axes[0,0].legend(frameon=False,fontsize=9)
    fig.suptitle('One-shot 3-of-4 FFN-output compression across model sizes',fontsize=14)
    coverage = 'All six checkpoints completed.' if not scale['missing_model_indices'] else 'Missing sizes are not imputed.'
    fig.text(.5,.015,f'One calibration seed; descriptive paired-window intervals. {coverage} No gradient recovery.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.04,1,.95))
    for ext in ('png','pdf'):
        fig.savefig(output/f'scale.{ext}',dpi=180)
    plt.close(fig)

    models=list(dict.fromkeys(p['model'] for p in frontier['points']))
    fig, axes=plt.subplots(1,len(models),figsize=(4.3*len(models),4.4),squeeze=False)
    for ax,model in zip(axes[0],models):
        points=[p for p in frontier['points'] if p['model']==model]
        channel=[p for p in points if p['coupled_channel']]
        x=[0]+[p['whole_linear_tile_saving_percent'] for p in channel]
        y=[0]+[max(p['dense_relative_ppl_percent'].values()) for p in channel]
        ordered=sorted(zip(x,y))
        ax.plot([p[0] for p in ordered],[p[1] for p in ordered],'s:',color='#555555',label='Coupled channel + LS')
        for p in points:
            if not p['coupled_channel']:
                wanda='wanda' in p['method']
                ax.scatter(p['whole_linear_tile_saving_percent'],max(p['dense_relative_ppl_percent'].values()),
                           facecolors='none' if wanda else COLORS[p['method']],edgecolors=COLORS[p['method']],
                           marker='o' if wanda else 'D',s=80 if wanda else 32,
                           label=LABELS[p['method']],zorder=3)
        for limit in (1,3,5,10):
            ax.axhline(limit,color='#bdbdbd',lw=.65)
        ax.set_title(model.replace('facebook/',''))
        ax.set_xlabel('Whole-linear tile saving (%) →')
        ax.set_ylabel('Worst PPL increase across both sets (%) ↓')
        ax.set_ylim(-.3,10.5)
    axes[0,0].legend(frameon=False,fontsize=8,loc='upper left')
    fig.suptitle('Observed quality/work frontier — selectors and input service still cost extra',fontsize=12)
    fig.text(.5,.018,'Channel points retain 87.5%, 93.75%, 96.875%; CC retains 75% of FC2. Dotted lines only connect measured budgets.',ha='center',fontsize=8.5)
    fig.tight_layout(rect=(0,.065,1,.94))
    for ext in ('png','pdf'):
        fig.savefig(output/f'quality_work.{ext}',dpi=180)
    plt.close(fig)

    fig,axes=plt.subplots(1,2,figsize=(10.5,4.4))
    for ax,dataset in zip(axes,('wikitext_validation','c4_development')):
        for method in COLORS:
            rows=[p for p in matched['rows'] if p['method']==method and p['dataset']==dataset]
            ax.plot(range(len(rows)),[p['cc_dense_relative_percent'] for p in rows],
                    'o-',color=COLORS[method],label=LABELS[method])
        rows=[p for p in matched['rows'] if p['method']==next(iter(COLORS)) and p['dataset']==dataset]
        ax.plot(range(len(rows)),[p['channel_dense_relative_percent'] for p in rows],
                's-',color='#555555',label='Coupled channel + LS')
        ax.set_xticks(range(len(rows)),[p['model'].replace('facebook/','') for p in rows])
        ax.set_title('WikiText validation' if dataset.startswith('wiki') else 'C4 development')
        ax.set_ylabel('PPL change from dense (%)')
        ax.axhline(0,color='#777777',lw=.8)
    axes[0].legend(frameon=False,fontsize=9)
    fig.suptitle('Same static FFN work: row-specific CC retains more quality',fontsize=14)
    fig.text(.5,.015,'One calibration seed; matched tokens, moments and checkpoint. Equal work does not mean equal area, latency or storage.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.04,1,.94))
    for ext in ('png','pdf'):
        fig.savefig(output/f'matched_work.{ext}',dpi=180)
    plt.close(fig)


if __name__=='__main__':
    main()

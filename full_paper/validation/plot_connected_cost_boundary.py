"""Publication figure from audited data; no experiment or selection."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parents[1]
raw=json.loads((root/'validation/results/connected_tile_summary.json').read_text())
assert raw['status']=='audited'
rows=[r for r in raw['workloads'] if r['kind']=='prefill' or r['input_words_per_cycle']==128]
fig,axes=plt.subplots(1,2,figsize=(11,4.6),gridspec_kw={'width_ratios':[1,2.8]})
p=raw['physical'];areas=[r['cell_area_um2']/1000 for r in p]
axes[0].bar(['Direct\nalpha=1','CC\nalpha=2'],areas,color=['#748692','#197b90'],width=.55)
axes[0].set_ylim(0,185);axes[0].set_ylabel('Cell area (thousand um²)')
for i,value in enumerate(areas):axes[0].text(i,value+2,f'{value:.2f}',ha='center',fontsize=9)
axes[0].set_title('8 × 4 connected macro\n10 ns; CTS + global route',fontsize=10)
premium=100*(raw['macro_area_ratio']-1)
labels=[f"{'P' if r['kind']=='prefill' else 'D'}{r['length']}\nB={r['input_words_per_cycle']}" for r in rows]
values=[100*r['allowed_extra_area_times_clock'] for r in rows]
axes[1].bar(range(len(rows)),values,color=['#197b90' if v>0 else '#a8b4bb' for v in values])
axes[1].axhline(premium,color='#ae473a',ls='--',label=f'Measured macro premium: {premium:.2f}%')
axes[1].axhline(0,color='black',linewidth=.6)
axes[1].set_xticks(range(len(rows)),labels,fontsize=8)
axes[1].set_ylabel('Allowed extra area × clock period (%)')
axes[1].set_title('OPT-350M development quality frontier\n128 × 128 logical array; nonuniform issue',fontsize=10)
axes[1].legend(frameon=False,fontsize=8,loc='lower right')
for ax in axes:ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
fig.text(.5,.02,'P = prefill; D = decode. Cross-scale sensitivity only; controller, banking and full-array physical cost remain unmeasured.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.05,1,1))
out=root/'validation/figures/connected_tile';out.mkdir(parents=True,exist_ok=True)
for ext in ['png','svg']:fig.savefig(out/f'cost_boundary.{ext}',dpi=180)
print('CONNECTED COST FIGURE WRITTEN')

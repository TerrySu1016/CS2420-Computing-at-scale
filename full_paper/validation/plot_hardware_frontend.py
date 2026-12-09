import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
result=json.loads((ROOT/'validation/results/hardware_frontend_summary.json').read_text());assert result['complete']
out=ROOT/'validation/figures/phase4';out.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(10.5,4.2),layout='constrained')
for rows,color in [(1,'#4878D0'),(16,'#D98238'),(128,'#237B75')]:
    rr=sorted([r for r in result['records'] if r['rows']==rows],key=lambda x:x['alpha'])
    for ax,key in zip(axes,['cell_area_per_receiver_um2','register_path_required_ns_including_uncertainty']):
        ax.plot(range(4),[r[key] for r in rr],'-o',color=color,label=f'{rows} receiver'+('s' if rows>1 else ''))
        ax.set_xticks(range(4),['1 (direct)','2','4','8']);ax.set_xlabel('Maximum input choices per cell');ax.grid(alpha=.15)
axes[0].set_ylabel('Post-repair cell area / receiver (um²)');axes[0].set_title('Input network only; MAC excluded');axes[0].legend(fontsize=8)
axes[1].set_ylabel('Register-path requirement (ns)');axes[1].set_title('Global-route RC; ideal clock, 50 ps margin')
fig.savefig(out/'hardware_frontend.png',dpi=180);fig.savefig(out/'hardware_frontend.pdf');plt.close(fig)

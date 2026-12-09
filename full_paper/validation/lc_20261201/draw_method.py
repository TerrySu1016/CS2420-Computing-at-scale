"""Vector scientific diagram of the implemented shared-stream format."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'paper/lc_20261201/figures';OUT.mkdir(exist_ok=True)
fig,ax=plt.subplots(figsize=(7.2,2.4));ax.set(xlim=(0,10),ylim=(0,3));ax.axis('off')
def box(x,y,w,h,text,color='#e5f0f4',size=9):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.07',facecolor=color,edgecolor='#315a6b',linewidth=.8))
    ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=size)
def arrow(a,b):ax.annotate('',xy=b,xytext=a,arrowprops=dict(arrowstyle='->',color='#52666f',lw=1))
box(.1,.88,1.15,1.05,'Original\ninputs\n$x_a, x_b$')
box(1.85,.65,2.7,1.52,'Shared once per pair\n$x_a$    $x_b$\n$x_a+c x_b$\n$x_a-c x_b$')
arrow((1.3,1.4),(1.77,1.4))
ax.plot([5.1,5.1],[.35,2.45],color='#146c94',lw=2)
arrow((4.65,1.4),(5.08,1.4))
for row,y in enumerate((2.1,1.18,.26)):
    box(5.65,y,1.52,.53,f'Row {row} selector',size=8)
    box(7.6,y,1.28,.53,f'MAC\nweight $\\beta_{row}$',color='#edf1e5',size=8)
    arrow((5.1,y+.265),(5.57,y+.265));arrow((7.25,y+.265),(7.52,y+.265));arrow((8.97,y+.265),(9.55,y+.265))
ax.text(3.2,.2,'Fixed $c=1$: add/subtract only',fontsize=8,ha='center',color='#315a6b')
ax.text(7.3,2.88,'One coefficient + 2 selection bits per row',fontsize=9,ha='center')
ax.text(9.48,2.75,'Partial\nsums',fontsize=8,ha='center')
fig.tight_layout(pad=.25)
fig.savefig(OUT/'method.pdf');fig.savefig(OUT/'method.png',dpi=180)

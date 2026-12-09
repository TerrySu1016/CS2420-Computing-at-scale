"""Freeze an equal-training graph comparator with extra area-matched work."""
import hashlib,json,math,py_compile
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
prior=json.loads((ROOT/'validation/direction_c_launch_v2.json').read_text())
sources={k.replace('\\','/'):v for k,v in prior['source_sha256'].items()}
original=ROOT/'validation/run_direction_c.py';assert sha(original)==sources['validation/run_direction_c.py']
evidence=json.loads((ROOT/'validation/results/predecode_control_summary.json').read_text())
area=evidence['profiles']['area_ratios']['1'];cap=12*math.floor((6246*area-2358)/12)
assert cap==4008 and not (ROOT/'validation/directions_confirmation_launch.json').exists()
code=original.read_text()
begin=code.index('@torch.no_grad()\ndef build(');end=code.index('\n\ndef main():',begin)
builder='''@torch.no_grad()
def build(model,mode):
    from ccpack.frontier import graph_widths,graph_tiles
    from validation.run_phase4_curves import graph_sensitivity
    from validation.run_opt import prepare_tokens
    meta,moments=load_cache(0)
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    _,calib,info=prepare_tokens(tokenizer,0,128,2048)
    assert digest_tensor(calib)==meta['calibration_sha256']
    sensitivity=graph_sensitivity(0,model,calib,meta,moments)
    widths=graph_widths(4008,sensitivity['values']);assert graph_tiles(widths)==4008
    details=[];masks={}
    for i,b in enumerate(model.model.decoder.layers):
        if widths[i]<3072:details.append({'block':i,'graph':slice_ffn(b,moments[f'{i}.fc2'].to('cuda'),widths[i])})
        for name,layer in b.named_modules():
            if isinstance(layer,torch.nn.Linear):
                masks[f'model.decoder.layers.{i}.{name}.weight']=torch.ones_like(layer.weight,dtype=torch.bool)
    counts={f'{i}.{n}':m.in_features for i,b in enumerate(model.model.decoder.layers) for n,m in b.named_modules() if isinstance(m,torch.nn.Linear)}
    hw=hardware(model,counts,'opt125');assert hw['tiles']==4008
    hw.update(area_ratio=1.,area_adjusted_full_tiles=6366,allocation=widths,
              calibration_sha256=meta['calibration_sha256'],packing_comparison_full_tiles=6246)
    return masks,details,hw
'''
code=code[:begin]+builder+code[end:]
for before,after in {
 '"""Matched retained-weight recovery, fixed masks and fixed token budget."""':'"""Area-matched stronger graph baseline, exact original 1M recovery schedule."""',
 'direction_c_launch_v2.json':'direction_c_cost_launch.json',
 'results/direction_c.jsonl':'results/direction_c_cost.jsonl',
 "choices=['graph','cc','hybrid']":"choices=['graph']",
 "CACHE/'directions_recovery'":"CACHE/'directions_recovery_cost'",
 "print('RECOVERY RESULT'":"print('RECOVERY COST RESULT'",
}.items():
 assert before in code,before
 code=code.replace(before,after)
target=ROOT/'validation/run_direction_c_cost.py';assert not target.exists()
target.write_text(code,encoding='utf8');py_compile.compile(str(target),doraise=True)
del sources['validation/run_direction_c.py']
for name in ['validation/run_direction_c_cost.py','validation/create_c_cost_control.py','validation/DIRECTION_C_COST_CONTROL.md','ccpack/frontier.py']:
 sources[name]=sha(ROOT/name)
for name,h in sources.items():
 assert sha(ROOT/name)==h,name
 archive=ROOT/'validation/source_snapshots'/(h+Path(name).suffix)
 if not archive.exists():archive.write_bytes((ROOT/name).read_bytes())
launch={**prior,'created_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':sources,'plans':[{'mode':'graph'}],
 'parent_launch_sha256':sha(ROOT/'validation/direction_c_launch_v2.json'),
 'cost_match':{'packing_area_ratio':area,'packing_full_tiles':6246,'graph_full_tiles':6366,'graph_block_tiles':cap,
 'physical_summary_sha256':sha(ROOT/'validation/results/predecode_control_summary.json')},
 'purpose':'Stronger graph baseline at matched area-adjusted full static-linear work, same 1M recovery.'}
(ROOT/'validation/direction_c_cost_launch.json').write_text(json.dumps(launch,indent=2))
print(json.dumps(launch['cost_match']))

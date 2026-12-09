"""Exploratory lower bound; no new weights, allocation or quality evaluation."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
p=ROOT/'validation/results/aperiodic_second_model.json';raw=json.loads(p.read_text())
assert raw['status']=='completed' and len(raw['mask_checks'])==72
rows=[]
for key,ops in raw['layouts'].items():
    if not key.startswith('cc_sensitive|'):continue
    original=sum(math.ceil(op['m']/128)*len(op['chunks']) for op in ops)
    for capacity in [16,32,64,96,128]:
        total=0;limited=[]
        for op in ops:
            arities=[a for chunk in op['chunks'] for a in chunk['arities']]
            assert set(arities)<={1,2}
            pairs=arities.count(2);groups=len(arities)
            before=math.ceil(groups/128)
            after=max(before,math.ceil(pairs/capacity))
            total+=math.ceil(op['m']/128)*after
            if after>before:limited.append({'key':op['key'],'groups':groups,'pairs':pairs,'row_tiles':math.ceil(op['m']/128),
                'old_column_tiles':before,'lower_bound_column_tiles':after})
        rows.append({'layout':key,'dual_columns_per_128':capacity,'original_tiles':original,
            'tile_lower_bound':total,'minimum_tile_inflation':total/original-1,'capacity_limited_layers':limited})
out={'status':'completed','exploratory':True,'parent_sha256':digest(p),'source_sha256':snapshot([Path(__file__)]),
    'new_quality_evaluations':0,'rows':rows,
    'bound':'Per operator, tiles >= max(ceil(groups/128), ceil(pairs/dual_capacity)), multiplied by row tiles.',
    'scope':'Unchanged OPT-350M rho=0.90 supports; ignores slot-position padding and all physical costs; not an impossibility proof.'}
dest=ROOT/'validation/results/dual_column_capacity_screen.json'
if dest.exists():raise RuntimeError('Preserve exploratory screen')
dest.write_text(json.dumps(out,indent=2)+'\n')
print('DUAL CAPACITY SCREEN',len(rows))

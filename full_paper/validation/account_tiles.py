"""Count physical tile work for actual OPT matrix shapes; no timing simulation."""
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
rows=[json.loads(line) for line in (ROOT/'validation/results/opt125m_g2_dev.jsonl').read_text().splitlines()]
records=[]
for rho in [.5,.875]:
    run=next(r for r in rows if r['status']=='completed' and r['config']['grouping']=='swap'
             and r['config']['compensation']=='obs' and r['config']['seed']==0 and r['config']['rho']==rho)
    for width in [16,32,64,128,256]:
        dense_tiles=packed_tiles=0
        per_layer=[]
        for layer in run['layers']:
            m,n=layer['shape'];g=layer['groups']
            before=math.ceil(m/128)*math.ceil(n/width)
            after=math.ceil(m/128)*math.ceil(g/width)
            dense_tiles+=before;packed_tiles+=after
            per_layer.append({'block':layer['block'],'matrix':layer['matrix'],'dense_tiles':before,'packed_tiles':after})
        records.append({'retained_column_ratio':rho,'array_rows':128,'array_columns':width,
                        'dense_tiles':dense_tiles,'packed_tiles':packed_tiles,
                        'tile_work_ratio':packed_tiles/dense_tiles,
                        'ideal_speedup_if_time_proportional_to_tile_count':dense_tiles/packed_tiles,
                        'layers':per_layer})
result={'scope':'Analytical tiling of actual OPT-125M linear shapes; not an implemented accelerator or cycle model.',
        'assumptions':['Same 128-row physical array, same per-tile work/time, all rows/columns padded to physical dimensions.',
                       'Same numeric precision, clock and token dimension; ignore input routing, selector delay, partial-sum and pipeline overhead.',
                       'Only pruned block linear operators counted; other model operators can only reduce an Amdahl gain if their cost stays unchanged.',
                       'Do not use as a universal speedup bound for unrelated schedules or microarchitectures.'],
        'unrounded_slot_work_speedup_at_rho_0_875':1/.875,'records':records}
(ROOT/'validation/results/tile_accounting.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
for r in records:print({k:v for k,v in r.items() if k!='layers'})

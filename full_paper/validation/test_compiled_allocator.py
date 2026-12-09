"""Exhaustive independent oracle for the small global-architecture allocation."""
import itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.run_direction_d import allocate,FIXED_TILES,DENSE_TILES

lists=[]
for i in range(3):
    lists.append([
      {'kind':'dense','tiles':288,'proxy':0.,'value_bits':100},
      {'kind':'graph','tiles':216,'proxy':.02*(i+1),'value_bits':80},
      {'kind':'cc','k':1,'tiles':240,'proxy':.003*(i+1),'value_bits':90,'paired_groups':1},
      {'kind':'cc','k':4,'tiles':228,'proxy':.012*(i+1),'value_bits':90,'paired_groups':1}])
profiles={0:1.,1:1.04,4:1.008};checks=0
for mode,rho in itertools.product(['graph','cc','mixed'],[.62,.64,.66]):
    found=allocate({'lists':lists},mode,rho,profiles);possible=[]
    for g,area in profiles.items():
        if mode=='graph' and g!=0 or mode=='cc' and g==0:continue
        for combo in itertools.product(*lists):
            valid=all(c['kind']=='dense' or (c['kind']=='graph' and mode!='cc') or (c['kind']=='cc' and mode!='graph' and g>0 and c['k']>=g) for c in combo)
            cost=(FIXED_TILES+sum(c['tiles'] for c in combo))*area
            if valid and cost<=rho*DENSE_TILES+1e-9:possible.append((sum(c['proxy'] for c in combo),cost,g))
    if not possible:assert found is None
    else:
        best=min(possible)
        assert abs(found['proxy']-best[0])<1e-12 and abs(found['area_adjusted_tiles']-best[1])<1e-9
    checks+=1
result={'passed':True,'exhaustive_cases':checks,'global_area_charged_on_fixed_work':True,'fine_choices_disallowed_on_coarse_architectures':True}
(ROOT/'validation/results/compiled_allocator_unit.json').write_text(json.dumps(result,indent=2));print(result)

"""Ensure infeasible circuit profiles cannot enter the mixed allocator."""
import json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation import run_direction_d as d

def main():
    test_root=(ROOT/'.cache/proposalc').resolve()
    original=d.ROOT
    with tempfile.TemporaryDirectory(prefix='profile_test_',dir=test_root) as directory:
        root=Path(directory).resolve();assert root.is_relative_to(test_root)
        base=root/'validation/results/shared_selection_hw'
        for family,cases in [('shared_selection_hw',[(1,1),(2,1),(2,4),(2,8),(2,16),(2,32)]),('predecode_control_hw',[(1,1),(2,1)])]:
            for alpha,k in cases:
                out=root/'validation/results'/family/f'a{alpha}_k{k}';out.mkdir(parents=True)
                area=(100 if alpha==1 else 110) if family=='shared_selection_hw' else (98 if alpha==1 else 104)
                row={'alpha':alpha,'k':k,'rows':32,'status':'completed','physical':{'cell_area_um2':area,
                     'worst_slack_ns':'-0.1' if alpha==2 and k==4 else '0.2','clock_period_ns':10,
                     'die_width_um':100,'die_height_um':3200}}
                (out/'record.json').write_text(json.dumps(row))
                (out/'openroad.log').write_text('pin capacitance (VIOLATED)\n' if alpha==2 and k==8 else '')
        try:
            d.ROOT=root;profiles=d.profiles()
            assert set(profiles)=={0,1,16,32} and profiles[0]==1. and profiles[1]==104/98
            assert profiles[16]==110/98
            (base/'a1_k1/openroad.log').write_text('pin slew (VIOLATED)\n')
            assert d.profiles()[1]==104/98  # The other valid direct control is still usable.
            (root/'validation/results/predecode_control_hw/a1_k1/openroad.log').write_text('pin slew (VIOLATED)\n')
            try:d.profiles()
            except AssertionError:pass
            else:raise AssertionError('Electrically invalid baseline accepted')
        finally:d.ROOT=original
    result={'passed':True,'negative_setup_excluded':True,'electrical_violation_excluded':True,'invalid_baseline_rejected':True,
            'strongest_direct_baseline_used':True,'predecoded_and_original_independent_choices_compared':True}
    (ROOT/'validation/results/direction_d_profile_unit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))

if __name__=='__main__':main()

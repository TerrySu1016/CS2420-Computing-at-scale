"""A failed route must never acquire an invented area or eligible status."""
import hashlib,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.hardware_cost_profiles import measured_profiles

class ReviewedRouteFailure(unittest.TestCase):
 def test_excluded_and_evidence_required(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory)
   for family,cases in [('shared_selection_hw',[(1,1),(2,1),(2,4),(2,8),(2,16),(2,32)]),('predecode_control_hw',[(1,1),(2,1)])]:
    for a,k in cases:
     out=root/'validation/results'/family/f'a{a}_k{k}';out.mkdir(parents=True)
     failed=family=='predecode_control_hw' and a==1
     r={'status':'physical_failed' if failed else 'completed','alpha':a,'k':k,'rows':32}
     if not failed:r['physical']={'clock_period_ns':10,'cell_area_um2':100 if a==1 else 105,'worst_slack_ns':1,'die_width_um':284,'die_height_um':2216}
     (out/'record.json').write_text(json.dumps(r));(out/'openroad.log').write_text('[ERROR GRT-0116]' if failed else '')
     if failed:
      review={'classification':'routing_infeasible_in_declared_flow','shape':[284,2216],
       'record_sha256':hashlib.sha256((out/'record.json').read_bytes()).hexdigest(),
       'log_sha256':hashlib.sha256((out/'openroad.log').read_bytes()).hexdigest()}
      review_path=out/'failure_review.json';review_path.write_text(json.dumps(review))
   p=measured_profiles(root)
   failed=next(r for r in p['all_measurements'] if 'failure' in r)
   self.assertFalse(failed['eligible']);self.assertIsNone(failed['area_um2']);self.assertIsNone(failed['slack_ns'])
   self.assertEqual(p['selected_implementations'][0]['family'],'original')
   self.assertEqual(p['area_ratios'][1],1.05)
   review['log_sha256']='invalid';review_path.write_text(json.dumps(review))
   with self.assertRaises(AssertionError):measured_profiles(root)

if __name__=='__main__':unittest.main()

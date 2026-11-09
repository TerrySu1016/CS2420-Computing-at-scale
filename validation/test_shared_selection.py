"""Independent small-matrix oracles for shared masks and anchored recovery."""
import itertools,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from ccpack.shared_selection import shared_mask,shared_ls
from ccpack.moderate import partial_pairs
from ccpack.core import pack
import numpy as np

class SharedTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(242061)
        self.score=torch.rand(7,8);self.pairs=[[0,3],[1,7],[2,5],[4,6]]
    def test_independent_endpoint(self):
        g,k,_=shared_mask(self.score,self.pairs,5,1)
        old,mask=partial_pairs(self.score,self.pairs,5)
        self.assertEqual(g,old);self.assertTrue(torch.equal(k,mask))
    def test_shared_optimum_by_enumeration(self):
        g,mask,order=shared_mask(self.score,self.pairs,4,4)
        for start in [0,4]:
            rows=order[start:start+4]
            value=(self.score[rows].square()*mask[rows]).sum().item()
            values=[]
            for choices in itertools.product([0,1],repeat=4):
                columns=[p[c] for p,c in zip(g,choices)]
                values.append(self.score[rows][:,columns].square().sum().item())
            self.assertAlmostEqual(value,max(values),places=5)
    def test_cluster_original_output_order(self):
        groups,mask,order=shared_mask(self.score,self.pairs,5,4,True)
        self.assertEqual(sorted(order.tolist()),list(range(7)))
        w=torch.randn(7,8)*mask
        packed,_=pack(w.numpy(),groups,allowed=mask.numpy())
        x=np.random.default_rng(7).normal(size=(8,3)).astype('float32')
        np.testing.assert_allclose(packed.matmul(x),w.numpy()@x,rtol=1e-5,atol=1e-6)
    def test_ls_against_direct_double_oracle(self):
        _,mask,order=shared_mask(self.score,self.pairs,5,4,True)
        x=torch.randn(20,8);h=x.T@x/20;w=torch.randn(7,8)
        actual,_=shared_ls(w,h,mask,order,4)
        expected=torch.zeros_like(w,dtype=torch.float64)
        a=h.double()+.01*h.double().diag().mean()*torch.eye(8,dtype=torch.float64)
        for i in range(7):
            keep=mask[i].nonzero().flatten()
            expected[i,keep]=torch.linalg.solve(a[keep][:,keep],(a@w[i].double())[keep])
        torch.testing.assert_close(actual.double(),expected,rtol=2e-5,atol=2e-6)
    def test_whole_matrix_endpoint(self):
        _,mask,_=shared_mask(self.score,self.pairs,4,128)
        self.assertTrue(torch.all(mask==mask[0]))

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(SharedTests))
    (ROOT/'validation/results/shared_selection_unit.json').write_text(json.dumps({'passed':result.wasSuccessful(),'tests':result.testsRun}))
    if not result.wasSuccessful():raise SystemExit(1)

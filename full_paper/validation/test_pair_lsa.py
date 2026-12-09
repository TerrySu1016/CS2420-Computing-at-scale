"""Independent scalar pair-score and literal generic-sort LSA reference."""
import itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np,torch
from scipy.optimize import linear_sum_assignment
from ccpack.pair_lsa import pair_scores,ria_pair_groups


def reference(score):
    n=score.shape[1]//2;order=torch.sort(score.sum(0))[1]
    index=torch.empty_like(order);index[0::2]=order[:n];index[1::2]=order[n:].flip(0)
    for selected in [0,1]:
        matrix=torch.zeros(n,n,dtype=score.dtype)
        for i in range(n):
            for j in range(n):
                operands=score[:,[index[2*i+1-selected],index[2*j+selected]]]
                # Independent generic sorting oracle, rather than torch.maximum.
                matrix[i,j]=torch.sort(operands,dim=1).values[:,1].sum()
        _,cols=linear_sum_assignment(matrix.numpy(),maximize=True)
        perm=torch.arange(2*n);perm[selected::2]=torch.tensor(cols)*2+selected
        index=index[perm]
    return index.reshape(-1,2).tolist()


def main():
    torch.set_num_threads(2);generator=torch.Generator().manual_seed(242067)
    cases=[]
    for dtype in [torch.float32,torch.float64]:
        for m,n in [(3,8),(19,32),(64,48)]:
            score=torch.rand((m,n),generator=generator,dtype=dtype)
            left,right=score[:,:n//2],score[:,n//2:]
            expected=np.array([[sum(max(float(left[r,i]),float(right[r,j])) for r in range(m)) for j in range(n//2)] for i in range(n//2)])
            actual=pair_scores(left,right,batch=3)
            np.testing.assert_allclose(actual.numpy(),expected,rtol=2e-6,atol=1e-6)
            pairs,diag=ria_pair_groups(score,batch=3,return_diagnostics=True)
            assert pairs==reference(score)
            assert sorted(x for pair in pairs for x in pair)==list(range(n))
            assert diag['rounds'][-1]['retained_score']>=diag['initial_retained_score']-1e-4
            cases.append({'dtype':str(dtype),'shape':[m,n],'scalar_score_oracle':True,'literal_sort_lsa_same_pairs':True})
    for score in [torch.ones((5,16)),torch.zeros((5,16))]:
        assert ria_pair_groups(score)==reference(score)
    result={'passed':True,'cases':cases,'constant_tie_cases':2,'scope':'Small CPU reference tests; FP32 tie behavior for arbitrary large matrices is not guaranteed.'}
    (ROOT/'validation/results/pair_lsa_unit.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({'passed':True,'random_cases':len(cases),'tie_cases':2}))

if __name__=='__main__':main()

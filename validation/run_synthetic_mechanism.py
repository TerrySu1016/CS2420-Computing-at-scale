"""Controlled linear reconstruction study; no claim about model architectures."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
from ccpack.core import compensate


def main():
    records=[]
    for seed in [0,1,2]:
        rng=np.random.default_rng(seed)
        k,m=8,16
        w=rng.normal(size=(m,2*k))
        z_train,e_train=rng.normal(size=(2,k,256))
        z_test,e_test=rng.normal(size=(2,k,4096))
        mask=np.zeros_like(w,dtype=bool);mask[:,:k]=True
        for correlation in [0.,.5,.9,.99]:
            x=np.vstack([z_train,correlation*z_train+np.sqrt(1-correlation**2)*e_train])
            h=x@x.T/x.shape[1]
            v=compensate(w,mask,h,eta=.01)
            for mode in ['same_distribution','correlation_sign_flip']:
                r=correlation if mode=='same_distribution' else -correlation
                xt=np.vstack([z_test,r*z_test+np.sqrt(1-r*r)*e_test])
                population=np.block([[np.eye(k),r*np.eye(k)],[r*np.eye(k),np.eye(k)]])
                delta=w-v
                population_loss=np.sum((delta@population)*delta)/m
                optimal_loss=(1-r*r)*np.sum(w[:,k:]**2)/m
                measured_loss=np.mean(((w-v)@xt)**2)
                naive_loss=np.mean(((w-w*mask)@xt)**2)
                output_energy=np.mean((w@xt)**2)
                if population_loss<optimal_loss-1e-8:raise AssertionError('Population lower bound violated')
                if abs(measured_loss-population_loss)>max(.07*population_loss,.005):
                    raise AssertionError('Held-out simulation disagrees with analytic expectation')
                records.append({'seed':seed,'training_correlation':correlation,'evaluation_correlation':r,
                    'condition':mode,'train_samples':256,'held_out_samples':4096,
                    'naive_nmse':naive_loss/output_energy,'compensated_nmse':measured_loss/output_energy,
                    'expected_population_mse_of_fitted_model':population_loss,
                    'measured_held_out_mse':measured_loss,'population_optimal_unregularized_mse':optimal_loss,
                    'calibration_nmse':np.mean(((w-v)@x)**2)/np.mean((w@x)**2)})
    result={'scope':'Synthetic shared-support linear operator; a controlled illustration, not real-model mechanism proof.',
        'design':'x_D = correlation*x_K + independent Gaussian noise; fix weights, support and random draws across correlation conditions.',
        'estimator':'anchored ridge LS, eta=.01, no gradient optimization; training and held-out draws disjoint',
        'records':records}
    (ROOT/'validation/results/synthetic_mechanism.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(7.5,4.7),layout='constrained')
    corr=[0.,.5,.9,.99]
    for key,condition,label,color in [('naive_nmse','same_distribution','Delete without compensation','#495C73'),
         ('compensated_nmse','same_distribution','LS: matched input distribution','#25847B'),
         ('compensated_nmse','correlation_sign_flip','LS: shifted correlation sign','#B65638')]:
        values=np.array([[r[key] for r in records if r['training_correlation']==c and r['condition']==condition] for c in corr])
        ax.plot(corr,values.mean(axis=1),'o-',label=label,color=color)
        ax.fill_between(corr,values.min(axis=1),values.max(axis=1),color=color,alpha=.13)
    ax.set_xlabel('Correlation between retained and deleted inputs during calibration')
    ax.set_ylabel('Held-out normalized reconstruction MSE')
    ax.set_title('Synthetic mechanism check: correlation enables recovery\nShading is the range over three seeds, not a confidence interval')
    ax.legend(fontsize=9);ax.grid(alpha=.2)
    folder=ROOT/'validation/figures';folder.mkdir(exist_ok=True)
    fig.savefig(folder/'synthetic_mechanism.png',dpi=180);fig.savefig(folder/'synthetic_mechanism.pdf')
    print('Completed',len(records),'synthetic held-out checks')
    for condition in ['same_distribution','correlation_sign_flip']:
        print(condition,[(c,round(np.mean([r['compensated_nmse'] for r in records if r['training_correlation']==c and r['condition']==condition]),5)) for c in corr])


if __name__=='__main__':main()

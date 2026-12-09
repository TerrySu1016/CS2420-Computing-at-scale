"""Post-hoc mechanism diagnostic on fixed endpoints, never model selection.

Compare parent, 32-sequence teacher fit and its exact 128-sequence counterpart.
Measure the same dense/student discrepancy on calibration and development text.
This can separate a calibration-only gain from a mismatch between hidden MSE
and language-model quality. Neither outcome proves a universal mechanism.
"""
import argparse, copy, gc, json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.run_opt import CACHE, digest_tensor
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_trajectory_recovery import restore_cc

LAUNCH = ROOT/'validation/trajectory_diagnostic_launch.json'
OUT = ROOT/'validation/results/trajectory_diagnostic.json'


def prepare():
    if LAUNCH.exists():
        raise RuntimeError('Preserve diagnostic launch')
    screen = json.loads((ROOT/'validation/trajectory_screen_launch.json').read_text())
    records = [json.loads(s) for p in ['trajectory_screen', 'trajectory_extension']
               for s in (ROOT/f'validation/results/{p}.jsonl').read_text().splitlines()]
    selected = {r['config']['method']: r for r in records if
                r['config']['method'] in ('teacher_block', 'teacher_dense_01')}
    assert len(selected) == 2 and all(r['status']=='completed' for r in selected.values())
    parent = screen['parents']['opt125:0:0.75']
    hold = json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    assets = [parent['endpoint_path'], *[r['endpoint_path'] for r in selected.values()],
              hold['token_path'], '.cache/proposalc/tokens/c4_seed0_n128_t2048.pt',
              '.cache/proposalc/opt-125m/pytorch_model.bin',
              '.cache/proposalc/opt-125m/config.json', 'validation/phase3_holdout.json']
    sources = [Path(__file__), ROOT/'validation/run_trajectory_recovery.py',
               ROOT/'validation/run_opt.py']
    LAUNCH.write_text(json.dumps({'created_utc':datetime.now(timezone.utc).isoformat(),
        'post_hoc_diagnostic':True, 'used_for_model_selection':False,
        'scope':'First 32 calibration sequences and all 64 existing C4 development documents',
        'parent':parent, 'updated':selected, 'holdout':hold,
        'source_sha256':snapshot(sources), 'asset_sha256':{p:digest(ROOT/p) for p in assets}},indent=2)+'\n')
    print('FROZEN', digest(LAUNCH))


@torch.no_grad()
def measure(teacher, student, tokens):
    dense_states, sparse_states = {}, {}
    def hook(storage, i):
        def save(module, args, output):
            storage[i] = output[0]
        return save
    handles = [block.register_forward_hook(hook(storage, i))
               for model,storage in [(teacher,dense_states),(student,sparse_states)]
               for i,block in enumerate(model.model.decoder.layers)]
    windows = []
    try:
        for ids in tokens:
            ids = ids[None].cuda()
            dense_states.clear(); sparse_states.clear()
            d = teacher(ids).logits
            s = student(ids).logits
            errors = [float((sparse_states[i].float()-dense_states[i].float()).square().sum()) for i in range(12)]
            energies = [float(dense_states[i].float().square().sum()) for i in range(12)]
            dn = sn = kl = 0.
            for start in range(0, ids.shape[1]-1, 128):
                stop = min(start+128, ids.shape[1]-1)
                dp = d[:,start:stop].float().log_softmax(-1)
                sp = s[:,start:stop].float().log_softmax(-1)
                labels = ids[:,start+1:stop+1,None]
                dn -= float(dp.gather(-1,labels).sum())
                sn -= float(sp.gather(-1,labels).sum())
                kl += float((dp.exp()*(dp-sp)).sum())
            n = ids.shape[1]-1
            windows.append({'block_squared_error':errors, 'block_teacher_energy':energies,
                            'dense_nll':dn/n, 'student_nll':sn/n, 'teacher_kl':kl/n, 'targets':n})
            del d,s,dp,sp,ids
    finally:
        for h in handles:
            h.remove()
    nn = sum(w['targets'] for w in windows)
    avg = lambda key: sum(w[key]*w['targets'] for w in windows)/nn
    nmse = [sum(w['block_squared_error'][i] for w in windows)/
            sum(w['block_teacher_energy'][i] for w in windows) for i in range(12)]
    return {'windows':windows, 'scored_tokens':nn, 'block_nmse':nmse,
            'dense_ppl':math.exp(avg('dense_nll')), 'student_ppl':math.exp(avg('student_nll')),
            'teacher_kl':avg('teacher_kl'), 'token_sha256':digest_tensor(tokens)}


def main():
    p = argparse.ArgumentParser(); p.add_argument('--prepare',action='store_true')
    if p.parse_args().prepare:
        prepare(); return
    if OUT.exists():
        raise RuntimeError('Preserve diagnostic output')
    launch = json.loads(LAUNCH.read_text())
    for name, sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():
        assert digest(ROOT/name) == sha, name
    torch.set_num_threads(4); torch.manual_seed(242095)
    torch.backends.cuda.matmul.allow_tf32=False; torch.backends.cudnn.allow_tf32=False
    cal = torch.load(CACHE/'tokens/c4_seed0_n128_t2048.pt',weights_only=True)[:32]
    dev = torch.load(ROOT/launch['holdout']['token_path'],weights_only=True)
    teacher = OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,
                  torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
    teacher.config.use_cache=False
    result = {'launch_sha256':digest(LAUNCH),'post_hoc_diagnostic':True,
              'used_for_model_selection':False,'endpoints':{}}
    for name in ['parent','teacher_block','teacher_dense_01']:
        student = copy.deepcopy(teacher)
        state = restore_cc(student,launch['parent'])
        if name != 'parent':
            r = launch['updated'][name]
            assert digest(ROOT/r['endpoint_path']) == r['endpoint_sha256']
            updates = torch.load(ROOT/r['endpoint_path'],map_location='cpu',weights_only=True)
            with torch.no_grad():
                for key,v in updates.items():
                    assert torch.equal(v['keep'],state[key]['keep'])
                    layer = student.model.decoder.layers[int(key.split('.')[0])].fc2
                    layer.weight.copy_(v['weights']); layer.bias.copy_(v['bias'])
            del updates
        result['endpoints'][name] = {k:measure(teacher,student,t) for k,t in [('calibration',cal),('development',dev)]}
        expected = (launch['parent'] if name=='parent' else launch['updated'][name])['development_c4']['ppl']
        observed = result['endpoints'][name]['development']['student_ppl']
        assert abs(math.log(observed/expected)) < 2e-6, (name,observed,expected)
        print('DIAGNOSTIC',name, observed, result['endpoints'][name]['development']['block_nmse'][-1],flush=True)
        del student,state; gc.collect(); torch.cuda.empty_cache()
    result['finished_utc']=datetime.now(timezone.utc).isoformat()
    OUT.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()

"""Frozen fixed-support recovery screen with paired dense/student trajectories."""
import argparse, copy, gc, json, math, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from ccpack.trajectory_ls import Moments, affine_target_ls
from validation.run_opt import CACHE, prepare_tokens, digest_tensor, evaluate
from validation.run_g2 import initial_inputs
from validation.prepare_phase3 import digest
from validation.run_compaction_followup import hardware


class Capture:
    """Capture the FFN residual before FC1, for both pre/post-norm OPT."""
    def __init__(self, block):
        self.values = {}
        residual_source = block.final_layer_norm if block.do_layer_norm_before else block.fc1
        self.handles = [
            residual_source.register_forward_pre_hook(self.residual),
            block.fc1.register_forward_pre_hook(self.fc1_input),
            block.fc2.register_forward_hook(self.fc2)]

    def residual(self, module, args):
        self.values['residual'] = args[0]

    def fc1_input(self, module, args):
        self.values['fc1_input'] = args[0]

    def fc2(self, module, args, output):
        self.values['x'], self.values['y'] = args[0], output

    def close(self):
        for handle in self.handles:
            handle.remove()


@torch.no_grad()
def restore_cc(student, parent):
    endpoint = ROOT/parent['endpoint_path']
    assert digest(endpoint) == parent['endpoint_sha256']
    state = torch.load(endpoint, map_location='cpu', weights_only=True)
    for key, item in state.items():
        assert item.get('rotated') is None
        i, name = key.split('.', 1)
        layer = student.model.decoder.layers[int(i)].get_submodule(name)
        assert torch.all(item['weights'][~item['keep']] == 0)
        layer.weight.copy_(item['weights'])
    return state


@torch.no_grad()
def recover(student, teacher, calibration, support, method):
    dense_inputs, attention_mask = initial_inputs(teacher, calibration)
    student_inputs = dense_inputs.clone()
    details, updates = [], {}
    for i, (tb, sb) in enumerate(zip(teacher.model.decoder.layers, student.model.decoder.layers)):
        key = f'{i}.fc2'
        keep = support[key]['keep'].cuda() if key in support else torch.ones_like(sb.fc2.weight, dtype=torch.bool)
        anchor = tb.fc2.weight.detach()
        moments = Moments(anchor.shape[1], anchor.shape[0], anchor.device)
        tc, sc = Capture(tb), Capture(sb)
        before_error = target_energy = 0.
        started = time.perf_counter()
        try:
            for j in range(len(calibration)):
                tout = tb(dense_inputs[j:j+1], attention_mask=attention_mask)[0]
                sout = sb(student_inputs[j:j+1], attention_mask=attention_mask)[0]
                before_error += float((sout.float()-tout.float()).square().sum())
                target_energy += float(tout.float().square().sum())
                if method in ('mean', 'dense_affine'):
                    x, target = tc.values['x'], tc.values['y']
                else:
                    x = sc.values['x']
                    if method == 'propagated_local':
                        target = torch.nn.functional.linear(x.float(), anchor.float(), tb.fc2.bias.float())
                    elif method == 'teacher_block':
                        target = (tc.values['y'].float()+tc.values['residual'].float()
                                  -sc.values['residual'].float())
                    else:
                        raise ValueError(method)
                moments.add(x, target)
                dense_inputs[j].copy_(tout[0])
        finally:
            tc.close(); sc.close()
        h, q, mx, my = moments.values()
        if method == 'mean':
            updated = sb.fc2.weight.detach().clone()
            bias = (tb.fc2.bias.float()+(anchor.float()-updated.float())@mx).to(updated.dtype)
            diagnostics = {'weight_fit': False}
        else:
            updated, bias, diagnostics = affine_target_ls(anchor, h, q, mx, my, keep)
            assert diagnostics['kkt_relative'] < 2e-4, diagnostics
        assert torch.all(updated[~keep] == 0)
        sb.fc2.weight.copy_(updated); sb.fc2.bias.copy_(bias)
        after_error = 0.
        for j in range(len(calibration)):
            out = sb(student_inputs[j:j+1], attention_mask=attention_mask)[0]
            after_error += float((out.float()-dense_inputs[j:j+1].float()).square().sum())
            student_inputs[j].copy_(out[0])
        torch.cuda.synchronize()
        row = {'block': i, 'pre_norm': bool(sb.do_layer_norm_before),
               'seconds': time.perf_counter()-started,
               'block_error_before': before_error, 'block_error_after': after_error,
               'target_energy': target_energy, 'calibration_positions': moments.count,
               'mask_sha256': digest_tensor(keep), 'weight_sha256': digest_tensor(updated),
               'bias_sha256': digest_tensor(bias), 'diagnostics': diagnostics}
        details.append(row)
        updates[key] = {'weights': updated.cpu(), 'bias': bias.cpu(), 'keep': keep.cpu()}
        print('TRAJECTORY', method, i, row['seconds'], before_error/target_energy,
              after_error/target_energy, flush=True)
        del moments, h, q, mx, my, tc, sc, updated, bias
    return details, updates


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--launch', required=True); p.add_argument('--index', type=int, required=True)
    args = p.parse_args()
    launch_path = ROOT/args.launch
    launch = json.loads(launch_path.read_text())
    config = launch['plans'][args.index]
    ledger = ROOT/launch['ledger']
    old = [json.loads(s) for s in ledger.read_text().splitlines()] if ledger.exists() else []
    if any(r['config'] == config and r['status'] == 'completed' for r in old):
        return
    for name, expected in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT/name) == expected, name
    torch.set_num_threads(4); torch.manual_seed(config['seed']); np.random.seed(config['seed'])
    torch.backends.cuda.matmul.allow_tf32 = False; torch.backends.cudnn.allow_tf32 = False
    folder = CACHE/('opt-125m' if config['model'] == 'opt125' else 'opt-350m')
    tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True, use_fast=False)
    _, calibration, info = prepare_tokens(tokenizer, config['seed'], 128, 2048)
    calibration = calibration[:config['calibration_sequences']]
    parent = launch['parents'][f"{config['model']}:{config['seed']}:{config['rho']}"]
    assert info['token_sha256'] == parent['calibration_sha256']
    wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
    hold = json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    c4 = torch.load(ROOT/hold['token_path'], weights_only=True)
    assert digest_tensor(c4) == hold['token_sha256']
    assert digest_tensor(wt) == parent['validation_sha256']
    assert digest_tensor(c4) == parent['c4_sha256']
    rec = {'config': config, 'started_utc': datetime.now(timezone.utc).isoformat(),
           'launch_sha256': digest(launch_path), 'source_sha256': launch['source_sha256'],
           'development_only': True, 'no_gradient_retraining': True,
           'calibration_sha256': digest_tensor(calibration), 'support_calibration_sha256': info['token_sha256'],
           'validation_sha256': digest_tensor(wt), 'development_c4_sha256': digest_tensor(c4),
           'parent_endpoint_sha256': parent['endpoint_sha256']}
    try:
        teacher = OPTForCausalLM.from_pretrained(folder, local_files_only=True,
                   torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
        teacher.config.use_cache = False
        student = copy.deepcopy(teacher)
        state = restore_cc(student, parent)
        torch.cuda.reset_peak_memory_stats(); start = time.perf_counter()
        rec['layers'], updates = recover(student, teacher, calibration, state, config['method'])
        rec['additional_recovery_seconds'] = time.perf_counter()-start
        rec['historical_support_seconds'] = parent['compression_seconds']
        outdir = CACHE/'trajectory_recovery'; outdir.mkdir(exist_ok=True)
        endpoint = outdir/(f"{config['model']}_{config['method']}_s{config['seed']}_"
                           f"r{config['rho']}_n{config['calibration_sequences']}.pt")
        if endpoint.exists():
            raise RuntimeError('Preserve existing endpoint; inspect incomplete attempt first')
        torch.save(updates, endpoint)
        rec['endpoint_path'] = str(endpoint.relative_to(ROOT)); rec['endpoint_sha256'] = digest(endpoint)
        rec['hardware'] = parent['hardware']
        rec['deployment'] = {'new_parameters': 0, 'new_inference_operators': 0,
                             'support_unchanged': True, 'existing_fc2_bias_updated': True}
        del teacher, state, updates; gc.collect(); torch.cuda.empty_cache()
        rec['validation'] = evaluate(student, wt, 2048)
        rec['development_c4'] = evaluate(student, c4.reshape(1, -1), 2048)
        rec['peak_MiB'] = torch.cuda.max_memory_allocated()/2**20
        rec['status'] = 'completed'
        print('RESULT', config, rec['validation']['ppl'], rec['development_c4']['ppl'],
              rec['additional_recovery_seconds'], flush=True)
    except Exception as exc:
        rec.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    finally:
        rec['finished_utc'] = datetime.now(timezone.utc).isoformat()
        with ledger.open('a') as f:
            f.write(json.dumps(rec)+'\n')
    if rec['status'] != 'completed':
        raise RuntimeError('Failed attempt retained')


if __name__ == '__main__':
    main()

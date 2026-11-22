"""Bounded dense runtime diagnostic. Never counted as compressed-model evidence."""
import argparse
import gc
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from validation.cluster_scale.grouping_pilot import atomic_json
from validation.cluster_scale.pilot import evaluate, tokens_for_run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise RuntimeError('Never overwrite a numerical diagnostic')
    model_info = json.loads((ROOT/'validation/cluster_scale/model_catalog.json').read_text())[5]
    load = dict(revision=model_info['revision'], local_files_only=True)
    tokenizer = AutoTokenizer.from_pretrained(model_info['model_id'], **load)
    _, evaluation, identities = tokens_for_run(tokenizer, args.data_dir, 11, 128, 2048)
    result = dict(research_result=False, purpose='dense numerical diagnosis only', model=model_info,
        data=identities, windows_per_dataset=4, results={})
    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    for dtype in (torch.float16, torch.bfloat16):
        model = AutoModelForCausalLM.from_pretrained(model_info['model_id'],
            torch_dtype=dtype, attn_implementation='eager', **load).eval().cuda()
        model.requires_grad_(False)
        entry = {'first_nonfinite_module': None, 'finite': False}
        handles = []
        def monitor(name):
            def hook(module, inputs, value):
                if entry['first_nonfinite_module'] is not None:
                    return
                tensors = (value,) if torch.is_tensor(value) else value if isinstance(value, tuple) else ()
                if any(torch.is_tensor(t) and not torch.isfinite(t).all() for t in tensors):
                    entry['first_nonfinite_module'] = name
            return hook
        for name, module in model.named_modules():
            if isinstance(module, torch.nn.Linear) or type(module).__name__ in ('Qwen2Attention', 'Qwen2MLP'):
                handles.append(module.register_forward_hook(monitor(name)))
        try:
            entry['evaluation'] = {d:evaluate(model, tokens, 4) for d,tokens in evaluation.items()}
            entry['finite'] = entry['first_nonfinite_module'] is None
        except FloatingPointError as error:
            entry['error'] = repr(error)
        finally:
            for handle in handles:
                handle.remove()
        result['results'][str(dtype)] = entry
        atomic_json(output, result)
        print(str(dtype), json.dumps(entry), flush=True)
        del model
        gc.collect()
        torch.cuda.empty_cache()
    if not result['results']['torch.bfloat16']['finite']:
        raise RuntimeError('BF16 dense diagnostic failed; no compression is permitted')


if __name__ == '__main__':
    main()

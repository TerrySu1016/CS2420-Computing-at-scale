"""Audit completed result identities, checkpoints and encoded constraints."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
from ccpack.collision_codes import DIRECTIONS
from validation.routing_graph.run_all_linear import METHODS, NAMES
from validation.routing_graph.run_screen import HERE, digest, dump


def main():
    torch.set_num_threads(4)
    records = {name: json.loads((HERE / name).read_text()) for name in
               ('result.json', 'codes_result.json', 'budget_result.json',
                'whole_completed.json', 'all_linear_completed.json')}
    expected = {(i, name) for i in range(12) for name in NAMES}
    all_linear = records['all_linear_completed.json']
    assert all(r['status'] == 'completed' for r in records.values())
    assert set(all_linear['methods']) == {'dense', *METHODS}
    file_hashes = {}
    for r in records.values():
        def walk(value):
            if isinstance(value, dict):
                if 'endpoint' in value and 'endpoint_sha256' in value:
                    path, sha = value['endpoint'], value['endpoint_sha256']
                    if path in file_hashes:
                        assert file_hashes[path] == sha
                    file_hashes[path] = sha
                for v in value.values():
                    walk(v)
            elif isinstance(value, list):
                for v in value:
                    walk(v)
        walk(r)
    for path, sha in file_hashes.items():
        assert digest(ROOT / path) == sha, path
    counts = {}
    for method in METHODS:
        layers = all_linear['methods'][method]['layers']
        assert len(layers) == 72 and {(x['block'], x['name']) for x in layers} == expected
        zero_selected = 0
        for layer in layers:
            ep = torch.load(ROOT / layer['endpoint'], map_location='cpu', weights_only=True)
            w = ep['weight']
            assert w.dtype == torch.float16 and torch.isfinite(w).all()
            if method == 'sum_difference_four':
                pair, code, coefficients = ep['pairs'], ep['codes'], ep['coefficients']
                assert torch.equal(pair.flatten().sort().values, torch.arange(w.shape[1]))
                assert code.shape == coefficients.shape == (len(w), w.shape[1] // 2)
                assert code.min() >= 0 and code.max() < 4
                expanded = coefficients[..., None] * torch.tensor(DIRECTIONS, dtype=w.dtype)[code]
                assert torch.equal(w[:, pair.flatten()].reshape_as(expanded), expanded)
            elif 'keep' in ep:
                keep = ep['keep']
                assert keep.shape == w.shape and torch.all(w[~keep] == 0)
                assert torch.all(keep.sum(1) == w.shape[1] // 2)
                if method.startswith('sparsegpt'):
                    assert torch.all(keep.reshape(len(w), -1, 4).sum(-1) == 2)
                else:
                    assert torch.all(keep.reshape(len(w), -1, 8).sum(-1) == 4)
                zero_selected += int(((w == 0) & keep).sum())
            else:
                # Three FC2 controls reused a weight-only copy. Retrieve the
                # original recorded support; never infer it from numerical zeros.
                assert method == 'partition' and layer['name'] == 'fc2' and layer['block'] in (0, 5, 11)
                parent = next(x for x in records['result.json']['records']
                              if x['model'] == 'opt-125m' and x['block'] == layer['block'])
                original = torch.load(ROOT / parent['endpoint'], map_location='cpu', weights_only=True)['fits']['partition']
                assert torch.equal(w, original['weight'])
                assert torch.all(w[~original['keep']] == 0)
        counts[method] = {'layers': len(layers), 'numerically_zero_selected_slots': zero_selected}
    result = {'passed': True, 'verified_endpoint_files': len(file_hashes),
              'all_linear_constraints': counts,
              'result_sha256': {name: digest(HERE / name) for name in records},
              'scope': 'Recorded file identities and encoded supports; not fresh model reruns or physical validation'}
    dump(HERE / 'artifact_audit.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

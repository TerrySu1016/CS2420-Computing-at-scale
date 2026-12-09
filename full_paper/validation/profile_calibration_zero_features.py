"""Exploratory calibration-only inactivity audit; not an architecture comparison."""
import gc
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_phase3 import load_cache
from validation.run_opt350 import DEST, layer_moments


def main():
    torch.set_num_threads(4)
    points = []
    for model in ['opt125', 'opt350']:
        for seed in [0, 1, 2]:
            if model == 'opt125':
                path = ROOT / f'.cache/proposalc/phase3/cache_seed{seed}.json'
                meta, moments = load_cache(seed)
                layers = [{'block': i, 'width': 3072,
                           'zero_indices': torch.where(moments[f'{i}.fc2'].diag() == 0)[0].tolist()}
                          for i in range(12)]
                del moments
            else:
                path = DEST / f'seed{seed}/manifest.json'
                meta = json.loads(path.read_text())
                layers = []
                for i in range(24):
                    moments = layer_moments(meta, i)
                    layers.append({'block': i, 'width': 4096,
                                   'zero_indices': torch.where(moments['fc2'].diag() == 0)[0].tolist()})
                del moments
            for layer in layers:
                layer['zero_count'] = len(layer['zero_indices'])
            points.append({'model': model, 'seed': seed, 'layers': layers,
                           'calibration_sha256': meta['calibration_sha256'],
                           'moment_manifest': str(path.relative_to(ROOT)), 'moment_manifest_sha256': digest(path)})
            gc.collect()
            print(model, seed, 'zero calibration features:', sum(l['zero_count'] for l in layers), flush=True)
    intersections = []
    for model, depth in [('opt125', 12), ('opt350', 24)]:
        for i in range(depth):
            sets = [set(next(p for p in points if p['model'] == model and p['seed'] == s)['layers'][i]['zero_indices'])
                    for s in [0, 1, 2]]
            intersections.append({'model': model, 'block': i, 'seed_counts': list(map(len, sets)),
                                  'intersection_count': len(set.intersection(*sets)),
                                  'union_count': len(set.union(*sets))})
    result = {'complete': True, 'exploratory': True, 'new_model_evaluations': 0,
              'definition': 'Exactly zero diagonal of the pristine-dense FP32 FC2 input second moment over 128 calibration sequences. OPT activation is pointwise ReLU.',
              'limits': 'Observed calibration inactivity, not inactivity on all future inputs or proof that model size/Transformer architecture causes redundancy.',
              'points': points, 'cross_seed': intersections, 'source_sha256': snapshot([Path(__file__)])}
    (ROOT / 'validation/results/calibration_zero_profile.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    lines = ['# Exploratory calibration inactivity profile', '',
             'This descriptive audit was motivated by the different dead-producer counts after compaction. '
             'It does not change a grouping, allocation, quality threshold or pipeline. Exactly zero FC2 input '
             'second-moment diagonal means that feature was zero in the recorded pristine-dense calibration '
             'activations. It does not establish inactivity on future inputs. Both checkpoints use pointwise '
             'ReLU, but differ in normalization, width, depth and embedding projections; this is not a size-only '
             'or Transformer-versus-CNN causal comparison.', '',
             '| Model | Block index (0-based) | Calibration-zero features, seeds 0 / 1 / 2 | Common to all seeds |',
             '|---|---:|---|---:|']
    for p in intersections:
        lines.append(f"| {p['model']} | {p['block']} | " + ' / '.join(map(str, p['seed_counts'])) +
                     f" | {p['intersection_count']} |")
    lines += ['', 'The mixed allocator uses measured calibration teacher-KL sensitivity, not this count. '
              'A concentration of inactive calibration features in a graph-selected block is a descriptive '
              'explanation to investigate; it is not an isolated causal ablation. After a selected FC2 mask '
              'makes an entire weight column zero, deleting its FC1 producer is algebraically valid for '
              'all inputs, independently of whether the original feature could have activated elsewhere.', '',
              '[Per-feature sets and source hashes](./results/calibration_zero_profile.json) · '
              '[Main follow-up protocol](./FOLLOWUP_COMPACTION_PROTOCOL.md)']
    (ROOT / 'validation/CALIBRATION_ZERO_PROFILE.md').write_text('\n'.join(lines) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()

"""Replay both frozen decisions, audit saved tensors, and report every strategy."""
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
from ccpack.collision_codes import DIRECTIONS
from ccpack.shared_shift_codes import basis
from validation.routing_graph.run_residual_routes import decide as residual_decide
from validation.routing_graph.run_shared_shift import decide as shift_decide
from validation.routing_graph.run_screen import HERE, digest, dump, now


def audit(prefix, decision):
    launch_path, result_path = HERE/f'{prefix}_launch.json', HERE/f'{prefix}_result.json'
    launch, result = json.loads(launch_path.read_text()), json.loads(result_path.read_text())
    assert result['status'] == 'completed' and result['launch_sha256'] == digest(launch_path)
    assert decision(result['records'], launch['gate']) == result['decision']
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT/relative) == sha, relative
    entries = []
    for record in result['records']:
        for fit in record['fits']:
            stats = fit['rounded_forward']
            assert stats['input_rows'] == 8*2048
            assert math.isclose(stats['nmse'], stats['error']/stats['energy'], rel_tol=1e-12)
            if 'endpoint' not in fit:
                continue
            path = ROOT/fit['endpoint']
            assert digest(path) == fit['endpoint_sha256']
            item = torch.load(path, map_location='cpu', weights_only=True)
            w, coefficients, pairs, codes = [item[k] for k in ('weight', 'coefficients', 'pairs', 'codes')]
            rows, n = w.shape
            assert coefficients.shape == (rows, n//2) and codes.shape == coefficients.shape
            assert torch.equal(pairs.reshape(-1, 8).sort(-1).values, torch.arange(n).reshape(-1, 8))
            assert codes.min() >= 0 and codes.max() <= 3
            if 'exponents' in item:
                exponents = item['exponents']
                assert exponents.shape == (n//2,) and torch.isin(exponents, torch.tensor([-2,-1,0,1,2])).all()
                directions, _ = basis(exponents, dtype=w.dtype)
                d = directions[torch.arange(n//2)[None], codes]
            else:
                d = torch.tensor(DIRECTIONS, dtype=w.dtype)[codes]
            replay = (coefficients[..., None]*d).reshape(rows, n)
            assert torch.equal(w[:, pairs.flatten()], replay) and torch.isfinite(w).all()
            entries.append({'model': record['model'], 'block': record['block'], 'method': fit['method'],
                'endpoint': str(path), 'sha256': fit['endpoint_sha256'], 'bytes': path.stat().st_size,
                'encoded_weight_exact': True, 'eight_input_locality': True})
    return launch, result, {'launch_sha256': digest(launch_path), 'result_sha256': digest(result_path),
        'decision_replay_exact': True, 'frozen_dependencies_verified': True, 'endpoints': entries}


def main():
    torch.set_num_threads(4)
    _, residual, ar = audit('residual_routes', residual_decide)
    _, shift, ash = audit('shared_shift', shift_decide)
    summary = {'created_utc': now(), 'screens': {'residual_routes': ar, 'shared_shift': ash},
        'endpoint_count': len(ar['endpoints'])+len(ash['endpoints']),
        'endpoint_bytes': sum(e['bytes'] for a in (ar, ash) for e in a['endpoints']),
        'new_ppl_evaluations': 0, 'new_cloud_jobs': 0, 'rows': []}
    table = []
    for prefix, result, methods, controls in (
        ('residual', residual, ('directions','routes','joint'), ('base','local_conditional')),
        ('shift', shift, ('rms','fixed','joint'), ('base','residual','rms'))):
        for method in methods:
            row = {'screen': prefix, 'method': method, 'models': {}}
            for model in ('opt-125m','opt-350m'):
                original, strong = [], []
                for record in result['records']:
                    if record['model'] != model:
                        continue
                    f = {x['method']: x for x in record['fits']}
                    loss = f[method]['rounded_forward']['nmse']
                    original.append(loss/f['base']['rounded_forward']['nmse'])
                    strong.append(loss/min(f[c]['rounded_forward']['nmse'] for c in controls))
                row['models'][model] = {
                    'ratio_to_original': math.exp(sum(map(math.log, original))/len(original)),
                    'ratio_to_strongest_control': math.exp(sum(map(math.log, strong))/len(strong))}
            if method == 'rms':
                eligible = 'Control'
            else:
                eligible = str(result['decision']['methods'][method]['eligible'])
            row['eligible'] = eligible
            summary['rows'].append(row)
            a, b = row['models']['opt-125m'], row['models']['opt-350m']
            table.append(f"| {prefix} / {method} | {100*(1-a['ratio_to_original']):+.3f}% | "
                f"{100*(1-b['ratio_to_original']):+.3f}% | {100*(1-a['ratio_to_strongest_control']):+.3f}% | "
                f"{100*(1-b['ratio_to_strongest_control']):+.3f}% | {eligible} |")
    accepted = sum(f['detail']['accepted_route_changes'] for r in residual['records'] for f in r['fits'] if 'detail' in f)
    summary['accepted_residual_pairing_changes'] = accepted
    summary['selected_methods'] = {'residual': residual['decision']['selected_method'], 'shift': shift['decision']['selected_method']}
    if any(summary['selected_methods'].values()):
        raise RuntimeError('An eligible method requires a separate promotion report; do not emit a failure conclusion')
    dump(HERE/'strategy_screens_audit.json', summary)
    report = f'''# Fixed cost routing and shared shift algorithm experiments

Six strategies produced 36 new layer endpoints across OPT-125M and OPT-350M.
Full-residual direction updates consistently improve the existing four-direction
representation, but no candidate passes the prespecified 10% improvement gate
on both models. These completed development screens do not establish a new
publishable algorithm or a whole-model PPL improvement. No A100 jobs were
started for this wave.

## Complete effect sizes

Positive numbers below mean a reduction in rounded-forward reconstruction NMSE.
These are geometric means over three FC2 probes per model, not changes in
accuracy or PPL. Strongest-control ratios use the best declared control at each
probe; the original-control columns expose the absolute incremental benefit.

| Strategy | 125M vs original | 350M vs original | 125M vs strongest control | 350M vs strongest control | Pass |
|---|---:|---:|---:|---:|---|
{chr(10).join(table)}

For residual routing, controls are the saved original and prior local-conditional
endpoints. For shared shifts, controls also include the newly measured residual
direction update and the RMS scaling heuristic. The RMS row is a control, not a
candidate promotion claim. Both gates additionally require all six probes and
no probe more than 2% worse; neither gate was relaxed after seeing outcomes.

## What the algorithm experiments show

The old scorer estimates the damage from each pair in isolation. The new
residual search minimizes an anchored reconstruction objective while other
macros remain compressed. It computes the exact conditional eight-input target,
proposes discrete choices, and accepts only a lower calibration objective.
Two finite sweeps are followed by a constrained fit. The direction-only version
uses exactly the old inference representation and improves every tested probe.

All residual search modes together accepted **{accepted} shared pairing changes**.
The joint mode has the same measured outcomes as direction-only search. Its
extra routing search cannot be presented as a successful algorithm component.
The low accepted-route count is compatible with a local-search barrier, but
does not prove that explanation or that better global groupings do not exist.

The shared-shift branch selects one exponent per input pair across all output
rows, and jointly chooses within-eight pairings. Coefficient and row-selector
counts stay fixed. It adds three metadata bits per pair and four shared FP16
scaling units per eight inputs. Scaling, underflow handling and routing cost
are not free, and no circuit-area measurement supports this new format.
Actual scaling and pre-add FP16 rounding are included in its primary score.

## Scope and validation

All strategies use cached calibration seed 0; all six old development FC2
probes and the same eight previously used documents are retained. Selection
uses calibration covariances only. Reusing development probes is not independent
confirmation, and there are only three layers per model. No recovery training,
language-model gradient steps, new PPL tests, or downstream-task evaluations
were performed in this wave. A positive local effect is not a paper main result.

Nine focused tests passed: five residual-target/format/gate tests and four
shared-slope/primal/rounding/gate tests. The independent primal checks account
for cross-macro covariance. Existing controls' rounded outputs were replayed
against their saved values before decisions. The [artifact audit](strategy_screens_audit.json)
verifies all {summary['endpoint_count']} new payload hashes, exact encoded weight
reconstruction, eight-input locality, all frozen source/asset dependencies,
and both complete decision replays. Payloads occupy {summary['endpoint_bytes']:,}
bytes in the local C-drive cache; they are not cloud-backed by this audit.

Local GPU: {residual['gpu']}. Measured screen runtimes were
{residual['seconds']:.1f} seconds for residual routing and {shift['seconds']:.1f}
seconds for shared shifts, excluding pre-run dependency hashing. These include
construction and local evaluation, not inference benchmarks. GCP inventory
was inspected with all four existing workers stopped; this wave started none.

## Novelty boundary and decision

[GPTVQ](https://arxiv.org/html/2402.15319v2) already uses curvature and error
propagation. [AQLM](https://proceedings.mlr.press/v235/egiazarian24a.html)
already uses activation-aware code assignment. [LLM-Barber](https://yupengsu.github.io/LLM-Barber/)
already uses errors after pruning to rebuild masks. These precedents rule out
claiming that residual feedback or discrete reassignment alone is new.
The professor's group's [ICS 2019 work](https://www.eecs.harvard.edu/~htk/publication/2019-ics-mcdanel-zhang-kung-dong.pdf)
also combines powers-of-two arithmetic with CC. Shared input slopes differ
from quantizing weights, but this difference alone is not a novelty proof.

The hoped-for distinct contribution was a useful residual-conditioned shared
route change under the same physical format. That component produced no
accepted changes here. Keep direction recoding as an improved research control;
do not promote it as the desired new routing algorithm. Stop these two tested
families at their frozen gates. This conclusion is about these implementations
and settings, not a proof that one-shot CC for Transformers is a dead end.

## Reproduction

- [Residual protocol](RESIDUAL_ROUTES_PROTOCOL.md), [launch](residual_routes_launch.json), [all raw results](residual_routes_result.json).
- [Shared-shift protocol](SHARED_SHIFT_PROTOCOL.md), [launch](shared_shift_launch.json), [all raw results](shared_shift_result.json).
- Runners: [residual routing](run_residual_routes.py), [shared shifts](run_shared_shift.py).
- CPU audit/report replay: `python validation/routing_graph/summarize_strategy_screens.py`.
- The runners refuse to overwrite sealed launches or endpoints. Use a new
  protocol/run identity for any future extension; retain these failures.
'''
    (HERE/'STRATEGY_SCREEN_REPORT.md').write_text(report, encoding='utf-8')
    print(json.dumps({'endpoint_count': summary['endpoint_count'], 'endpoint_bytes': summary['endpoint_bytes'],
                      'selected_methods': summary['selected_methods'], 'rows': summary['rows']}, indent=2))


if __name__ == '__main__':
    main()

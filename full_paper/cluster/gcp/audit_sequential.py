"""Check completed raw evidence, selection gates and cloud object inventories."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--directory', required=True)
    parser.add_argument('--inventory-directory', required=True)
    parser.add_argument('--families', nargs='+', choices=('opt', 'qwen'), default=['opt', 'qwen'])
    args = parser.parse_args()
    root = Path(args.directory)
    deployment = root/'deployment_source.json'
    source_sha = hashlib.sha256(deployment.read_bytes()).hexdigest()
    data = json.loads((root/'data-manifest.json').read_text())
    data_sha = hashlib.sha256((root/'data-manifest.json').read_bytes()).hexdigest()
    audit = {'checked_utc': datetime.now(timezone.utc).isoformat(), 'families': [],
             'endpoints': [], 'endpoint_payload_sha256_independently_verified': False,
             'scope': 'Raw JSON identities, paired statistics, data/source consistency, endpoint object presence; endpoint payloads were not downloaded'}
    for family in args.families:
        path = root/f'{family}-pilot.json'
        raw = path.read_bytes()
        record = json.loads(raw)
        assert record['status'] == 'completed'
        assert record['source_manifest_sha256'] == source_sha
        assert record['data']['manifest_sha256'] == data_sha
        assert record['data']['reserved_c4_evaluated'] is False
        assert record['gradient_updates'] == 0
        index = 0 if family == 'opt' else 4
        assert record['data']['model_tokens'] == data['models'][str(index)]
        listing = json.loads((Path(args.inventory_directory)/f'{family}-inventory.json').read_text(encoding='utf-8-sig'))
        objects = {r['metadata']['name']: r['metadata'] for r in listing if r['type'] == 'cloud_object'}
        prefix = f'runs/cc-sequential-20261122a-{family}/output/research/pilot/'
        metadata = objects[prefix+'result.json']
        assert metadata['md5Hash'] == base64.b64encode(hashlib.md5(raw).digest()).decode()
        methods = record['methods']
        expected = set()
        size = 72 if family == 'opt' else 168
        for method, item in methods.items():
            assert item['status'] == 'completed'
            assert len(item['layers']) == (0 if method == 'dense' else size)
            assert len({(r['block'], r['name']) for r in item['layers']}) == len(item['layers'])
            for layer in item['layers']:
                if method != 'int8_rtn':
                    assert layer['input_tokens'] == 128*2048
                    assert len(layer['calibration_h_sha256']) == 64
                name = prefix+layer['endpoint']
                assert name not in expected
                expected.add(name)
                obj = objects[name]
                assert int(obj['size']) > 0 and obj['crc32c'] and obj['md5Hash']
                audit['endpoints'].append({'name': name, 'bytes': int(obj['size']),
                    'generation': obj['generation'], 'gcs_md5': obj['md5Hash'],
                    'expected_sha256_from_raw_record': layer['endpoint_sha256']})
            for dataset, ev in item['evaluation'].items():
                count = 16 if dataset == 'ptb_validation' else 32
                losses = ev['window_nll']
                assert len(losses) == count and all(math.isfinite(v) for v in losses)
                assert ev['scored_tokens'] == count*2047
                mean = sum(losses)/count
                assert math.isclose(mean, ev['nll_nats'], rel_tol=1e-12)
                assert math.isclose(math.exp(mean), ev['ppl'], rel_tol=1e-12)
        assert expected == {name for name in objects if name.startswith(prefix) and name.endswith('.pt')}
        decisions, scores = [], {}
        for candidate in ('learned_forward', 'learned_reverse'):
            gates, gains = [], []
            for dataset in ('wikitext_validation', 'c4_development', 'ptb_validation'):
                loss = {m: r['evaluation'][dataset]['nll_nats'] for m, r in methods.items()}
                control = min(('static_codes', 'fixed_forward', 'fixed_reverse'), key=loss.get)
                gain = loss[control]-loss[candidate]
                excess = loss[control]-loss['dense']
                gate = (gain >= -.01 if dataset == 'ptb_validation' else
                    gain >= .03 and excess > 0 and gain/excess >= .1 and math.exp(loss[candidate]-loss['dense']) <= 1.2)
                row = next(r for r in record['decision']['rows'] if r['candidate'] == candidate and r['dataset'] == dataset)
                assert row['gate_passed'] == gate
                assert math.isclose(row['nll_gain'], gain, abs_tol=1e-12)
                gates.append(gate)
                if dataset != 'ptb_validation':
                    gains.append(gain)
            decisions.append({'candidate': candidate, 'passed': all(gates)})
            if all(gates):
                scores[candidate] = min(gains)
        selected = max(scores, key=scores.get) if scores else None
        assert record['decision']['selected'] == selected
        assert record['decision']['eligible'] == (selected is not None)
        audit['families'].append({'family': family, 'raw_sha256': hashlib.sha256(raw).hexdigest(),
            'raw_gcs_generation': metadata['generation'], 'endpoint_count': len(expected),
            'independent_gate_replay': decisions, 'selected': selected})
    audit.update(passed=True, endpoint_count=len(audit['endpoints']),
                 endpoint_bytes=sum(r['bytes'] for r in audit['endpoints']))
    name = 'evidence_audit.json' if len(args.families) == 2 else args.families[0]+'-evidence-audit.json'
    (root/name).write_text(json.dumps(audit, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in audit.items() if k != 'endpoints'}))


if __name__ == '__main__':
    main()

"""Exercise the final CPU mapping check on three existing development artifacts."""
import os
os.environ['OMP_NUM_THREADS'] = '4'
os.environ['MKL_NUM_THREADS'] = '4'
os.environ['OPENBLAS_NUM_THREADS'] = '4'
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from validation.main_endpoint_cost import packed_mapping_check
from validation.prepare_phase3 import digest


def main():
    destination = ROOT / 'validation/results/main_mapping_development_audit.json'
    if destination.exists():
        raise RuntimeError('Preserve mapping audit')
    source = ROOT / 'validation/results/cheap_finalist_builds.jsonl'
    rows = [json.loads(x) for x in source.read_text().splitlines()]
    assert len(rows) == 3 and all(r['status'] == 'completed' for r in rows)
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'source_records_sha256': {str(source.relative_to(ROOT)): digest(source)},
              'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__),
                  ROOT / 'validation/main_endpoint_cost.py', ROOT / 'hardware/weight_stationary_schedule.py']},
              'new_quality_evaluations': 0, 'confirmation_opened': False, 'endpoints': []}
    def save():
        destination.write_text(json.dumps(record, indent=2) + '\n')
    save()
    try:
        torch.set_num_threads(4)
        for row in rows:
            path = ROOT / row['endpoint_path']
            assert digest(path) == row['endpoint_sha256']
            saved = torch.load(path, map_location='cpu', weights_only=True)
            checks = {}
            for key, item in saved.items():
                checks[key] = packed_mapping_check(item['weights'].float().numpy(), item['keep'].numpy(), item['groups'])
            record['endpoints'].append({'config': row['config'], 'endpoint_sha256': row['endpoint_sha256'], 'checks': checks})
            save()
            print('DEVELOPMENT MAPPING AUDITED', row['config'], len(checks), flush=True)
        record['status'] = 'passed'
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    save()
    if record['status'] != 'passed':
        raise RuntimeError('Mapping-check failure preserved')


if __name__ == '__main__':
    main()

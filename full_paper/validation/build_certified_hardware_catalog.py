"""Seal all ten completed circuits after physical and final-netlist checks."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.hardware_catalog_runtime import verify_catalog


def main():
    destination = ROOT / 'validation/results/certified_hardware_catalog.json'
    if destination.exists():
        raise RuntimeError('Preserve certified implementation catalog')
    source = ROOT / 'validation/results/implementation_frontier_summary.json'
    data = json.loads(source.read_text())
    assert data['status'] == 'audited' and len(data['designs']) == 10
    sources = {str(source.relative_to(ROOT)): digest(source), **data['source_records_sha256']}
    designs = []
    for item in data['designs']:
        label = item['id'].removeprefix('one_hop_')
        path = ROOT / 'validation/results/final_netlist_certificate_v2' / label / 'record.json'
        certificate = json.loads(path.read_text())
        assert certificate['status'] == 'completed'
        sources[str(path.relative_to(ROOT))] = digest(path)
        certified = certificate['certificate']['certified']
        designs.append({**item, 'connectivity_certified': certified, 'eligible': item['eligible'] and certified})
    catalog = {'status': 'audited', 'designs': designs, 'source_records_sha256': sources,
               'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__),
                   ROOT / 'validation/hardware_catalog_runtime.py', ROOT / 'validation/prepare_phase3.py']},
               'physical_geometry': [8, 4], 'clock_period_ns': 10.,
               'whole_chip_acceleration_measured': False,
               'scope': 'Connected macro area/timing and ideal-zero-delay connectivity; no whole-array or memory signoff.'}
    checks = verify_catalog(ROOT, catalog)
    assert len(checks) == 10
    catalog['runtime_verification'] = checks
    destination.write_text(json.dumps(catalog, indent=2) + '\n')
    print('CERTIFIED HARDWARE CATALOG', len(designs), sum(d['eligible'] for d in designs), flush=True)


if __name__ == '__main__':
    main()

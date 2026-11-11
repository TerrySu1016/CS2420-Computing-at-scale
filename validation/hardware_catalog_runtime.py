"""Verify physical catalog entries against their final deployment netlists."""
import json
from validation.prepare_phase3 import digest


def verify_catalog(root, catalog):
    assert catalog['status'] == 'audited'
    for key in ['source_sha256', 'source_records_sha256']:
        for name, sha in catalog[key].items():
            assert digest(root / name) == sha, name
    checked = []
    for item in catalog['designs']:
        parent_path = root / item['parent'] / 'record.json'
        final_path = root / item['final'] / 'record.json'
        parent = json.loads(parent_path.read_text())
        final = json.loads(final_path.read_text())
        assert parent['status'] == final['status'] == 'completed'
        for name, sha in {**parent['source_sha256'], **final['source_sha256']}.items():
            assert digest(root / name) == sha, name
        assert final['parent_record_sha256'] == digest(parent_path)
        assert parent['rtl_simulation'] == parent['mapped_simulation'] == 'passed'
        assert parent['physical']['die_side_um'] == 796
        assert digest(root / item['final'] / 'physical.v') == final['physical_netlist_sha256']
        physical = final['physical']
        assert physical['clock_period_ns'] == 10.
        assert item['final_area_um2'] == physical['cell_area_um2']
        assert item['setup_slack_ns'] == physical['setup_slack_ns']
        assert item['hold_slack_ns'] == physical['hold_slack_ns']
        label = item['id'].removeprefix('one_hop_')
        certificate_path = root / 'validation/results/final_netlist_certificate_v2' / label / 'record.json'
        certificate = json.loads(certificate_path.read_text())
        assert certificate['status'] == 'completed'
        assert certificate['parent_record_sha256'] == digest(parent_path)
        assert certificate['final_record_sha256'] == digest(final_path)
        assert certificate['final_netlist_sha256'] == final['physical_netlist_sha256']
        assert item['connectivity_certified'] == certificate['certificate']['certified']
        assert item['eligible'] == bool(final['timing_closed'] and final['electrical_checks_passed']
                                       and certificate['certificate']['certified'])
        checked.append({'id': item['id'], 'final_netlist_sha256': final['physical_netlist_sha256'],
                        'certificate_sha256': digest(certificate_path), 'eligible': item['eligible']})
    return checked

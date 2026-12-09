"""WSL: complete the fixed circuit family with four-state cell normalization."""
import json, sys, time, traceback
from pathlib import Path
from run_fp_mac import ROOT, LIB, run, sha
from run_final_netlist_certificate import configurations
from postroute_connectivity import certify_connectivity
from cell_truth_tables import truth_normalized_models


def main():
    source = [Path(__file__), ROOT / 'hardware/postroute_connectivity.py', ROOT / 'hardware/cell_truth_tables.py',
              ROOT / 'hardware/POSTROUTE_CONNECTIVITY_PROTOCOL.md', ROOT / 'hardware/POSTROUTE_TRUTH_TABLE_EXTENSION.md',
              ROOT / 'tests/test_postroute_connectivity.py', ROOT / 'tests/test_cell_truth_tables.py']
    sources = {str(p.relative_to(ROOT)): sha(p) for p in source}
    base = ROOT / 'validation/results/final_netlist_certificate_v2'
    if base.exists():
        raise RuntimeError('Preserve certificate family')
    base.mkdir()
    (base / 'launch.json').write_text(json.dumps({'source_sha256': sources, 'created_unix': time.time(),
        'cases': list(configurations())}, indent=2) + '\n')
    cell_path = ROOT / 'validation/results/hardware_frontend_v2/nangate_cells.v'
    models = truth_normalized_models(cell_path.read_text())
    sys.setrecursionlimit(10000)
    for label, (parent_name, final_name) in configurations().items():
        parent, final = ROOT / parent_name, ROOT / final_name
        while True:
            path = final / 'record.json'
            if path.exists():
                try:
                    after = json.loads(path.read_text())
                except json.JSONDecodeError:
                    time.sleep(15)
                    continue
                if after['status'] == 'failed':
                    raise RuntimeError('Inspect physical prerequisite failure: ' + label)
                if after['status'] == 'completed':
                    break
            time.sleep(15)
        before = json.loads((parent / 'record.json').read_text())
        assert before['status'] == 'completed' and before['mapped_simulation'] == 'passed'
        assert after['parent_record_sha256'] == sha(parent / 'record.json')
        assert sha(final / 'physical.v') == after['physical_netlist_sha256']
        out = base / label
        out.mkdir()
        record = {'case': label, 'started_unix': time.time(), 'source_sha256': sources,
                  'mapped_netlist_sha256': sha(parent / 'mapped.v'), 'final_netlist_sha256': sha(final / 'physical.v'),
                  'functional_library_sha256': sha(cell_path), 'liberty_sha256': sha(LIB),
                  'parent_record_sha256': sha(parent / 'record.json'), 'final_record_sha256': sha(final / 'record.json'),
                  'json_sha256': {}}
        try:
            old_path = ROOT / 'validation/results/final_netlist_certificate' / label / 'record.json'
            reusable = False
            if old_path.exists():
                old = json.loads(old_path.read_text())
                reusable = old['status'] == 'completed' and all(old[k] == record[k] for k in
                    ['mapped_netlist_sha256', 'final_netlist_sha256', 'liberty_sha256', 'functional_library_sha256'])
            scratch = (Path('/tmp/proposalc_final_netlist_certificate_20261110') if reusable else
                       Path('/tmp/proposalc_final_netlist_certificate_v2_20261110')) / label
            if not reusable:
                scratch.mkdir(parents=True, exist_ok=False)
            record.update(reused_same_netlist_parse=reusable, temporary_build_directory=str(scratch))
            designs = []
            for side, netlist in [('gold', parent / 'mapped.v'), ('gate', final / 'physical.v')]:
                target = scratch / (side + '.json')
                if not reusable:
                    script = out / (side + '.ys')
                    script.write_text(f'read_liberty -lib {LIB}\nread_verilog {netlist}\nhierarchy -check -top fp16_ws_tile\nwrite_json {target}\n')
                    run(['yosys', '-s', script], out / (side + '.log'), timeout=600)
                record['json_sha256'][side] = sha(target)
                document = json.loads(target.read_text())
                designs.append(document['modules']['fp16_ws_tile'])
                del document
            record['certificate'] = certify_connectivity(*designs, models)
            del designs
            record['status'] = 'completed'
        except Exception as exc:
            record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
            traceback.print_exc()
        record['finished_unix'] = time.time()
        (out / 'record.json').write_text(json.dumps(record, indent=2) + '\n')
        print('FINAL NETLIST V2', label, record.get('certificate', record.get('error')), flush=True)
        if record['status'] != 'completed':
            raise RuntimeError('Certificate failure preserved')


if __name__ == '__main__':
    main()

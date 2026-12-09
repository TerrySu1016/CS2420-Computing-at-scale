"""WSL: certify unchanged ideal connectivity after final physical repair."""
import argparse, json, subprocess, sys, time, traceback
from pathlib import Path
from run_fp_mac import ROOT, LIB, run, sha
from postroute_connectivity import library_models, certify_connectivity


def configurations():
    result = {f'k1_a{a}': (f'validation/results/ws_tile_v3/a{a}', f'validation/results/post_route_hold/k1_a{a}') for a in [1, 2]}
    result.update({f'broadcast_k{k}_a{a}': (f'validation/results/row_broadcast/k{k}_a{a}',
                   f'validation/results/post_route_hold/k{k}_a{a}') for k in [4, 8] for a in [1, 2]})
    result.update({f'predecode_k{k}_a{a}': (f'validation/results/connected_predecode/k{k}_a{a}',
                   f'validation/results/connected_predecode_hold/k{k}_a{a}') for k in [4, 8] for a in [1, 2]})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=list(configurations()), required=True)
    args = parser.parse_args()
    parent, final = [ROOT / path for path in configurations()[args.case]]
    before, after = [json.loads((p / 'record.json').read_text()) for p in [parent, final]]
    assert before['status'] == after['status'] == 'completed'
    assert before['mapped_simulation'] == 'passed'
    assert after['parent_record_sha256'] == sha(parent / 'record.json')
    assert sha(final / 'physical.v') == after['physical_netlist_sha256']
    out = ROOT / 'validation/results/final_netlist_certificate' / args.case
    if out.exists():
        raise RuntimeError('Preserve certificate attempt')
    out.mkdir(parents=True)
    scratch = Path('/tmp/proposalc_final_netlist_certificate_20261110') / args.case
    scratch.mkdir(parents=True, exist_ok=False)
    cell_path = ROOT / 'validation/results/hardware_frontend_v2/nangate_cells.v'
    sources = [Path(__file__), ROOT / 'hardware/postroute_connectivity.py',
               ROOT / 'hardware/POSTROUTE_CONNECTIVITY_PROTOCOL.md', ROOT / 'tests/test_postroute_connectivity.py']
    record = {'case': args.case, 'started_unix': time.time(), 'source_sha256': {str(p.relative_to(ROOT)): sha(p) for p in sources},
              'mapped_netlist_sha256': sha(parent / 'mapped.v'), 'final_netlist_sha256': sha(final / 'physical.v'),
              'functional_library_sha256': sha(cell_path), 'liberty_sha256': sha(LIB),
              'parent_record_sha256': sha(parent / 'record.json'), 'final_record_sha256': sha(final / 'record.json'),
              'temporary_build_directory': str(scratch)}
    try:
        designs = []
        for label, netlist in [('gold', parent / 'mapped.v'), ('gate', final / 'physical.v')]:
            target = scratch / (label + '.json')
            script = out / (label + '.ys')
            script.write_text(f'read_liberty -lib {LIB}\nread_verilog {netlist}\nhierarchy -check -top fp16_ws_tile\nwrite_json {target}\n')
            run(['yosys', '-s', script], out / (label + '.log'), timeout=600)
            document = json.loads(target.read_text())
            designs.append(document['modules']['fp16_ws_tile'])
            del document
        sys.setrecursionlimit(10000)
        record['certificate'] = certify_connectivity(*designs, library_models(cell_path.read_text()))
        record['status'] = 'completed'
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_unix'] = time.time()
    (out / 'record.json').write_text(json.dumps(record, indent=2) + '\n')
    print('FINAL NETLIST CERTIFICATE', args.case, record.get('certificate', record.get('error')), flush=True)
    if record['status'] != 'completed':
        raise RuntimeError('Certificate attempt failure preserved')


if __name__ == '__main__':
    main()

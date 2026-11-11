"""Pin the reviewed execution path without opening any independent tensors."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_main_confirmation import local_sources
from validation.prepare_phase3 import digest


def main():
    output = ROOT / 'validation/main_dispatch_v3_launch.json'
    assert not output.exists() and not (ROOT / 'validation/main_confirmation_launch.json').exists()
    steps = [
        ['select', 'validation/select_main_confirmation_v2.py', []],
        ['freeze', 'validation/prepare_main_confirmation_v4.py', ['--selection', 'validation/main_development_selection.json']],
        ['development_figure', 'validation/plot_development_boundary.py', []],
        ['campaign', 'validation/run_main_campaign.py', []],
        ['figures', 'validation/plot_main_confirmation.py', []],
        ['report', 'validation/render_main_confirmation_report.py', []],
        ['break_even', 'validation/analyze_main_break_even.py', []]]
    entries = [r[1] for r in steps] + ['validation/run_main_dispatch_v3.py', 'validation/prepare_main_dispatch_v3.py']
    entries += ['validation/' + name + '.py' for name in ['prepare_main_moments', 'build_main_initializers',
        'prepare_main_evaluation', 'evaluate_main_endpoint_cost', 'evaluate_main_endpoint_ppl',
        'evaluate_confirmed_endpoint_tasks', 'evaluate_main_endpoint_tasks', 'analyze_main_confirmation']]
    sources = local_sources(ROOT, entries)
    for name in ['MAIN_DISPATCH_PROTOCOL.md', 'FINAL_CONFIRMATION_DECISION_PROTOCOL.md', 'PHYSICAL_AREA_DEFINITION.md', 'MAIN_QUALITY_MARGIN_CONTROL_EXTENSION.md', 'MAIN_BREAK_EVEN_PROTOCOL.md', 'MAIN_QUALITY_MARGIN_SELECTOR_DIGEST_CORRECTION.md']:
        key = 'validation/' + name
        sources[key] = digest(ROOT / key)
    reviewpath = ROOT / 'validation/results/main_dispatch_extension_review.json'
    review = json.loads(reviewpath.read_text(encoding='utf-8-sig'))
    assert review['status'] == 'stopped_before_selection_for_reviewed_design_extension'
    assert review['original_execution_sha256'] == digest(ROOT / 'validation/results/main_dispatch_execution.json')
    assert review['original_launch_sha256'] == digest(ROOT / 'validation/main_dispatch_launch.json')
    previous = json.loads((ROOT / 'validation/main_dispatch_launch.json').read_text())
    for name, sha in previous['source_sha256'].items():
        assert digest(ROOT / name) == sha, name
    sources[str(reviewpath.relative_to(ROOT))] = digest(reviewpath)
    unexecuted = json.loads((ROOT / 'validation/main_dispatch_v2_launch.json').read_text())
    assert not (ROOT / 'validation/results/main_dispatch_v2_execution.json').exists()
    for name, sha in unexecuted['source_sha256'].items():
        assert digest(ROOT / name) == sha, name
    record = {'status': 'frozen', 'created_utc': datetime.now(timezone.utc).isoformat(), 'one_time_only': True,
              'independent_tensors_read': False, 'source_sha256': sources, 'steps': steps,
              'prerequisites': {'validation/results/refined_development_frontier.json': 'audited',
                                'validation/results/refined_service_sensitivities.json': 'completed'}}
    output.write_text(json.dumps(record, indent=2) + '\n')
    print('ONE-TIME MAIN DISPATCH SEALED', len(sources), digest(output), flush=True)


if __name__ == '__main__':
    main()

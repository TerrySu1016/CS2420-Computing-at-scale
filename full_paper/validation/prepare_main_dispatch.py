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
    output = ROOT / 'validation/main_dispatch_launch.json'
    assert not output.exists() and not (ROOT / 'validation/main_confirmation_launch.json').exists()
    steps = [
        ['select', 'validation/select_main_confirmation.py', []],
        ['freeze', 'validation/prepare_main_confirmation_v2.py', ['--selection', 'validation/main_development_selection.json']],
        ['campaign', 'validation/run_main_campaign.py', []],
        ['figures', 'validation/plot_main_confirmation.py', []],
        ['report', 'validation/render_main_confirmation_report.py', []]]
    entries = [r[1] for r in steps] + ['validation/run_main_dispatch.py', 'validation/prepare_main_dispatch.py']
    entries += ['validation/' + name + '.py' for name in ['prepare_main_moments', 'build_main_initializers',
        'prepare_main_evaluation', 'evaluate_main_endpoint_cost', 'evaluate_main_endpoint_ppl',
        'evaluate_confirmed_endpoint_tasks', 'evaluate_main_endpoint_tasks', 'analyze_main_confirmation']]
    sources = local_sources(ROOT, entries)
    for name in ['MAIN_DISPATCH_PROTOCOL.md', 'FINAL_CONFIRMATION_DECISION_PROTOCOL.md', 'PHYSICAL_AREA_DEFINITION.md']:
        key = 'validation/' + name
        sources[key] = digest(ROOT / key)
    record = {'status': 'frozen', 'created_utc': datetime.now(timezone.utc).isoformat(), 'one_time_only': True,
              'independent_tensors_read': False, 'source_sha256': sources, 'steps': steps,
              'prerequisites': {'validation/results/refined_development_frontier.json': 'audited',
                                'validation/results/refined_service_sensitivities.json': 'completed'}}
    output.write_text(json.dumps(record, indent=2) + '\n')
    print('ONE-TIME MAIN DISPATCH SEALED', len(sources), digest(output), flush=True)


if __name__ == '__main__':
    main()

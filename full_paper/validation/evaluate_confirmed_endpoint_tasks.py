"""Require a sealed complete endpoint family before the pinned full-task runner."""
import argparse
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.main_endpoint_runtime import verified_launch
from validation.evaluate_main_endpoint_tasks import main as evaluate_tasks
from validation.prepare_phase3 import digest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--launch', required=True)
    parser.add_argument('--name', required=True)
    args = parser.parse_args()
    main, launch = verified_launch(ROOT, ROOT / args.launch, Path(__file__))
    assert launch['primary_metrics'] == main['task_primary_metrics']
    assert launch['task_manifest_sha256'] == main['task_manifest_sha256']
    assert launch['num_fewshot'] == main['task_num_fewshot'] == 0
    source = ROOT / 'validation/evaluate_main_endpoint_tasks.py'
    assert any((ROOT / name).resolve() == source.resolve() and sha == digest(source)
               for name, sha in launch['source_sha256'].items())
    assert any(p['name'] == args.name for p in launch['plans'])
    evaluate_tasks()

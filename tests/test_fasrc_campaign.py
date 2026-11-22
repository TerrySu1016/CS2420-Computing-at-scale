"""Scheduling/evidence safeguards; no cluster, network or GPU is needed."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('campaign', ROOT / 'cluster/fasrc/campaign.py')
campaign = importlib.util.module_from_spec(spec)
spec.loader.exec_module(campaign)


class FakeSlurm:
    def __init__(self, fail_at=None):
        self.calls = []
        self.submitted = 0
        self.fail_at = fail_at

    def __call__(self, command, **kwargs):
        self.calls.append(command)
        if command[0] == 'sacct':
            return subprocess.CompletedProcess(command, 0, stdout='123|PENDING|0:0|\n')
        if '--test-only' in command:
            return subprocess.CompletedProcess(command, 0)
        self.submitted += 1
        if self.submitted == self.fail_at:
            raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0, stdout=f'{1000+self.submitted}\n')


class CampaignTests(unittest.TestCase):
    def plan(self, directory):
        return campaign.make_plan(ROOT, directory / 'work', directory / 'backup',
                                  'test-campaign', 'cuda/test', 'python/test')

    def test_dependency_graph_limits_concurrency_and_has_no_gpu_download_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.plan(root)
            manifest = root / 'campaign.json'
            campaign.write_json(manifest, plan)
            runner = FakeSlurm()
            receipt = campaign.submit(plan, manifest, '123', runner)
            actual = [c for c in runner.calls if '--parsable' in c]
            self.assertEqual(len(actual), 5)
            self.assertFalse(any(c.startswith('--gpus') for c in actual[0]))
            self.assertIn('--array=0-1%2', actual[1])
            self.assertIn('--array=0-1%2', actual[3])
            for command, dep in zip(actual, ('123', '1001', '1002', '1003', '1004')):
                kind = 'afterany' if command is actual[-1] else 'afterok'
                self.assertIn(f'--dependency={kind}:{dep}', command)
                self.assertIn('--kill-on-invalid-dep=yes', command)
            self.assertEqual(sum(s.get('hours', 0)*2 for s in plan['stages'] if s.get('gpus')), 24)
            self.assertEqual(receipt['state'], 'submitted')
            calls = len(runner.calls)
            with self.assertRaises(FileExistsError):
                campaign.submit(plan, manifest, '123', runner)
            self.assertEqual(len(runner.calls), calls)

    def test_partial_submission_records_ambiguity_and_cannot_duplicate_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.plan(root)
            manifest = root / 'campaign.json'
            campaign.write_json(manifest, plan)
            runner = FakeSlurm(fail_at=2)
            with self.assertRaises(subprocess.CalledProcessError):
                campaign.submit(plan, manifest, '123', runner)
            receipt = json.loads((root / 'backup/submission.json').read_text())
            self.assertEqual(len(receipt['jobs']), 1)
            self.assertEqual(receipt['pending_request']['stage'], 'small')
            with self.assertRaises(FileExistsError):
                campaign.submit(plan, manifest, '123', runner)
            self.assertEqual(runner.submitted, 2)

    def test_failed_smoke_preserves_evidence_and_prevents_full_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.plan(root)
            calls = []
            def fake_execute(plan, args, log):
                calls.append(args)
                if '--output' not in args:
                    return
                output = Path(args[args.index('--output')+1])
                status = 'completed' if len(calls) == 2 else 'failed'
                campaign.write_json(output / 'result.json', {'status': status})
                if status == 'failed':
                    raise subprocess.CalledProcessError(1, args)
            with patch.object(campaign, 'execute', fake_execute):
                with self.assertRaises(subprocess.CalledProcessError):
                    campaign.worker(plan, 'small', 0)
            self.assertEqual(len(calls), 3)
            self.assertTrue(all('--smoke' in c for c in calls[1:]))
            saved = root / 'backup/runs' / campaign.endpoint_name(0, 'pair_ria_ls', True) / 'result.json'
            self.assertEqual(json.loads(saved.read_text())['status'], 'failed')

    def test_report_accepts_negative_results_but_rejects_unpaired_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.plan(root)
            catalog = json.loads((ROOT / 'validation/cluster_scale/model_catalog.json').read_text())
            sources = {k: v for k, v in plan['source_sha256'].items()
                       if k.startswith(('ccpack/', 'validation/cluster_scale/'))
                       or k == 'requirements-validation.txt'}
            datasets = ('wikitext_validation', 'c4_development')
            for index in campaign.MODELS['small']:
                for method in campaign.METHODS:
                    delta = 0.2 if method == 'channel_obs_ls' else 0.4
                    record = dict(status='completed', model=catalog[index], source_sha256=sources,
                        data={'calibration_token_sha256': f'fixed-{index}'},
                        config=dict(model_index=index, method=method, width=4, seed=11, samples=128,
                                    length=2048, smoke=False, max_windows=0),
                        dense={k: {'nll_nats': 3.0} for k in datasets},
                        compressed={k: {'nll_nats': 3.0+delta} for k in datasets},
                        delta_nll={k: delta for k in datasets},
                        relative_ppl_increase={k: campaign.math.expm1(delta) for k in datasets},
                        seconds=10, peak_allocated_MiB=100)
                    path = root / 'backup/runs' / campaign.endpoint_name(index, method) / 'result.json'
                    campaign.write_json(path, record)
            result = campaign.summarize(plan, 'small')
            self.assertTrue(result['complete'], result['errors'])
            self.assertEqual(len(result['rows']), 16)
            self.assertTrue(all(r['nll_minus_channel_control'] > 0 for r in result['rows']
                                if r['method'] != 'channel_obs_ls'))
            broken = root / 'backup/runs' / campaign.endpoint_name(0, 'pair_ria_ls') / 'result.json'
            record = json.loads(broken.read_text())
            record['data']['calibration_token_sha256'] = 'different'
            campaign.write_json(broken, record)
            result = campaign.summarize(plan, 'small')
            self.assertFalse(result['complete'])
            self.assertTrue(any('Pairing/provenance' in e for e in result['errors']))


if __name__ == '__main__':
    unittest.main()

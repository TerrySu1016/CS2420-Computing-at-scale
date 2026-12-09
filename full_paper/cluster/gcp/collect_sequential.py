"""Finite local collector for the already-authorized A100 campaign.

Starts no instances, changes no experiment, and never submits another job.
Downloads compact evidence, checks stopped-worker backups, and builds reports.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
BUCKET = 'gs://fcsn-report-cc-research-20261121'
GCLOUD = 'D:/Start_Up/google-cloud-sdk/bin/gcloud.ps1'


def cloud(*args, optional=False):
    result = subprocess.run(['powershell.exe', '-NoProfile', '-File', GCLOUD, *args,
                             '--project=fcsn-report'], capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=55,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode and not optional:
        raise RuntimeError(result.stderr[-2000:])
    return result


def copy(url, path, optional=False):
    path = Path(path)
    temp = path.with_suffix(path.suffix+'.download')
    result = cloud('storage', 'cp', url, str(temp), '--quiet', optional=optional)
    if result.returncode == 0:
        temp.replace(path)
        return True
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--deadline-utc', required=True)
    parser.add_argument('--cache', required=True)
    args = parser.parse_args()
    deadline = datetime.fromisoformat(args.deadline_utc)
    cache = Path(args.cache)
    output = ROOT/'validation/results/gcp_sequential_20261122a'
    status_file = output/'collector-status.json'
    state = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
             'deadline_utc': args.deadline_utc, 'starts_new_gpu_jobs': False,
             'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    def save():
        tmp = status_file.with_suffix('.tmp')
        tmp.write_text(json.dumps(state, indent=2)+'\n', encoding='utf-8')
        tmp.replace(status_file)
    save()
    last_summary, finalized = None, set()
    try:
        while datetime.now(timezone.utc) < deadline:
            machines = json.loads(cloud('compute', 'instances', 'list', '--filter=name~research-a100',
                                       '--format=json(name,status,lastStartTimestamp,lastStopTimestamp)').stdout)
            machine_by_name = {r['name']: r for r in machines}
            state['machines'] = machines
            summary = {}
            for family in ('opt', 'qwen'):
                prefix = BUCKET+f'/runs/cc-sequential-20261122a-{family}/output'
                if family not in finalized:
                    copy(prefix+'/research/pilot/result.json', output/f'{family}-pilot.json', optional=True)
                path = output/f'{family}-pilot.json'
                if path.exists():
                    record = json.loads(path.read_text())
                    summary[family] = {'status': record['status'],
                        'completed': [m for m, r in record['methods'].items() if r['status'] == 'completed'],
                        'running': {m: len(r['layers']) for m, r in record['methods'].items() if r['status'] == 'running'}}
                stopped = machine_by_name['research-a100-'+family]['status'] == 'TERMINATED'
                if stopped and family not in finalized:
                    evidence = output/family
                    evidence.mkdir(exist_ok=True)
                    for name in ('bootstrap-status.json', 'backup-status.json', 'runtime.json',
                                 'environment.txt', 'nvidia-smi.txt', 'research.log'):
                        copy(prefix+'/'+name, evidence/name)
                    copy(prefix+'/research/campaign.json', evidence/'campaign.json', optional=True)
                    if (evidence/'campaign.json').exists():
                        campaign = json.loads((evidence/'campaign.json').read_text())
                        if campaign.get('scale_started'):
                            copy(prefix+'/research/scale/result.json', output/f'{family}-scale.json')
                    listing = cloud('storage', 'ls', '--json', prefix+'/research/pilot/*').stdout
                    (cache/f'{family}-inventory.json').write_text(listing, encoding='utf-8')
                    state.setdefault('backups', {})[family] = json.loads((evidence/'backup-status.json').read_text())
                    finalized.add(family)
            state.update(last_checked_utc=datetime.now(timezone.utc).isoformat(), progress=summary,
                         finalized_workers=sorted(finalized))
            save()
            if summary != last_summary:
                print(json.dumps(summary), flush=True)
                subprocess.run([sys.executable, str(ROOT/'cluster/gcp/summarize_sequential.py'),
                    '--directory', str(output)], check=True, cwd=ROOT)
                last_summary = summary
            if len(finalized) == 2:
                for result in state['backups'].values():
                    if result['final_backup_exit_code'] != 0:
                        raise RuntimeError('A final worker backup failed; persistent disk retained')
                complete = all(json.loads((output/f'{f}-pilot.json').read_text())['status'] == 'completed'
                               for f in ('opt', 'qwen'))
                if complete:
                    subprocess.run([sys.executable, str(ROOT/'cluster/gcp/audit_sequential.py'),
                        '--directory', str(output), '--inventory-directory', str(cache)], check=True, cwd=ROOT)
                    subprocess.run([sys.executable, str(ROOT/'cluster/gcp/plot_sequential.py'),
                        '--directory', str(output)], check=True, cwd=ROOT)
                    state['status'] = 'completed'
                else:
                    state['status'] = 'stopped_with_incomplete_pilot'
                subprocess.run([sys.executable, str(ROOT/'cluster/gcp/summarize_sequential.py'),
                    '--directory', str(output)], check=True, cwd=ROOT)
                break
            time.sleep(45)
        else:
            state['status'] = 'collector_deadline_reached'
    except BaseException:
        state.update(status='failed', error=traceback.format_exc())
        raise
    finally:
        state['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save()
        print(json.dumps({k: v for k, v in state.items() if k not in ('machines', 'progress')}), flush=True)


if __name__ == '__main__':
    main()

"""One-off local artifact assembly after the complete verified campaign."""
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / '.slide-build-phase4-final'
DEPS = Path('C:/Users/86138/.cache/codex-runtimes/codex-primary-runtime/dependencies')
PYTHON = ROOT / '.venv-validation/Scripts/python.exe'
STEM = 'Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu'
state_path = BUILD / 'assembly-status.json'


def save(stage, status):
    state_path.write_text(json.dumps({'stage': stage, 'status': status}, indent=2), encoding='utf8')


def run(stage, command):
    save(stage, 'running')
    print('START', stage, flush=True)
    with (BUILD / (stage + '.log')).open('a', encoding='utf8') as stream:
        result = subprocess.run([str(x) for x in command], cwd=ROOT, stdout=stream,
                                stderr=subprocess.STDOUT)
    if result.returncode:
        save(stage, 'failed')
        raise RuntimeError(f'Inspect {stage} log; exit {result.returncode}')
    print('DONE', stage, flush=True)


print('Waiting for complete campaign evidence; no presentation edits yet.', flush=True)
save('waiting_for_complete_evidence', 'waiting')
while True:
    try:
        ready = json.loads((ROOT / 'validation/results/phase4_campaign_summary.json').read_text(encoding='utf8'))['complete']
    except (FileNotFoundError, json.JSONDecodeError):
        ready = False
    if ready:
        break
    time.sleep(20)
run('populate_manuscript', [PYTHON, '-X', 'utf8', 'validation/update_paper_results.py'])
run('build_slide_copy', ['D:/Nodejs/node.exe', '.slide-build-phase4-final/update_slides.mjs'])
run('finalize_slide_copy', ['D:/Nodejs/node.exe', '.slide-build-phase4-final/finalize_slides.mjs'])
run('export_pdf', ['powershell.exe', '-NoProfile', '-File', '.slide-build-phase4-final/export_powerpoint.ps1'])
run('verify_delivery', [DEPS / 'python/python.exe', '-X', 'utf8', '.slide-build-phase4-final/check_delivery.py'])
pdf = ROOT / 'discussion_2026-11-09_phase4_final' / (STEM + '.pdf')
(BUILD / 'pdf-preview').mkdir(exist_ok=True)
run('render_pdf', ['C:/Users/86138/AppData/Local/Programs/MiKTeX/miktex/bin/x64/pdftoppm.exe',
                   '-png', '-scale-to', '1920', pdf, BUILD / 'pdf-preview/slide'])
save('awaiting_visual_review', 'assembled')
print('Artifacts assembled and mechanically checked. Visual review remains required.', flush=True)

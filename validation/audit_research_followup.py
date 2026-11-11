"""Final delivery audit without rerunning completed model experiments."""
import hashlib,json,re,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest

cache={}
def checked(path,expected):
    p=(ROOT/path).resolve()
    if p not in cache:cache[p]=digest(p)
    assert cache[p]==expected,str(p)

launches={}; counts={}
for stem in ['trajectory_screen','trajectory_extension','ffn_redistribution','cheap_recovery','trajectory_diagnostic']:
    path=ROOT/f'validation/{stem}_launch.json'; launch=json.loads(path.read_text())
    launches[stem]=digest(path)
    for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():checked(name,sha)
    for name,sha in launch['source_sha256'].items():
        checked(f'validation/source_snapshots/{sha}{Path(name).suffix}',sha)
    if stem!='trajectory_diagnostic':
        ledger=ROOT/f'validation/results/{stem}.jsonl'
        rows=[json.loads(s) for s in ledger.read_text().splitlines()]
        assert len(rows)==len(launch['plans'])
        for row in rows:
            assert row['status']=='completed'
            assert row['launch_sha256']==launches[stem]
            checked(row['endpoint_path'],row['endpoint_sha256'])
        counts[stem]=len(rows)
assert sum(counts.values())==11

docs=['README.md','ProposalC_Research_Status_2026-11-10.md',
      'validation/TRAJECTORY_FOLLOWUP_REPORT.md','validation/CHEAP_RECOVERY_REPORT.md',
      'validation/TRAJECTORY_RECOVERY_PROTOCOL.md','validation/TRAJECTORY_STABILITY_EXTENSION.md',
      'validation/FFN_REDISTRIBUTION_PROTOCOL.md','validation/CHEAP_RECOVERY_COMPOSITION_PROTOCOL.md',
      'validation/literature/trajectory_recovery_boundaries.md']
link_count=0
for name in docs:
    p=ROOT/name
    for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',p.read_text(encoding='utf-8')):
        if '://' in target or target.startswith('#'):continue
        target=target.split('#')[0].strip('<>')
        assert (p.parent/target).exists(),(name,target)
        link_count+=1
paths=subprocess.check_output(['git','ls-files','--others','--exclude-standard'],cwd=ROOT,text=True).splitlines()
text_count=0
for name in paths:
    p=ROOT/name
    if p.suffix in {'.py','.md','.json','.jsonl','.log'}:
        blob=p.read_bytes()
        encoding='utf-16' if blob.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig'
        content=blob.decode(encoding)
        assert not re.search('[\u3400-\u4dbf\u4e00-\u9fff]',content),name
        text_count+=1
tracked=subprocess.check_output(['git','diff','--name-only'],cwd=ROOT,text=True).splitlines()
assert tracked==['README.md'],tracked
outputs=docs+['validation/results/trajectory_followup_summary.json',
              'validation/results/cheap_recovery_summary.json',
              'validation/results/trajectory_diagnostic.json',
              'validation/figures/trajectory_followup/screen.png',
              'validation/figures/trajectory_followup/screen.svg']
result={'completed_utc':datetime.now(timezone.utc).isoformat(),'status':'passed',
        'completed_candidate_counts':counts,'total_new_candidates':11,
        'fixed_endpoint_diagnostic':{'models':3,'datasets_per_model':2,'used_for_selection':False},
        'launch_sha256':launches,'verified_distinct_source_asset_endpoint_files':len(cache),
        'relative_markdown_links_checked':link_count,'new_english_text_files_checked':text_count,
        'existing_tracked_files_changed':tracked,
        'output_sha256':{p:digest(ROOT/p) for p in outputs},
        'audit_source_sha256':digest(Path(__file__)),
        'validation':'Three solver/residual tests passed earlier; completed numerical and endpoint audits passed; no model reruns in delivery audit.',
        'rental_gpu_used':False,'new_fresh_confirmation_claimed':False}
out=ROOT/'validation/results/research_followup_audit.json'
out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ['output_sha256','launch_sha256']},indent=2))

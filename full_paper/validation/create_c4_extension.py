"""Freeze an equal four-epoch development extension after all 1M endpoints."""
import hashlib,json,py_compile
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
original=ROOT/'validation/run_direction_c.py'
launch1=ROOT/'validation/direction_c_launch_v2.json';prior=json.loads(launch1.read_text())
prior['source_sha256']={k.replace('\\','/'):v for k,v in prior['source_sha256'].items()}
assert sha(original)==prior['source_sha256']['validation/run_direction_c.py']
ledger=ROOT/'validation/results/direction_c.jsonl'
rows=[json.loads(x) for x in ledger.read_text().splitlines()]
assert {r['config']['mode'] for r in rows if r['status']=='completed'}=={'graph','cc','hybrid'}
target=ROOT/'validation/run_direction_c4.py';assert not target.exists()
code=original.read_text()
replacements={
 '"""Matched retained-weight recovery, fixed masks and fixed token budget."""':'"""Four equal passes over the original 1M-token recovery corpus; development extension."""',
 "direction_c_launch_v2.json":"direction_c4_launch.json",
 "results/direction_c.jsonl":"results/direction_c4.jsonl",
 'for step in range(256):':'for step in range(1024):',
 'tokens[step*8+j]':'tokens[(step%256)*8+j]',
 'assert updates==256':'assert updates==1024',
 'input_tokens=tokens.numel(),prediction_targets=len(tokens)*(tokens.shape[1]-1)':'input_tokens=4*tokens.numel(),prediction_targets=4*len(tokens)*(tokens.shape[1]-1),\n                   unique_input_tokens=tokens.numel(),epochs=4,processed_token_sha256=digest_tensor(tokens.repeat((4,1)))',
 "CACHE/'directions_recovery'":"CACHE/'directions_recovery4'",
 "print('RECOVERY'":"print('RECOVERY4'",
 "print('RECOVERY RESULT'":"print('RECOVERY4 RESULT'",
}
for before,after in replacements.items():
    assert before in code,before
    code=code.replace(before,after)
target.write_text(code,encoding='utf8');py_compile.compile(str(target),doraise=True)
sources=dict(prior['source_sha256']);del sources['validation/run_direction_c.py']
sources['validation/run_direction_c4.py']=sha(target)
sources['validation/create_c4_extension.py']=sha(Path(__file__))
sources['validation/DIRECTION_C4_PROTOCOL.md']=sha(ROOT/'validation/DIRECTION_C4_PROTOCOL.md')
for name,h in sources.items():
    p=ROOT/name;assert sha(p)==h,name
    archive=ROOT/'validation/source_snapshots'/(h+p.suffix)
    if not archive.exists():archive.write_bytes(p.read_bytes())
launch={**prior,'created_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':sources,
    'parent_launch_sha256':sha(launch1),'parent_results_sha256':sha(ledger),
    'extension':{'epochs':4,'input_tokens':4194304,'prediction_targets':4186112,
        'unique_input_tokens':1048576,'optimizer_updates':1024,
        'initialization':'Restart all three methods from the same LS recipe, with fresh optimizer state.',
        'data':'Repeat the same fixed 2048 sequences in the same order for four epochs; no additional unique training data.',
        'endpoint':'Evaluate only step zero and the fixed 1024-update endpoint; do not choose an intermediate checkpoint.',
        'reason':'All three 1M endpoints completed. Packing/hybrid retains a quality advantage but none meets both +10% gates. Test one common, bounded increase in recovery computation before choosing a direction.',
        'resources':'Existing local 6GB GPU; no rental. Four epochs selected as a smaller bounded pilot than the optional 10M run.'}}
(ROOT/'validation/direction_c4_launch.json').write_text(json.dumps(launch,indent=2))
print(json.dumps({'created':str(target),'launch_sha256':sha(ROOT/'validation/direction_c4_launch.json')}))

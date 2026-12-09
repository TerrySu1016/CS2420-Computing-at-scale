"""Only scientific sources and public tokens; excludes credentials and runs."""
import argparse,hashlib,json,re,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser();parser.add_argument('--tag',default='');args=parser.parse_args()
assert not args.tag or re.fullmatch('[a-z0-9-]+',args.tag)
suffix='-'+args.tag if args.tag else ''
out=ROOT/'.cache/lc-deploy-20261201';out.mkdir(parents=True,exist_ok=True)
files=set((ROOT/'ccpack').glob('*.py'))|set((ROOT/'validation').glob('*.py'))
files |= set((ROOT/'validation/lc_20261201').rglob('*.py')) | set((ROOT/'validation/lc_20261201').rglob('*.json'))
files.add(ROOT/'validation/lc_20261201/PROTOCOL.md')
files.add(ROOT/'validation/vendor/ria/lib/prune.py')
files.update((ROOT/'validation/vendor/ria').glob('LICENSE*'))
files.add(ROOT/'validation/phase3_holdout.json')
files.add(ROOT/'.cache/proposalc/wikitext2/validation.parquet')
for seed in range(3):
 for token_suffix in ('.pt','.json'):files.add(ROOT/f'.cache/proposalc/tokens/c4_seed{seed}_n128_t2048{token_suffix}')
for token_suffix in ('.pt','.json'):files.add(ROOT/f'.cache/proposalc/tokens/c4_seed38_n64_t2048{token_suffix}')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
meta=out/f'deployment_source{suffix}.json';meta.write_text(json.dumps({'files':{p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)}},indent=2))
archive=out/f'source{suffix}.tar.gz'
with tarfile.open(archive,'w:gz') as f:
 for p in sorted(files):f.add(p,arcname=p.relative_to(ROOT).as_posix(),recursive=False)
 f.add(meta,arcname='deployment_source.json')
identity={'source_sha256':sha(archive),'bytes':archive.stat().st_size,'files':len(files)}
(out/f'release{suffix}.json').write_text(json.dumps(identity,indent=2));print(json.dumps(identity))

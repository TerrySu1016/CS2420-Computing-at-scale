"""Extend the old recovery prefix with unique documents; seal a new holdout."""
import gzip, hashlib, json, random, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import torch
from transformers import AutoTokenizer
from validation.run_opt import CACHE, digest_tensor
from validation.prepare_phase3 import digest
from validation.prepare_directions_data import identifiers


def main():
    destination = ROOT/'validation/diverse_recovery_data.json'
    if destination.exists():
        raise RuntimeError('Preserve reserved data')
    torch.set_num_threads(2)
    sources = sorted((CACHE/'tokens').glob('*.json')) + sorted((ROOT/'validation').glob('*.json'))
    docs, hashes = set(), set()
    for path in sources:
        identifiers(json.loads(path.read_text(encoding='utf8')), docs, hashes)
    initial_docs, initial_hashes = len(docs), len(hashes)
    with gzip.open(CACHE/'c4/train.00000.json.gz', 'rt', encoding='utf8') as f:
        texts = [json.loads(line)['text'] for line in f]
    tokenizer = AutoTokenizer.from_pretrained(CACHE/'opt-125m', local_files_only=True, use_fast=False)
    original = json.loads((ROOT/'validation/directions_data.json').read_text())['groups']['recovery']
    prefix = torch.load(ROOT/original['token_path'], weights_only=True)
    assert digest_tensor(prefix) == original['token_sha256']
    directory = CACHE/'diverse_recovery'; directory.mkdir(exist_ok=True)
    groups = {}
    for name, count, length, seed in [('confirmation', 256, 2048, 242112), ('recovery', 18432, 512, 242111)]:
        rng = random.Random(seed); samples, records = [], []
        while len(samples) < count:
            index = rng.randrange(len(texts))
            if index in docs:
                continue
            sha = hashlib.sha256(texts[index].encode()).hexdigest()
            if sha in hashes:
                continue
            ids = tokenizer(texts[index], return_tensors='pt').input_ids[0]
            if len(ids) <= length:
                continue
            offset = rng.randrange(len(ids)-length)
            samples.append(ids[offset:offset+length].clone())
            records.append({'document_index': index, 'text_sha256': sha, 'token_offset': offset})
            docs.add(index); hashes.add(sha)
            if len(samples) % 512 == 0:
                print('UNIQUE DATA', name, len(samples), count, flush=True)
        tokens = torch.stack(samples)
        if name == 'recovery':
            tokens = torch.cat([prefix, tokens], dim=0)
            records = original['samples'] + records
        assert len({r['document_index'] for r in records}) == len(records)
        assert len({r['text_sha256'] for r in records}) == len(records)
        path = directory/(name+'_tokens.pt')
        if path.exists():
            raise RuntimeError('Preserve existing token file')
        torch.save(tokens, path)
        groups[name] = {'token_path': str(path.relative_to(ROOT)), 'token_sha256': digest_tensor(tokens),
                        'file_sha256': digest(path), 'sequences': len(tokens), 'length': length,
                        'seed': seed, 'samples': records}
    assert not ({r['document_index'] for r in groups['recovery']['samples']} &
                {r['document_index'] for r in groups['confirmation']['samples']})
    result = {'created_utc': datetime.now(timezone.utc).isoformat(), 'complete': True,
              'excluded_known_document_ids': initial_docs, 'excluded_text_hashes': initial_hashes,
              'original_recovery_prefix': original['token_sha256'], 'groups': groups,
              'source_sha256': digest(Path(__file__)),
              'protocol_sha256': digest(ROOT/'validation/DIVERSE_RECOVERY_PROTOCOL.md'),
              'exclusion_sources_sha256': {str(p.relative_to(ROOT)): digest(p) for p in sources},
              'c4_shard_sha256': digest(CACHE/'c4/train.00000.json.gz')}
    destination.write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
    print('SEALED DATA', digest(destination), initial_docs, 'excluded documents', flush=True)


if __name__ == '__main__':
    main()

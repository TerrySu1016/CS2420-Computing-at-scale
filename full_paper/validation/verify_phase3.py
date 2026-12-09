"""Check the completed phase-3 experiment matrix and provenance on CPU."""
import hashlib,json,math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import torch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from ccpack.moderate import allocation,work_record
from validation.prepare_phase3 import DIRECTORY,digest
from validation.run_opt import digest_tensor


def main():
    path=ROOT/'validation/results/phase3.jsonl'
    rows=[json.loads(l) for l in path.read_text().splitlines()]
    good=[r for r in rows if r['status']=='completed']
    keys=[(r['config']['recipe'],r['config']['rho'],r['config']['dimension'],r['config']['seed']) for r in good]
    expected={('dense',1.,768,0)}
    for seed in range(3):
        expected|={(recipe,rho,768,seed) for recipe in ['uniform_cc','uniform_channel','tile_family_cc','tile_sensitive_cc'] for rho in [.875,.75]}
        expected|={('slicegpt',1.,dim,seed) for dim in [672,576,512]}
    assert len(good)==34 and len(set(keys))==34 and set(keys)==expected
    dense=next(r for r in good if r['config']['recipe']=='dense')
    hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    hold_info=json.loads((ROOT/hold['sample_manifest']).read_text())
    assert digest_tensor(torch.load(ROOT/hold['token_path'],weights_only=True))==hold['token_sha256']
    assert len({x['document_index'] for x in hold_info['samples']})==64
    assert len({x['text_sha256'] for x in hold_info['samples']})==64
    old=json.loads((ROOT/'.cache/proposalc/tokens/c4_seed17_n16_t2048.json').read_text())
    for name in ['document_index','text_sha256']:
        assert not {x[name] for x in old['samples']}&{x[name] for x in hold_info['samples']}
    cache={};sens={}
    for seed in range(3):
        p=DIRECTORY/f'cache_seed{seed}.json';cache[seed]=json.loads(p.read_text())
        assert cache[seed]['status']=='completed' and digest(ROOT/cache[seed]['moment_path'])==cache[seed]['moment_sha256']
        state=torch.load(ROOT/cache[seed]['moment_path'],map_location='cpu',weights_only=True)
        assert len(state['h'])==len(state['counts'])==72 and set(state['counts'].values())=={128*2048}
        del state
        sens[seed]=json.loads((DIRECTORY/f'sensitivity_seed{seed}.json').read_text())
        assert len(sens[seed]['values'])==48 and all(math.isfinite(v) and v>=0 for v in sens[seed]['values'].values())
        cal=json.loads((ROOT/f'.cache/proposalc/tokens/c4_seed{seed}_n128_t2048.json').read_text())
        cal_tokens=torch.load(ROOT/f'.cache/proposalc/tokens/c4_seed{seed}_n128_t2048.pt',weights_only=True)
        assert digest_tensor(cal_tokens)==cache[seed]['calibration_sha256']==cal['token_sha256']
        assert sens[seed]['input_sha256']==digest_tensor(cal_tokens[:4])
        del cal_tokens
        for name in ['document_index','text_sha256']:
            assert not {x[name] for x in cal['samples']}&{x[name] for x in hold_info['samples']}
    assert len({c['calibration_sha256'] for c in cache.values()})==3
    for r in good:
        c=r['config'];seed=c['seed'];recipe=c['recipe']
        assert r['heldout_sha256']==hold['token_sha256'] and r['validation_sha256']==dense['validation_sha256']
        assert r['calibration_sha256']==cache[seed]['calibration_sha256']
        for name,n,tokens in [('validation',122,249734),('c4_heldout',64,131008)]:
            q=r[name];assert q['windows']==n and q['scored_tokens']==tokens and math.isfinite(q['ppl'])
            assert math.isclose(math.exp(sum(q['window_nll'])/n),q['ppl'],rel_tol=1e-10)
        if recipe in ['dense','slicegpt']:continue
        h=r['hardware'];rho=c['rho'];assert h['value_slot_ratio']==rho and len(r['layers'])==72
        assert r['moment_sha256']==cache[seed]['moment_sha256']
        assert r['ria_partition_manifest_sha256']==digest(DIRECTORY/f'cache_seed{seed}.json')
        if recipe=='tile_sensitive_cc':
            assert r['sensitivity_manifest_sha256']==digest(DIRECTORY/f'sensitivity_seed{seed}.json')
        expected_counts=allocation(recipe,rho,sens[seed]['values'])
        assert r['allocation']==expected_counts
        reference=work_record(expected_counts,'channel' if recipe=='uniform_channel' else 'cc')
        for key in ['tiles','value_bits','selector_bits','map_bits','group_size_flag_bits']:
            assert h[key]==reference[key]
        if recipe.startswith('tile_'):assert h['tiles']==(4536 if rho==.875 else 3888)
        else:assert h['tiles']==(4968 if rho==.875 else 4176)
        for layer in r['layers']:
            assert layer['groups']==expected_counts[layer['key']]
            assert layer['retained_values']==layer['shape'][0]*layer['groups']
        checked=sum(q['reference_execution_checked'] for q in r['layers'])
        assert checked==(72 if recipe=='uniform_channel' else 1)
        if recipe=='uniform_channel':
            assert r['parameters']==r['dense_parameters']-int(84934656*(1-rho))
    for r in good:
        if r['config']['recipe']=='slicegpt':
            h=r['hardware'];block={n:s for n,s in h['shapes'].items() if '.layers.' in n}
            assert len(block)==96
            assert sum(math.ceil(m/128)*math.ceil(n/128) for m,n in block.values())==h['tiles']
            assert h['head_tiles']==2358 and h['shortcut_tiles']>0
    graph_path=ROOT/'validation/results/phase3_graph_channel.jsonl'
    graph_rows=[json.loads(l) for l in graph_path.read_text().splitlines()]
    graphs=[r for r in graph_rows if r['status']=='completed']
    graph_keys={(r['config']['rho'],r['config']['dimension'],r['config']['seed']) for r in graphs}
    assert len(graphs)==6 and graph_keys=={(rho,width,seed) for rho,width in [(.875,2496),(.75,1920)] for seed in range(3)}
    for r in graphs:
        c=r['config'];seed=c['seed'];width=c['dimension'];rho=c['rho'];h=r['hardware']
        assert r['heldout_sha256']==hold['token_sha256'] and r['validation_sha256']==dense['validation_sha256']
        assert r['calibration_sha256']==cache[seed]['calibration_sha256'] and r['moment_sha256']==cache[seed]['moment_sha256']
        for name,n,tokens in [('validation',122,249734),('c4_heldout',64,131008)]:
            q=r[name];assert q['windows']==n and q['scored_tokens']==tokens and math.isfinite(q['ppl'])
            assert math.isclose(math.exp(sum(q['window_nll'])/n),q['ppl'],rel_tol=1e-10)
        assert len(r['layers'])==12 and all(q['graph_equivalence_checked'] and q['retained_hidden']==width for q in r['layers'])
        assert len(h['shapes'])==72 and h['value_slot_ratio']==rho and h['selector_bits']==0 and not h['runtime_gather']
        assert sum(m*n for m,n in h['shapes'].values())==int(84934656*rho)
        assert sum(math.ceil(m/128)*math.ceil(n/128) for m,n in h['shapes'].values())==h['tiles']=={.875:4608,.75:3888}[rho]
        assert r['parameters']==r['dense_parameters']-int(84934656*(1-rho))-12*(3072-width)
    for r in good+graphs:
        for name,sha in r['code_sha256'].items():
            snapshot=ROOT/'validation/source_snapshots'/(sha+Path(name).suffix)
            assert digest(snapshot)==sha
    root=ET.parse(ROOT/'validation/results/phase3_tests.xml').getroot()
    suites=[root] if root.tag=='testsuite' else list(root)
    assert sum(int(s.attrib['tests']) for s in suites)==25
    assert all(int(s.attrib['failures'])==int(s.attrib['errors'])==0 for s in suites)
    result={'passed':True,'complete_model_runs':40,'original_matrix_runs':34,'graph_addendum_runs':6,
            'retained_failed_attempts':len(rows)+len(graph_rows)-40,'tests':25,
            'ledger_sha256':digest(path),'holdout_sha256':hold['token_sha256'],
            'graph_ledger_sha256':digest(graph_path),
            'calibration_sha256':{str(s):cache[s]['calibration_sha256'] for s in range(3)}}
    (ROOT/'validation/results/phase3_consistency.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))


if __name__=='__main__':main()

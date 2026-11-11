import copy
import pytest
from validation.confirmed_task_items import task_items
from validation.paired_inference import paired_interval


def example():
    return {'status': 'completed', 'task_manifest_sha256': 'manifest', 'versions': {'lm-eval': '0.4.4'},
            'result': {'n-shot': {'test': 0}, 'results': {'test': {'acc,none': .5}}, 'samples': {'test': [
                {'doc_id': i, 'doc_hash': f'doc{i}', 'prompt_hash': f'prompt{i}', 'target_hash': f'target{i}', 'acc': i % 2}
                for i in range(4)]}}}


def extract(record):
    return task_items(record, 'test', metric='acc', expected_count=4, task_manifest_sha256='manifest')


def test_order_is_canonical_and_matches_reported_accuracy():
    record = example()
    record['result']['samples']['test'].reverse()
    ids, values = extract(record)
    assert [x[0] for x in ids] == [0, 1, 2, 3]
    assert values.tolist() == [0, 1, 0, 1]


@pytest.mark.parametrize('change', ['subset', 'duplicate', 'fewshot', 'aggregate'])
def test_reject_incomplete_or_changed_protocol(change):
    record = example()
    if change == 'subset':
        record['result']['samples']['test'].pop()
    elif change == 'duplicate':
        record['result']['samples']['test'][3]['doc_id'] = 2
    elif change == 'fewshot':
        record['result']['n-shot']['test'] = 1
    else:
        record['result']['results']['test']['acc,none'] = .75
    with pytest.raises(ValueError):
        extract(record)


def test_prompt_change_cannot_be_mistaken_for_a_paired_comparison():
    first, second = example(), example()
    second['result']['samples']['test'][1]['prompt_hash'] = 'changed_prompt'
    ids_a, a = extract(first)
    ids_b, b = extract(second)
    with pytest.raises(ValueError, match='identities'):
        paired_interval(a[None], b[None], candidate_ids=ids_a, reference_ids=ids_b,
                        seed_ids=[5], family_size=1, replicates=1000, scale='accuracy', unit='benchmark_item')

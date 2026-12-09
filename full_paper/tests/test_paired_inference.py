import numpy as np
import pytest
from validation.paired_inference import paired_interval


def run(a, b, **kwargs):
    return paired_interval(a, b, candidate_ids=list(range(a.shape[1])),
                           reference_ids=list(range(a.shape[1])),
                           seed_ids=list(range(a.shape[0])), family_size=1,
                           replicates=1000, **kwargs)


def test_known_log_ppl_shift_and_exact_pairing():
    a = np.arange(60, dtype=float).reshape(3, 20) / 10
    r = run(a + np.log(1.1), a)
    assert r['ppl_geometric_mean_ratio'] == pytest.approx(1.1)
    assert r['ppl_ratio_nominal_95_interval'] == pytest.approx([1.1, 1.1])
    zero = run(a, a)
    assert zero['nominal_95_percentile_interval'] == [0., 0.]


def test_duplicating_pipeline_does_not_fake_more_independent_documents():
    rng = np.random.default_rng(41)
    a, b = rng.normal(size=(1, 20)), rng.normal(size=(1, 20))
    single = run(a, b)
    repeated = run(np.repeat(a, 3, axis=0), np.repeat(b, 3, axis=0))
    assert repeated['nominal_95_percentile_interval'] == pytest.approx(single['nominal_95_percentile_interval'])
    assert repeated['population_of_pipeline_seeds_inference'] is False


def test_pipelines_resample_same_items_and_spread_is_preserved():
    a = np.array([[1, 0, 1, 0], [0, 1, 0, 1]], dtype=float)
    b = 1 - a
    r = run(a, b, scale='accuracy', unit='benchmark_item')
    assert r['nominal_95_percentile_interval'] == [0., 0.]
    assert r['per_pipeline_nominal_95_document_or_item_intervals'][0][0] < 0


def test_multiplicity_interval_widens():
    a = np.random.default_rng(1).normal(size=(3, 40))
    options = dict(candidate_ids=list(range(40)), reference_ids=list(range(40)), seed_ids=[5, 6, 7], replicates=5000)
    small = paired_interval(a, a * 0, family_size=1, **options)
    large = paired_interval(a, a * 0, family_size=4, **options)
    assert large['bonferroni_family_95_percentile_interval'][0] <= small['bonferroni_family_95_percentile_interval'][0]
    assert large['bonferroni_family_95_percentile_interval'][1] >= small['bonferroni_family_95_percentile_interval'][1]


def test_reject_reordered_or_nonindependent_units_and_nonbinary_accuracy():
    a = np.ones((1, 4))
    with pytest.raises(ValueError, match='identities'):
        paired_interval(a, a, candidate_ids=[0, 1, 2, 3], reference_ids=[1, 0, 2, 3], seed_ids=[5], family_size=1)
    with pytest.raises(ValueError, match='Only'):
        run(a, a, unit='window')
    with pytest.raises(ValueError, match='binary'):
        run(a * .5, a, scale='accuracy', unit='benchmark_item')

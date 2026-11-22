import copy
import pytest
from cluster.gcp.run_campaign import controls_ready
from ccpack.nm_assignment import CONTROLS


def test_control_characterization_does_not_promote_failed_candidates():
    records = []
    for index in (0, 4):
        records.append({'status':'completed', 'config':{'model_index':index, 'samples':128,
            'length':2048,'seed':11,'width':4,'smoke':False},'source_sha256':{'a':'b'},
            'methods':{m:{'status':'completed','relative_ppl_increase':{
                'wikitext_validation':.03,'c4_development':.02}} for m in CONTROLS}})
    assert controls_ready(records, {'a':'b'})
    bad = copy.deepcopy(records)
    bad[1]['methods'][CONTROLS[0]]['relative_ppl_increase']['c4_development'] = .11
    with pytest.raises(ValueError):
        controls_ready(bad, {'a':'b'})
    bad = copy.deepcopy(records)
    bad[0]['config']['smoke'] = True
    with pytest.raises(ValueError):
        controls_ready(bad, {'a':'b'})
    with pytest.raises(ValueError):
        controls_ready(records, {'a':'changed'})
    with pytest.raises(ValueError):
        controls_ready([records[0], records[0]], {'a':'b'})

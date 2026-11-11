import pytest
from hardware.aperiodic_schedule import schedule
from hardware.uniform_issue_schedule import uniform_schedule

@pytest.mark.parametrize('columns,arity,bandwidth',[(4,1,3),(5,2,5),(128,1,64),(128,2,128),(64,1,128)])
@pytest.mark.parametrize('tokens',[1,2,7,33,128,2048])
def test_closed_form_matches_independent_event_scheduler(columns,arity,bandwidth,tokens):
    reference=schedule([arity]*columns,17,tokens,bandwidth)
    actual=uniform_schedule(columns,arity,17,tokens,bandwidth)
    assert all(reference[k]==v for k,v in actual.items())

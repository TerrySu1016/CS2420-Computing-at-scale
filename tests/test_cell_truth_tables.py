import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'hardware'))
from cell_truth_tables import truth_normalized_models, parse_expression, evaluate_expression
from postroute_connectivity import certify_connectivity
from test_postroute_connectivity import LIB, designs


def test_truth_tables_accept_algebraic_drive_variants_and_reject_fault():
    library = LIB.replace('module AND_X4(A,B,Z); input A,B; output Z; assign Z=A&B;',
        'module AND_X4(A,B,Z); input A,B; output Z; wire temp; assign temp=B&A; assign Z=~~temp;')
    gold, gate = designs()
    models = truth_normalized_models(library)
    assert certify_connectivity(gold, gate, models)['certified']
    gate['cells']['and']['connections']['B'] = ['0']
    assert not certify_connectivity(gold, gate, models)['certified']


def test_four_state_cases_prevent_boolean_only_false_equivalence():
    def value(expression, **nets):
        return evaluate_expression(parse_expression(expression), nets.__getitem__)
    assert value('A & B', A=0, B=3) == 0
    assert value('A | B', A=1, B=2) == 1
    assert value('A ^ B', A=1, B=3) == 2
    assert value('~A', A=3) == 2
    assert value('S ? A : B', S=2, A=1, B=1) == 1
    assert value('(S & A) | (~S & B)', S=2, A=1, B=1) == 2

import copy
import pytest
from hardware.postroute_connectivity import library_models, certify_connectivity

LIB = '''
module BUF_X1(A,Z); input A; wire A; output Z; wire Z; assign Z=A; endmodule
module BUF_X4(A,Z); input A; wire A; output Z; wire Z; assign Z=A; endmodule
module AND_X1(A,B,Z); input A,B; output Z; assign Z=A&B; endmodule
module AND_X4(A,B,Z); input A,B; output Z; assign Z=A&B; endmodule
module INV_X1(A,Z); input A; output Z; assign Z=~A; endmodule
module DFF_X1(D,CK,Q); input D,CK; output reg Q; always @(posedge CK) Q<=D; endmodule
module DFF_X4(D,CK,Q); input D,CK; output reg Q; always @(posedge CK) Q<=D; endmodule
module DFFN_X1(D,CK,Q); input D,CK; output reg Q; always @(negedge CK) Q<=D; endmodule
'''


def cell(kind, connections, outputs):
    return {'type': kind, 'parameters': {}, 'connections': {k: [v] for k, v in connections.items()},
            'port_directions': {k: 'output' if k in outputs else 'input' for k in connections}}


def designs():
    gold = {'ports': {'a': {'direction': 'input', 'bits': [1]}, 'clk': {'direction': 'input', 'bits': [2]},
                      'q': {'direction': 'output', 'bits': [4]}}, 'cells': {
        'and': cell('AND_X1', {'A': 1, 'B': 4, 'Z': 3}, ['Z']),
        'ff': cell('DFF_X1', {'D': 3, 'CK': 2, 'Q': 4}, ['Q'])}}
    gate = copy.deepcopy(gold)
    gate['cells']['and']['type'] = 'AND_X4'
    gate['cells']['ff']['type'] = 'DFF_X4'
    gate['cells']['ff']['connections']['D'] = [5]
    gate['cells']['ff']['connections']['CK'] = [6]
    gate['cells']['hold_buffer'] = cell('BUF_X4', {'A': 3, 'Z': 5}, ['Z'])
    gate['cells']['clock_buffer'] = cell('BUF_X1', {'A': 2, 'Z': 6}, ['Z'])
    return gold, gate


def test_drive_changes_and_clock_hold_buffers_are_certified():
    gold, gate = designs()
    result = certify_connectivity(gold, gate, library_models(LIB))
    assert result['certified'] and result['sequential_input_pins'] == 2


@pytest.mark.parametrize('mutation', ['data_inversion', 'clock_inversion', 'clock_edge', 'wrong_input'])
def test_independent_logic_faults_fail_certificate(mutation):
    gold, gate = designs()
    if mutation == 'data_inversion':
        gate['cells']['hold_buffer']['type'] = 'INV_X1'
    elif mutation == 'clock_inversion':
        gate['cells']['clock_buffer']['type'] = 'INV_X1'
    elif mutation == 'clock_edge':
        gate['cells']['ff']['type'] = 'DFFN_X1'
    else:
        gate['cells']['and']['connections']['B'] = ['0']
    assert not certify_connectivity(gold, gate, library_models(LIB))['certified']

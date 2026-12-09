"""Independently validate all generated four-state tables in Icarus Verilog."""
import json, subprocess, time
from pathlib import Path
from run_fp_mac import ROOT, run, sha
from cell_truth_tables import truth_normalized_models

out = ROOT / 'validation/results/cell_truth_table_simulation'
if out.exists():
    raise RuntimeError('Preserve truth-table cross-check')
out.mkdir()
library = ROOT / 'validation/results/hardware_frontend_v2/nangate_cells.v'
models = truth_normalized_models(library.read_text())
declarations, statements, records = [], [], []
for index, (name, model) in enumerate(models.items()):
    if model['sequential']:
        continue
    _, inputs, outputs = model['body']
    if not inputs or not outputs:
        continue
    count = 4 ** len(inputs)
    memory = out / (name + '.mem')
    memory.write_text('\n'.join(''.join('01xz'[table[i]] for pin, table in reversed(outputs))
                               for i in range(count)) + '\n')
    ni, no = len(inputs), len(outputs)
    declarations += [f'reg [{ni-1}:0] in_{index}; wire [{no-1}:0] out_{index};',
                     f'reg [{no-1}:0] expected_{index} [0:{count-1}];',
                     f'{name} dut_{index} (' + ','.join([f'.{pin}(in_{index}[{i}])' for i, pin in enumerate(inputs)] +
                          [f'.{pin}(out_{index}[{i}])' for i, (pin, _) in enumerate(outputs)]) + ');']
    statements += [f'$readmemb("{memory}", expected_{index});', f'for (row=0;row<{count};row=row+1) begin']
    for i in range(ni):
        statements.append(f'in_{index}[{i}] = four_state((row >> {2*(ni-i-1)}) & 3);')
    statements += ['#1;', f'if (out_{index} !== expected_{index}[row]) begin',
                   f'$display("FAIL {name} row=%d observed=%b expected=%b",row,out_{index},expected_{index}[row]); $fatal(1); end',
                   'end']
    records.append({'cell': name, 'inputs': list(inputs), 'outputs': [p for p, _ in outputs],
                    'combinations': count, 'expected_sha256': sha(memory)})
tb = out / 'tb.sv'
tb.write_text('module tb;\ninteger row;\nfunction four_state(input integer value);\n'
    "case(value) 0:four_state=1'b0;1:four_state=1'b1;2:four_state=1'bx;3:four_state=1'bz;endcase\nendfunction\n" +
    '\n'.join(declarations) + '\ninitial begin\n' + '\n'.join(statements) +
    f'\n$display("PASS cells={len(records)} combinations={sum(r["combinations"] for r in records)}"); $finish; end\nendmodule\n')
start = time.time()
run(['iverilog', '-g2012', '-s', 'tb', '-o', out / 'sim.vvp', library, tb], out / 'compile.log', timeout=120)
run(['vvp', out / 'sim.vvp'], out / 'simulate.log', timeout=120)
expected = f'PASS cells={len(records)} combinations={sum(r["combinations"] for r in records)}'
assert expected in (out / 'simulate.log').read_text()
record = {'status': 'passed', 'source_sha256': {str(p.relative_to(ROOT)): sha(p) for p in
          [Path(__file__), ROOT / 'hardware/cell_truth_tables.py', ROOT / 'hardware/postroute_connectivity.py']},
          'functional_library_sha256': sha(library), 'testbench_sha256': sha(tb), 'records': records,
          'total_cells': len(records), 'total_four_state_combinations': sum(r['combinations'] for r in records),
          'seconds': time.time() - start, 'scope': 'Independent Icarus evaluation of every combinational model table; no circuit quality/cost claim.'}
(out / 'record.json').write_text(json.dumps(record, indent=2) + '\n')
print('CELL TABLE SIMULATION', expected, flush=True)

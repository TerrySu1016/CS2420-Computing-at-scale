"""Read-only short cones for the first inconclusive connectivity certificate."""
import json
from pathlib import Path
from run_fp_mac import ROOT

base = Path('/tmp/proposalc_final_netlist_certificate_20261110/k1_a1')
result = {}
for label in ['gold', 'gate']:
    module = json.loads((base / (label + '.json')).read_text())['modules']['fp16_ws_tile']
    drivers = {bit: (name, pin) for name, c in module['cells'].items()
               for pin, direction in c['port_directions'].items() if direction == 'output'
               for bit in c['connections'][pin]}
    ports = {bit: (name, i) for name, p in module['ports'].items() if p['direction'] == 'input'
             for i, bit in enumerate(p['bits'])}
    def cone(bit, depth):
        if bit in ports:
            return {'input': ports[bit]}
        if bit not in drivers:
            return {'constant_or_undriven': bit}
        name, output = drivers[bit]
        cell = module['cells'][name]
        return {'instance': name, 'type': cell['type'], 'output': output,
                'inputs': {pin: cone(cell['connections'][pin][0], depth - 1) if depth else cell['connections'][pin]
                           for pin, direction in cell['port_directions'].items() if direction == 'input'}}
    result[label] = {name: cone(module['cells'][name]['connections']['D'][0], 4)
                     for name in ['_242674_', '_244406_', '_244407_']}
path = ROOT / 'validation/results/final_netlist_certificate/k1_a1/diagnostic_cones.json'
assert not path.exists()
path.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2), flush=True)

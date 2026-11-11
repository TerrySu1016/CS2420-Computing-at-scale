"""Conservative exact connectivity certificate across buffer/drive changes.

This is an ideal, zero-delay sequential-logic comparison. It is not timing
signoff or a general-purpose equivalence solver. Inconclusive differences fail.
"""
import re


def library_models(text):
    text = re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)
    result = {}
    identity = '(A,Z);inputA;wireA;outputZ;wireZ;assignZ=A;'
    for match in re.finditer(r'\bmodule\s+(\w+)\s*(.*?)\bendmodule\b', text, re.S):
        name, body = match.groups()
        normalized = re.sub(r'\s+', '', body)
        result[name] = {'body': normalized, 'sequential': bool(re.search(r'\balways\b', body)),
                        'identity_buffer': normalized == identity}
    if not result:
        raise ValueError('No functional cell models parsed')
    return result


def certify_connectivity(gold, gate, models):
    """Compare every output and sequential input using exact interned expressions.

    Sequential cells must retain instance identity and exactly the same library
    behavior (drive variants with identical model bodies are allowed). Matching
    arbitrary states and all D/clock/reset inputs proves identical ideal traces.
    Only a cell whose complete functional model is exactly Z=A is bypassed.
    """
    pool = {}

    def intern(value):
        if value not in pool:
            pool[value] = len(pool)
        return pool[value]

    def describe(module):
        drivers, primary, states = {}, {}, {}
        cells = module['cells']
        ports = module['ports']
        for name, port in ports.items():
            if port['direction'] == 'input':
                for index, bit in enumerate(port['bits']):
                    if bit in primary:
                        raise ValueError('Aliased primary input ports are outside this certificate')
                    primary[bit] = intern(('input', name, index))
            elif port['direction'] != 'output':
                raise ValueError('Inout ports are unsupported')
        for name, cell in cells.items():
            if cell.get('parameters'):
                raise ValueError('Parameterized cells are unsupported')
            model = models[cell['type']]
            if model['sequential']:
                states[name] = model['body']
            for pin, direction in cell['port_directions'].items():
                if direction not in ['input', 'output']:
                    raise ValueError('Inout cell pins are unsupported')
                bits = cell['connections'][pin]
                if len(bits) != 1:
                    raise ValueError('Only scalar standard-cell pins are supported')
                if direction == 'output':
                    bit = bits[0]
                    if bit in drivers or bit in primary or not isinstance(bit, int):
                        raise ValueError('Ambiguous driver or driven constant')
                    drivers[bit] = (name, pin)
        memo, active = {}, set()

        def signal(bit):
            if bit in memo:
                return memo[bit]
            if isinstance(bit, str):
                if bit not in ['0', '1', 'x', 'z']:
                    raise ValueError('Unknown net constant')
                return intern(('constant', bit))
            if bit in primary:
                return primary[bit]
            if bit in active:
                raise ValueError('Combinational cycle')
            if bit not in drivers:
                raise ValueError('Undriven observable net')
            active.add(bit)
            name, pin = drivers[bit]
            cell = cells[name]
            model = models[cell['type']]
            if model['sequential']:
                value = intern(('state', name, model['body'], pin))
            elif model['identity_buffer']:
                assert pin == 'Z' and set(cell['connections']) == {'A', 'Z'}
                value = signal(cell['connections']['A'][0])
            else:
                inputs = tuple((p, signal(cell['connections'][p][0])) for p, direction in
                               sorted(cell['port_directions'].items()) if direction == 'input')
                value = intern(('combinational', model['body'], pin, inputs))
            active.remove(bit)
            memo[bit] = value
            return value

        outputs = {(name, index): signal(bit) for name, p in ports.items() if p['direction'] == 'output'
                   for index, bit in enumerate(p['bits'])}
        state_inputs = {(name, pin): signal(cell['connections'][pin][0]) for name, cell in cells.items()
                        if models[cell['type']]['sequential'] for pin, direction in cell['port_directions'].items()
                        if direction == 'input'}
        return {'ports': {k: (v['direction'], len(v['bits'])) for k, v in ports.items()},
                'states': states, 'outputs': outputs, 'state_inputs': state_inputs,
                'visited_driven_nets': len(memo), 'cells': len(cells)}

    left, right = describe(gold), describe(gate)
    mismatches = {}
    for field in ['ports', 'states', 'outputs', 'state_inputs']:
        keys = set(left[field]) | set(right[field])
        bad = [str(key) for key in keys if left[field].get(key) != right[field].get(key)]
        if bad:
            mismatches[field] = {'count': len(bad), 'first_examples': sorted(bad)[:20]}
    return {'certified': not mismatches, 'mismatches': mismatches,
            'sequential_cells': len(left['states']), 'output_bits': len(left['outputs']),
            'sequential_input_pins': len(left['state_inputs']), 'exact_expression_count': len(pool),
            'gold_cells': left['cells'], 'gate_cells': right['cells'],
            'scope': 'Exact ideal-zero-delay connectivity certificate with corresponding arbitrary state. Not timing, power or general equivalence.'}

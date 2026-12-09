"""Exact scalar four-state tables for the generated Nangate combinational models."""
import itertools
import re
from functools import lru_cache
from postroute_connectivity import library_models


def parse_expression(text):
    tokens = re.findall(r"1'[bhd][01xz]|[A-Za-z_][A-Za-z_0-9]*|[~&|^?:()]", text)
    if ''.join(tokens) != re.sub(r'\s+', '', text):
        raise ValueError('Unsupported scalar Verilog expression: ' + text)
    position = 0

    def atom():
        nonlocal position
        token = tokens[position]
        position += 1
        if token == '~':
            return ('~', atom())
        if token == '(':
            result = expression()
            assert tokens[position] == ')'
            position += 1
            return result
        if re.fullmatch(r"1'[bhd][01xz]", token):
            return ('const', {'0': 0, '1': 1, 'x': 2, 'z': 3}[token[-1]])
        if re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', token):
            return ('net', token)
        raise ValueError('Unexpected expression token: ' + token)

    precedence = {'|': 1, '^': 2, '&': 3}
    def binary(minimum):
        nonlocal position
        result = atom()
        while position < len(tokens) and precedence.get(tokens[position], 0) >= minimum:
            operator = tokens[position]
            position += 1
            result = (operator, result, binary(precedence[operator] + 1))
        return result

    def expression():
        nonlocal position
        result = binary(1)
        if position < len(tokens) and tokens[position] == '?':
            position += 1
            yes = expression()
            assert tokens[position] == ':'
            position += 1
            result = ('?', result, yes, expression())
        return result

    result = expression()
    if position != len(tokens):
        raise ValueError('Unconsumed expression tokens')
    return result


def evaluate_expression(node, net):
    operator = node[0]
    if operator == 'net':
        return net(node[1])
    if operator == 'const':
        return node[1]
    values = [evaluate_expression(child, net) for child in node[1:]]
    if operator == '~':
        return 1 - values[0] if values[0] < 2 else 2
    if operator == '&':
        return 0 if 0 in values else 1 if values == [1, 1] else 2
    if operator == '|':
        return 1 if 1 in values else 0 if values == [0, 0] else 2
    if operator == '^':
        return values[0] ^ values[1] if max(values) < 2 else 2
    if operator == '?':
        condition, yes, no = values
        return yes if condition == 1 else no if condition == 0 else yes if yes == no else 2
    raise ValueError(operator)


@lru_cache(maxsize=None)
def truth_signature(body):
    def declarations(kind):
        names = []
        for part in re.findall(r'\b' + kind + r'\s+([^;]+);', body):
            names.extend(part.replace('wire ', '').split(','))
        names = sorted(name.strip() for name in names)
        if not all(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', name) for name in names):
            raise ValueError('Unsupported cell declaration')
        return names
    inputs, outputs = declarations('input'), declarations('output')
    if len(inputs) > 6:
        raise ValueError('Truth-table limit exceeded')
    assignments = {name: parse_expression(expr) for name, expr in re.findall(r'\bassign\s+(\w+)\s*=\s*([^;]+);', body)}
    tables = {name: [] for name in outputs}
    for values in itertools.product(range(4), repeat=len(inputs)):
        memo = dict(zip(inputs, values))
        active = set()
        def net(name):
            if name not in memo:
                if name in active:
                    raise ValueError('Combinational model loop')
                active.add(name)
                memo[name] = evaluate_expression(assignments[name], net)
                active.remove(name)
            return memo[name]
        for output in outputs:
            tables[output].append(net(output))
    return ('four_state_table', tuple(inputs), tuple((name, bytes(table)) for name, table in tables.items()))


def truth_normalized_models(text):
    models = library_models(text)
    clean = re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)
    for name, body in re.findall(r'\bmodule\s+(\w+)\s*(.*?)\bendmodule\b', clean, re.S):
        if not models[name]['sequential']:
            models[name]['body'] = truth_signature(body)
    return models

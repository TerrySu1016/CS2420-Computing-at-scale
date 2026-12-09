"""The new control runner must preserve the frozen pilot's numerical update."""
import ast
from pathlib import Path

class Normalize(ast.NodeTransformer):
    def visit_Expr(self,node):
        if isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=='print':
            return None
        return self.generic_visit(node)

def loop(path):
    tree=ast.parse(Path(path).read_text())
    found=[n for n in ast.walk(tree) if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='step']
    assert len(found)==1
    node=found[0]
    node.iter=ast.parse('range(FIXED_UPDATE_LIMIT)',mode='eval').body
    return ast.dump(Normalize().visit(node),include_attributes=False)

def test_control_and_pilot_numerical_loops_match():
    assert loop('validation/run_context_recovery.py')==loop('validation/run_context_controls.py')

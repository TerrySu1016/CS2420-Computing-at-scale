"""Read-only instrumentation of the pinned SparseGPT kernel's selected mask.

Exactly three observer statements are inserted. Weight arithmetic and pruning
decisions are untouched; tests compare the resulting weights bit for bit.
"""
import ast
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def audited_sparsegpt_class():
    source = Path(__file__).resolve().parents[1] / 'validation/vendor/sparsegpt/sparsegpt.py'
    tree = ast.parse(source.read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'SparseGPT')
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'fasterprune')
    outer = next(n for n in method.body if isinstance(n, ast.For) and isinstance(n.target, ast.Name)
                 and n.target.id == 'i1')
    allocation = ast.parse('recorded_keep = torch.empty_like(W, dtype=torch.bool)').body[0]
    method.body.insert(method.body.index(outer), allocation)
    write = next(n for n in outer.body if isinstance(n, ast.Assign)
                 and isinstance(n.value, ast.Name) and n.value.id == 'Q1')
    outer.body.insert(outer.body.index(write)+1,
                      ast.parse('recorded_keep[:, i1:i2] = ~mask1').body[0])
    method.body.append(ast.parse('self.recorded_keep = recorded_keep').body[0])
    namespace = {'__file__': str(source)}
    exec(compile(ast.fix_missing_locations(tree), str(source) + ':mask_observer', 'exec'), namespace)
    return namespace['SparseGPT']

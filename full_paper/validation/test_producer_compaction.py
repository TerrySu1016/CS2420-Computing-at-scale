"""Independent small-map tests; no GPU allocation or model downloads."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from ccpack.core import PackedMatrix
from ccpack.producer_compaction import compact_packed, compact_ffn


class CompactionTests(unittest.TestCase):
    def test_removed_member_and_reordered_selectors(self):
        p = PackedMatrix(np.array([[2., 3., 4.], [5., 6., 7.]]),
                         np.array([[1, 0, 0], [1, 1, 0]], dtype=np.int32),
                         [[3, 1], [4, 0], [2]], 5)
        c, used = compact_packed(p)
        self.assertEqual(used.tolist(), [0, 1, 2, 4])
        self.assertEqual(c.groups, [[1], [3, 0], [2]])
        self.assertEqual(c.selectors.tolist(), [[0, 0, 0], [0, 1, 0]])
        x = np.random.default_rng(2).normal(size=(5, 7))
        np.testing.assert_allclose(c.matmul(x[used]), p.dense() @ x, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(c.tiled_matmul(x[used], 1, 2), p.matmul(x), rtol=1e-12, atol=1e-12)

    def test_no_removable_producer_and_selected_zero(self):
        p = PackedMatrix(np.array([[0., 3.], [4., 5.]]),
                         np.array([[0, 0], [1, 0]], dtype=np.int32), [[0, 2], [1]], 3)
        c, used = compact_packed(p)
        np.testing.assert_array_equal(used, np.arange(3))
        self.assertEqual(c.groups, p.groups)

    def test_empty_cells_rejected(self):
        p = PackedMatrix(np.zeros((1, 1)), np.array([[-1]]), [[0, 1]], 2)
        with self.assertRaises(ValueError):
            compact_packed(p)

    def test_physical_relu_graph(self):
        torch.manual_seed(6)
        class Block(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.fc1 = torch.nn.Linear(4, 6)
                self.fc2 = torch.nn.Linear(6, 4)
                self.activation_fn = torch.relu
        b = Block()
        keep = torch.zeros((4, 6), dtype=torch.bool)
        keep[:, [1, 2, 4]] = True
        with torch.no_grad():
            b.fc2.weight[~keep] = 0
        x = torch.randn(17, 4)
        before = b.fc2(b.activation_fn(b.fc1(x)))
        record = compact_ffn(b, [[0, 1], [2, 3], [4, 5]], keep)
        self.assertEqual(b.fc1.out_features, 3)
        self.assertEqual(b.fc2.in_features, 3)
        self.assertEqual(record['removed_producers'], 3)
        torch.testing.assert_close(b.fc2(b.activation_fn(b.fc1(x))), before)

    def test_malformed_support_rejected(self):
        class Block:
            fc1 = torch.nn.Linear(2, 4)
            fc2 = torch.nn.Linear(4, 2)
            activation_fn = staticmethod(torch.relu)
        with self.assertRaises(ValueError):
            compact_ffn(Block(), [[0, 1], [2, 3]], torch.ones((2, 4), dtype=torch.bool))


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(CompactionTests))
    (ROOT / 'validation/results/producer_compaction_unit.json').write_text(
        json.dumps({'passed': result.wasSuccessful(), 'tests_run': result.testsRun,
                    'failures': len(result.failures), 'errors': len(result.errors)}))
    if not result.wasSuccessful():
        raise SystemExit(1)

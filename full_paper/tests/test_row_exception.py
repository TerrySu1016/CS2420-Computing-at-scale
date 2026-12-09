import itertools
import unittest
import torch
from ccpack.row_exception import isolated_pair_costs, row_exception_mask


class RowExceptionTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(291)
        self.w = torch.randn(8, 6, dtype=torch.float64)
        x = torch.randn(19, 6, dtype=torch.float64)
        self.h = x.T @ x / len(x)
        self.groups = [[0, 1], [2, 3], [4], [5]]

    def test_pair_cost_against_direct_one_variable_solve(self):
        pairs, cost = isolated_pair_costs(self.w, self.h, self.groups)
        g = self.h + 0.01 * self.h.diag().mean() * torch.eye(6)
        for p, (a, b) in enumerate(pairs.tolist()):
            sub = g[[a, b]][:, [a, b]]
            for row in range(8):
                w = self.w[row, [a, b]]
                for retained in (0, 1):
                    fitted = torch.zeros(2, dtype=torch.float64)
                    fitted[retained] = (sub @ w)[retained] / sub[retained, retained]
                    direct = (fitted-w) @ sub @ (fitted-w)
                    torch.testing.assert_close(cost[row, p, retained], direct)

    def test_one_exception_is_exhaustive_optimum_and_mask_is_feasible(self):
        pairs, cost = isolated_pair_costs(self.w, self.h, self.groups)
        keep, free, audit = row_exception_mask(self.w, self.h, self.groups, k=8, exceptions=1)
        objectives = []
        for row in range(8):
            other = [i for i in range(8) if i != row]
            objectives.append(float(cost[other].sum(0).min(-1).values.sum() + cost[row].min(-1).values.sum()))
        self.assertAlmostEqual(audit['isolated_pair_proxy'], min(objectives), places=10)
        self.assertEqual(int(free.sum()), 1)
        self.assertTrue(torch.all(keep.sum(1) == 4))
        self.assertTrue(torch.all(keep[~free] == keep[~free][0]))
        for a, b in pairs:
            self.assertTrue(torch.all(keep[:, [a, b]].sum(1) == 1))

    def test_nested_greedy_budgets_and_endpoints(self):
        previous = float('inf')
        previous_free = torch.zeros(8, dtype=torch.bool)
        for e in range(9):
            keep, free, audit = row_exception_mask(self.w, self.h, self.groups, k=8, exceptions=e)
            self.assertLessEqual(audit['isolated_pair_proxy'], previous + 1e-10)
            self.assertTrue(torch.all(free[previous_free]))
            previous, previous_free = audit['isolated_pair_proxy'], free
            if e == 0:
                self.assertAlmostEqual(previous, audit['strict_shared_proxy'])
            if e == 8:
                self.assertAlmostEqual(previous, audit['independent_proxy'])
                self.assertEqual(audit['logical_selector_count_ratio'], 1)

    def test_no_pairs_and_invalid_inputs(self):
        keep, _, audit = row_exception_mask(self.w, self.h, [[i] for i in range(6)], exceptions=2)
        self.assertTrue(keep.all())
        self.assertEqual(audit['selector_bits'], 0)
        with self.assertRaises(ValueError):
            row_exception_mask(self.w, self.h, self.groups, exceptions=9)


if __name__ == '__main__':
    unittest.main()

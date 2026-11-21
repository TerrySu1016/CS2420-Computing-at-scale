import unittest
import torch
from ccpack.chain_cc import chain_indices, nested_four_blocks, packed_chain_reference, drop_one_ls


class ChainTests(unittest.TestCase):
    def test_every_deletion_uses_two_neighbor_candidates(self):
        for width in (2, 4, 8):
            blocks = torch.arange(width).reshape(1, width)
            deleted = torch.arange(width).reshape(width, 1)
            selected = chain_indices(blocks, deleted)
            for row in range(width):
                self.assertEqual(selected[row, 0].tolist(), [j for j in range(width) if j != row])
                for lane, index in enumerate(selected[row, 0].tolist()):
                    self.assertIn(index, (lane, lane+1))

    def test_nested_family_contains_original_supports_and_reference(self):
        groups = [[0, 7], [3], [4], [1, 6], [2], [5]]
        blocks = nested_four_blocks(groups, 8, 'cpu')
        torch.manual_seed(18)
        w, x = torch.randn(4, 8, dtype=torch.float64), torch.randn(5, 8, dtype=torch.float64)
        for drop in range(4):
            keep = torch.ones_like(w, dtype=torch.bool)
            keep[:, blocks[:, drop]] = False
            masked = w*keep
            y = packed_chain_reference(masked, keep, blocks, x)
            torch.testing.assert_close(y, x@masked.T)
        self.assertEqual(blocks[:, 0].tolist(), [0, 1])
        self.assertEqual(blocks[:, -1].tolist(), [7, 6])

    def test_two_fit_rollbacks_and_kkt(self):
        torch.manual_seed(38)
        w, x = torch.randn(8, 12), torch.randn(37, 12)
        h = x.T@x/len(x)
        blocks = torch.arange(12).reshape(3, 4)
        result, keep, audit = drop_one_ls(w, h, blocks)
        self.assertTrue(torch.all(keep.sum(1) == 9))
        self.assertTrue(torch.all((~keep[:, blocks]).sum(-1) == 1))
        self.assertLessEqual(audit['anchored_after'], audit['anchored_before']+1e-5)
        self.assertLess(audit['first_fit']['kept_kkt_relative_residual'], 1e-5)
        self.assertLess(audit['second_fit']['kept_kkt_relative_residual'], 1e-5)
        torch.testing.assert_close(packed_chain_reference(result, keep, blocks, x), x@result.T)


if __name__ == '__main__':
    unittest.main()

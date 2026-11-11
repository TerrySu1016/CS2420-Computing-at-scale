"""Independent rectangular-design oracle for the new target-aware solver."""
import torch
from ccpack.trajectory_ls import affine_target_ls


def test_affine_target_matches_augmented_design():
    torch.manual_seed(242091)
    x = torch.randn(137, 11, dtype=torch.float64) + 2
    y = torch.randn(137, 4, dtype=torch.float64) + x[:, :4] * .8
    anchor = torch.randn(4, 11, dtype=torch.float64)
    keep = torch.ones_like(anchor, dtype=torch.bool)
    for row in range(4):
        keep[row, torch.tensor([row, row+4, row+7])] = False
    h, q = x.T@x/len(x), y.T@x/len(x)
    u, b, diag = affine_target_ls(anchor, h, q, x.mean(0), y.mean(0), keep)
    lam = .01 * h.diag().mean()
    for row in range(4):
        k = keep[row].nonzero().flatten()
        design = torch.cat([x[:, k], torch.ones(len(x), 1, dtype=x.dtype)], 1)
        penalty = torch.zeros(len(k), len(k)+1, dtype=x.dtype)
        penalty[:, :len(k)] = torch.eye(len(k), dtype=x.dtype)*(len(x)*lam).sqrt()
        target = torch.cat([y[:, row], anchor[row, k]*(len(x)*lam).sqrt()])
        expected = torch.linalg.lstsq(torch.cat([design, penalty]), target).solution
        torch.testing.assert_close(u[row, k], expected[:-1], rtol=1e-10, atol=1e-10)
        torch.testing.assert_close(b[row], expected[-1], rtol=1e-10, atol=1e-10)
    assert torch.all(u[~keep] == 0) and diag['kkt_relative'] < 1e-12


def test_dense_support_and_exact_teacher_identity():
    torch.manual_seed(19)
    x = torch.randn(97, 7, dtype=torch.float64) + .4
    w = torch.randn(3, 7, dtype=torch.float64)
    bias = torch.randn(3, dtype=torch.float64)
    y = x@w.T + bias
    out, b, _ = affine_target_ls(w, x.T@x/len(x), y.T@x/len(x),
                                x.mean(0), y.mean(0), torch.ones_like(w,dtype=torch.bool))
    torch.testing.assert_close(out, w, rtol=1e-11, atol=1e-11)
    torch.testing.assert_close(b, bias, rtol=1e-11, atol=1e-11)


def test_residual_capture_matches_pre_and_post_norm_block():
    from transformers import OPTConfig
    from transformers.models.opt.modeling_opt import OPTDecoderLayer
    from validation.run_trajectory_recovery import Capture
    for pre_norm in (True, False):
        cfg = OPTConfig(hidden_size=16, ffn_dim=32, num_attention_heads=4,
                        do_layer_norm_before=pre_norm, dropout=0., attention_dropout=0.)
        block = OPTDecoderLayer(cfg).eval()
        probe = torch.randn(1, 9, 16)
        capture = Capture(block)
        try:
            actual = block(probe)[0]
            summed = capture.values['y']+capture.values['residual']
            expected = summed if pre_norm else block.final_layer_norm(summed)
            torch.testing.assert_close(actual, expected.view_as(actual))
        finally:
            capture.close()

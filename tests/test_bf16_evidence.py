import hashlib
import torch
from ccpack.nm_assignment import projection_candidates, CONTROLS
from validation.cluster_scale.pilot import tensor_digest


def test_bf16_raw_hash_preserves_all_bits_and_legacy_hashes():
    x = torch.tensor([[1., -2.], [3.25, 0.]])
    assert tensor_digest(x) == hashlib.sha256(x.numpy().tobytes()).hexdigest()
    b = x.to(torch.bfloat16)
    expected = hashlib.sha256(b.view(torch.int16).numpy().tobytes()).hexdigest()
    assert tensor_digest(b) == expected
    assert tensor_digest(b[:, :1]) == tensor_digest(b[:, :1].contiguous())


def test_bf16_projection_fits_preserve_support_and_dtype():
    torch.manual_seed(31)
    w = torch.randn(3, 8).to(torch.bfloat16)
    x = torch.randn(64, 8)
    h = x.T@x / len(x)
    for _, fitted, keep, detail in projection_candidates(w, h, CONTROLS):
        assert fitted.dtype == torch.bfloat16
        assert torch.isfinite(fitted).all()
        assert torch.all(keep.sum(1) == 6)
        assert torch.all(fitted[~keep] == 0)
        assert detail['fits'] == 1

"""An intermediate deployment evaluation must not change later optimization."""
import copy
import torch
from validation.run_diverse_recovery import deployment_view


def test_midpoint_preserves_fp32_optimizer_and_dropout_trajectory():
    torch.manual_seed(314)
    original = torch.nn.Sequential(torch.nn.Linear(8, 16), torch.nn.Dropout(.3), torch.nn.Linear(16, 4)).half().float()
    original[0].bias.requires_grad_(False)
    original[2].bias.requires_grad_(False)
    names = {n for n, p in original.named_parameters() if p.requires_grad}
    x = torch.randn(4, 8)
    targets = torch.randn(4, 4)
    outputs = []
    for with_view in (False, True):
        model = copy.deepcopy(original).train()
        optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=.001)
        torch.manual_seed(42)
        for step in range(3):
            optimizer.zero_grad(); (model(x)-targets).square().mean().backward(); optimizer.step()
            if step == 0 and with_view:
                before = {n: p.detach().clone() for n, p in model.named_parameters()}
                identities = [id(p) for p in model.parameters()]
                with deployment_view(model, names):
                    assert not model.training
                    with torch.no_grad():
                        model(x.half())
                    torch.rand(17)
                assert model.training
                assert identities == [id(p) for p in model.parameters()]
                assert all(torch.equal(p, before[n]) for n, p in model.named_parameters())
        outputs.append({n: p.detach().clone() for n, p in model.named_parameters()})
    assert all(torch.equal(outputs[0][n], outputs[1][n]) for n in outputs[0])

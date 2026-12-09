"""Explicit rounded-preadd forward reference; NOT a compression/speed kernel."""
import torch
from torch import nn
from torch.nn import functional as F


class CodedLinear(nn.Module):
    def __init__(self, coefficients, pairs, codes, bias=None):
        super().__init__()
        self.in_features, self.out_features = pairs.numel(), len(coefficients)
        table = torch.zeros((len(coefficients), len(pairs), 4), device=coefficients.device,
                            dtype=coefficients.dtype)
        table.scatter_(-1, codes.unsqueeze(-1), coefficients.unsqueeze(-1))
        self.register_buffer('feature_weight', table.reshape(len(coefficients), -1))
        self.register_buffer('pairs', pairs.clone())
        self.register_buffer('bias', None if bias is None else bias.detach().clone())

    def forward(self, inputs):
        shape = inputs.shape
        x = inputs.reshape(-1, self.in_features)[:, self.pairs].float()
        features = torch.stack((x[..., 0], x[..., 1], x[..., 0]+x[..., 1], x[..., 0]-x[..., 1]), dim=-1)
        features = features.to(self.feature_weight.dtype).reshape(len(x), -1)
        # Match the local reference's FP32 accumulation and explicitly cast
        # the output to the surrounding model's original activation dtype.
        output = F.linear(features.float(), self.feature_weight.float(),
                          None if self.bias is None else self.bias.float())
        return output.to(inputs.dtype).reshape(*shape[:-1], self.out_features)

"""Collect pristine OPT input moments with only one block's accumulators live."""
import torch


class _CapturedFirstInput(Exception):
    pass


@torch.no_grad()
def iter_opt_moments(model, tokens, *, device, progress=None):
    """Yield (block index, CPU second moments, counts) without changing weights.

    Equal-length unpadded sequences have equal attention-mask/position kwargs.
    This collector is for OPT's eager decoder, not arbitrary model families.
    Evaluation text does not enter this function unless its caller supplies it.
    """
    if model.training or tokens.ndim != 2 or tokens.shape[0] < 1 or tokens.shape[1] < 2:
        raise ValueError('An evaluation-mode OPT and nonempty equal-length sequences are required')
    if model.config._attn_implementation != 'eager':
        raise ValueError('The validated collector requires eager OPT attention')
    decoder = model.model.decoder
    device = torch.device(device)
    first = decoder.layers[0]
    captured, kwargs_reference = [], {}

    def capture(module, args, kwargs):
        x = args[0]
        if x.shape[0] != 1 or x.shape[1] != tokens.shape[1]:
            raise ValueError('Unexpected first-block hidden shape')
        captured.append(x[0].detach().cpu().clone())
        if len(captured) == 1:
            kwargs_reference.update({k: v.detach().clone() if torch.is_tensor(v) else v for k, v in kwargs.items()})
        else:
            if kwargs.keys() != kwargs_reference.keys():
                raise ValueError('Decoder kwargs differ across calibration sequences')
            for key, value in kwargs.items():
                reference = kwargs_reference[key]
                if torch.is_tensor(value):
                    if not torch.equal(value, reference):
                        raise ValueError('Unequal calibration attention or position kwargs: ' + key)
                elif value != reference:
                    raise ValueError('Unequal calibration non-tensor kwargs: ' + key)
        raise _CapturedFirstInput()

    handle = first.register_forward_pre_hook(capture, with_kwargs=True)
    try:
        for ids in tokens:
            try:
                model.model(ids[None].to(device), use_cache=False)
            except _CapturedFirstInput:
                pass
    finally:
        handle.remove()
    if len(captured) != len(tokens):
        raise RuntimeError('Incomplete first-block capture')
    inputs = torch.stack(captured)
    del captured
    for index, block in enumerate(decoder.layers):
        modules = {name: module for name, module in block.named_modules() if isinstance(module, torch.nn.Linear)}
        accumulators = {name: torch.zeros((m.in_features, m.in_features), device=device, dtype=torch.float32)
                        for name, m in modules.items()}
        counts = {name: 0 for name in modules}

        def make_hook(name):
            def collect(module, args, output):
                x = args[0].reshape(-1, args[0].shape[-1]).float()
                accumulators[name].addmm_(x.T, x)
                counts[name] += len(x)
            return collect

        handles = [m.register_forward_hook(make_hook(name)) for name, m in modules.items()]
        outputs = torch.empty_like(inputs)
        try:
            for row, x in enumerate(inputs):
                outputs[row].copy_(block(x[None].to(device), **kwargs_reference)[0][0].cpu())
        finally:
            for handle in handles:
                handle.remove()
        expected = tokens.numel()
        if any(count != expected for count in counts.values()):
            raise RuntimeError('Not every calibration token reached every linear operator')
        moments = {name: (h / counts[name]).cpu() for name, h in accumulators.items()}
        del accumulators
        if progress is not None:
            progress(index, counts)
        yield index, moments, counts
        inputs = outputs


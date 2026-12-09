"""CPU optimizer-state placement for a bounded single-GPU recovery experiment.

This is an implementation/resource option, not a proposed research method.
The public parameter group contains device parameters for AMP's gradient checks.
Only already-unscaled, clipped gradients are copied to the standard CPU AdamW.
"""
import torch


class CPUOffloadedAdamW(torch.optim.Optimizer):
    def __init__(self,params,lr=1e-5,weight_decay=0.,betas=(.9,.999),eps=1e-8):
        params=list(params)
        if not params or any(p.dtype!=torch.float32 for p in params):
            raise ValueError('Expected nonempty FP32 trainable parameters')
        super().__init__(params,dict(lr=lr,weight_decay=weight_decay,betas=betas,eps=eps))
        self.host=[torch.nn.Parameter(p.detach().cpu().clone()) for p in params]
        self.host_grads=[torch.empty_like(p) for p in self.host]
        self.cpu_optimizer=torch.optim.AdamW(self.host,lr=lr,weight_decay=weight_decay,
                                             betas=betas,eps=eps,foreach=False)

    @torch.no_grad()
    def step(self,closure=None):
        if closure is not None:raise ValueError('Closures are not supported in this bounded adapter')
        assert len(self.param_groups)==len(self.cpu_optimizer.param_groups)==1
        group=self.param_groups[0]
        for key in ['lr','weight_decay','betas','eps']:
            self.cpu_optimizer.param_groups[0][key]=group[key]
        for device,host,gradient in zip(group['params'],self.host,self.host_grads):
            if device.grad is None:host.grad=None
            else:
                gradient.copy_(device.grad.detach(),non_blocking=False);host.grad=gradient
        self.cpu_optimizer.step()
        for device,host in zip(group['params'],self.host):device.copy_(host,non_blocking=False)
        return None

    def state_dict(self):
        return {'device_optimizer':super().state_dict(),'cpu_optimizer':self.cpu_optimizer.state_dict()}

    def load_state_dict(self,state):
        super().load_state_dict(state['device_optimizer'])
        self.cpu_optimizer.load_state_dict(state['cpu_optimizer'])
        with torch.no_grad():
            for device,host in zip(self.param_groups[0]['params'],self.host):host.copy_(device.detach().cpu())

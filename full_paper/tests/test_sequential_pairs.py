import unittest
import torch
from ccpack.sequential_pairs import conditional_factor, propagate_macro, sequential_codes
from ccpack.collision_codes import DIRECTIONS


class SequentialTests(unittest.TestCase):
    def test_both_architecture_hooks_and_compressed_forward(self):
        from transformers import OPTConfig, OPTForCausalLM, Qwen2Config, Qwen2ForCausalLM
        from cluster.gcp.sequential_scale import parts, initial_hidden, moments, fit, install
        models = (
            OPTForCausalLM(OPTConfig(vocab_size=97, hidden_size=32, ffn_dim=64,
                num_hidden_layers=2, num_attention_heads=4, max_position_embeddings=64)),
            Qwen2ForCausalLM(Qwen2Config(vocab_size=97, hidden_size=32, intermediate_size=64,
                num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2,
                max_position_embeddings=64)))
        for model in models:
            model.eval()
            tokens = torch.randint(0, 97, (2, 16))
            blocks, names = parts(model)
            hidden, kw = initial_hidden(model, tokens)
            h, counts = moments(blocks[0], names, hidden, kw)
            for name in names:
                self.assertEqual(counts[name], 32)
                ep, _ = fit(blocks[0].get_submodule(name), h[name], 'learned_reverse')
                install(blocks[0], name, ep)
            self.assertTrue(torch.isfinite(model(tokens, use_cache=False).logits).all())

    def test_gate_rejects_weak_comparator_and_incomplete_run(self):
        from cluster.gcp.sequential_scale import METHODS, DATASETS, decision
        values = {'dense': 2., 'int8_rtn': 2., 'axis_cc': 2.4, 'partition_2of4': 2.4,
                  'static_codes': 2.2, 'fixed_forward': 2.15, 'fixed_reverse': 2.1,
                  'learned_forward': 2.09, 'learned_reverse': 2.11}
        methods = {m: {'status': 'completed', 'evaluation': {d: {'window_nll':
            [values[m]]*(16 if d == 'ptb_validation' else 32)} for d in DATASETS}} for m in METHODS}
        self.assertFalse(decision(methods)['eligible'])
        for d in DATASETS:
            methods['learned_forward']['evaluation'][d]['window_nll'] = [2.05]*(16 if d == 'ptb_validation' else 32)
        self.assertEqual(decision(methods)['selected'], 'learned_forward')
        methods['fixed_reverse']['status'] = 'failed'
        self.assertFalse(decision(methods)['eligible'])

    def test_schur_update_matches_independent_primal_solve(self):
        torch.manual_seed(912)
        x = torch.randn(100, 24)
        h = x.T @ x / len(x)
        order, upper = conditional_factor(h, reverse=True)
        a = h[order[:, None], order[None, :]].clone()
        a.diagonal().add_(.01*a.diagonal().mean())
        w = torch.randn(5, 24)
        current = w.clone()
        for start in (0, 8):
            imposed = torch.randn(5, 8)
            propagate_macro(current, imposed, upper, start)
            end = start+8
            independent = w[:, end:] - torch.linalg.solve(a[end:, end:],
                a[end:, :end] @ (current[:, :end]-w[:, :end]).T).T
            torch.testing.assert_close(current[:, end:], independent, rtol=2e-5, atol=2e-5)

    def test_format_and_cast_are_preserved(self):
        torch.manual_seed(17)
        x = torch.randn(96, 16)
        h = x.T @ x / len(x)
        for dtype in (torch.float16, torch.bfloat16):
            w = torch.randn(7, 16).to(dtype)
            for learned, reverse in ((False, False), (True, False), (True, True)):
                endpoint, detail = sequential_codes(w, h, learned=learned, reverse=reverse)
                p, c, coef = (endpoint[k] for k in ('pairs', 'codes', 'coefficients'))
                torch.testing.assert_close(p.reshape(-1, 8).sort(-1).values,
                                           torch.arange(16).reshape(-1, 8))
                values = coef.float()[..., None] * torch.tensor(DIRECTIONS)[c]
                rebuilt = torch.zeros_like(w).float()
                rebuilt[:, p.flatten()] = values.flatten(1)
                torch.testing.assert_close(rebuilt.to(dtype), endpoint['weight'], rtol=0, atol=0)
                self.assertEqual(endpoint['weight'].dtype, dtype)
                self.assertTrue(torch.isfinite(endpoint['weight']).all())
                if not learned:
                    self.assertEqual(detail['changed_shared_pairings'], 0)


if __name__ == '__main__':
    unittest.main()

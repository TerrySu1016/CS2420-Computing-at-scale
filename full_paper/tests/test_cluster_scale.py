import unittest
import torch
from transformers import OPTConfig, OPTForCausalLM, Qwen2Config, Qwen2ForCausalLM
from ccpack.dual_ls import row_ls_dual
from ccpack.chain_cc import packed_chain_reference
from validation.cluster_scale.methods import METHODS, compress, decoder_parts
from validation.cluster_scale.pilot import calibrated_layers, evaluate


class ClusterScaleTests(unittest.TestCase):
    def test_shared_channel_solver_matches_rowwise_constrained_ls(self):
        torch.manual_seed(14)
        w, x = torch.randn(8, 16), torch.randn(37, 16)
        h = x.T @ x / len(x)
        actual, keep, _ = compress(w, h, 'channel_obs_ls', 4)
        expected = row_ls_dual(w, h, keep)
        torch.testing.assert_close(actual, expected, rtol=2e-5, atol=2e-6)
        self.assertTrue(torch.all(keep == keep[0]))

    def test_all_methods_preserve_budget_and_chain_executes(self):
        torch.manual_seed(25)
        w, x = torch.randn(8, 16), torch.randn(41, 16)
        h = x.T @ x / len(x)
        pairs = [[i, i+1] for i in range(0, 16, 2)]
        for width in (4, 8):
            for method in METHODS:
                actual, keep, detail = compress(w, h, method, width, supplied_pairs=pairs)
                self.assertTrue(torch.all(keep.sum(1) == 16-16//width))
                self.assertTrue(torch.all(actual[~keep] == 0))
                if method in ('chain_ria_ls', 'contiguous_nm_ls'):
                    blocks = torch.tensor(detail['candidate_blocks'])
                    torch.testing.assert_close(packed_chain_reference(actual, keep, blocks, x), x @ actual.T)

    def test_calibration_stays_dense_after_earlier_block_is_modified(self):
        configs = [OPTConfig(vocab_size=41, hidden_size=16, word_embed_proj_dim=16,
                    ffn_dim=32, num_hidden_layers=2, num_attention_heads=2,
                    max_position_embeddings=32, dropout=0, attention_dropout=0),
                   Qwen2Config(vocab_size=41, hidden_size=16, intermediate_size=32,
                    num_hidden_layers=2, num_attention_heads=2, num_key_value_heads=1,
                    max_position_embeddings=32, attention_dropout=0)]
        for config, cls in zip(configs, [OPTForCausalLM, Qwen2ForCausalLM]):
            torch.manual_seed(142)
            config._attn_implementation = 'eager'
            model = cls(config).eval()
            model.config.use_cache = False
            tokens = torch.randint(0, 41, (3, 8))
            layers, projection = decoder_parts(model)
            expected = [torch.zeros(32, 32) for _ in layers]
            hooks = []
            for index, block in enumerate(layers):
                def collect(module, args, index=index):
                    value = args[0].detach().reshape(-1, 32).float()
                    expected[index].add_(value.T @ value)
                hooks.append(projection(block).register_forward_pre_hook(collect))
            with torch.no_grad():
                for row in tokens:
                    model(row[None], use_cache=False)
            for hook in hooks:
                hook.remove()
            for index, layer, h, count in calibrated_layers(model, tokens):
                self.assertEqual(count, 24)
                torch.testing.assert_close(h, expected[index]/24)
                with torch.no_grad():
                    layer.weight.zero_()

    def test_evaluation_scores_next_tokens_and_records_windows(self):
        torch.manual_seed(71)
        config = OPTConfig(vocab_size=41, hidden_size=16, word_embed_proj_dim=16,
            ffn_dim=32, num_hidden_layers=1, num_attention_heads=2, max_position_embeddings=16)
        model = OPTForCausalLM(config).eval()
        tokens = torch.randint(0, 41, (2, 8))
        result = evaluate(model, tokens)
        self.assertEqual(result['scored_tokens'], 14)
        self.assertEqual(len(result['window_nll']), 2)
        self.assertAlmostEqual(result['nll_nats'], sum(result['window_nll'])/2)


if __name__ == '__main__':
    unittest.main()

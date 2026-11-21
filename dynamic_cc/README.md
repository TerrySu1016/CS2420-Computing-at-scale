# Activation-aware (dynamic) column combining

OPT's FFN uses ReLU, so most inputs to `fc2` are exactly zero on any token. Dynamic CC groups `fc2` input
channels that rarely fire together (calibration co-activation), lets each group of alpha channels share one
array line (cells store the alpha weights), and per token routes the single active input of each group into
the line with a log2(alpha)-bit tag. Conflicts keep the largest |x|·||W[:,j]||. No weights change, no training.

- `dyncc_full.py`: full experiment (calibration, grouping, baselines, WikiText-2 PPL, lm-eval zero-shot).
  Baselines reuse `ccpack.torch_methods.ria_groups` / `row_ls` unchanged.
- `test_packed.py`: checks the hook equals an explicit packed-array simulation.
- `cost_model.py`: cells, area estimate and SCALE-Sim-style cycles from the results.
- `results/`: JSONL outputs.

Example (Colab T4):
```
python dynamic_cc/dyncc_full.py --model facebook/opt-125m --seeds 0 1 2 --static --baselines --full \
    --lmeval dense,dyn-coact-a4,static-a4
```

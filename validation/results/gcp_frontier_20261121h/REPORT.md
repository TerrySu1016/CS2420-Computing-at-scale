# Observed quality versus static work

Development, one calibration seed. All three observed structural budgets are shown;
the producer is compacted algebraically and receives full work credit. CC retains
75% of FC2 while other matrices remain dense. Token/source/covariance identities
and dense window losses are audited before joining records.

| Model | Method | WT PPL change | C4 PPL change | Whole-linear tile saving | Whole-linear MAC saving | Linear payload saving, including selectors |
|---|---|---:|---:|---:|---:|---:|
| facebook/opt-125m | channel_obs_w8_ls | +4.418% | +5.085% | 5.728% | 5.729% | 5.729% |
| facebook/opt-125m | channel_obs_w16_ls | -0.648% | +2.052% | 1.909% | 2.865% | 2.865% |
| facebook/opt-125m | channel_obs_w32_ls | -0.874% | +1.243% | 0.000% | 1.432% | 1.432% |
| facebook/opt-125m | nm_wanda_lsa_ls | -2.374% | +0.452% | 5.728% | 5.729% | 5.013% |
| facebook/opt-125m | nm_ria_lsa_ls | -1.655% | +0.454% | 5.728% | 5.729% | 5.013% |
| facebook/opt-1.3b | channel_obs_w8_ls | +6.251% | +6.388% | 7.678% | 7.679% | 7.679% |
| facebook/opt-1.3b | channel_obs_w16_ls | +0.449% | +3.015% | 3.839% | 3.839% | 3.839% |
| facebook/opt-1.3b | channel_obs_w32_ls | +1.990% | +1.690% | 1.920% | 1.920% | 1.920% |
| facebook/opt-1.3b | nm_wanda_lsa_ls | -2.544% | +0.364% | 7.678% | 7.679% | 6.719% |
| facebook/opt-1.3b | nm_ria_lsa_ls | -2.577% | +0.329% | 7.678% | 7.679% | 6.719% |
| facebook/opt-2.7b | channel_obs_w8_ls | +9.055% | +6.942% | 7.928% | 7.928% | 7.928% |
| facebook/opt-2.7b | channel_obs_w16_ls | +5.300% | +3.437% | 3.964% | 3.964% | 3.964% |
| facebook/opt-2.7b | channel_obs_w32_ls | +1.705% | +1.701% | 1.586% | 1.982% | 1.982% |
| facebook/opt-2.7b | nm_wanda_lsa_ls | -2.950% | +0.282% | 7.928% | 7.928% | 6.937% |
| facebook/opt-2.7b | nm_ria_lsa_ls | -2.239% | +0.308% | 7.928% | 7.928% | 6.937% |

## Frozen quality limits applied to both datasets

Choose the least-work *observed* structural endpoint satisfying each declared limit.
When none passes, use the evaluated dense model. This is a sparse sampled frontier,
not a claim about the optimal channel method/budget. No interpolation is evaluated.

| Model | Limit | CC control | CC passes | Structural comparator | CC/static work ratio | Allowable added CC work |
|---|---:|---|---|---|---:|---:|
| facebook/opt-125m | 1% | nm_wanda_lsa_ls | True | dense_fallback | 0.94272 | 6.076% |
| facebook/opt-125m | 1% | nm_ria_lsa_ls | True | dense_fallback | 0.94272 | 6.076% |
| facebook/opt-125m | 3% | nm_wanda_lsa_ls | True | channel_obs_w16_ls | 0.96107 | 4.051% |
| facebook/opt-125m | 3% | nm_ria_lsa_ls | True | channel_obs_w16_ls | 0.96107 | 4.051% |
| facebook/opt-125m | 5% | nm_wanda_lsa_ls | True | channel_obs_w16_ls | 0.96107 | 4.051% |
| facebook/opt-125m | 5% | nm_ria_lsa_ls | True | channel_obs_w16_ls | 0.96107 | 4.051% |
| facebook/opt-125m | 10% | nm_wanda_lsa_ls | True | channel_obs_w8_ls | 1.00000 | 0.000% |
| facebook/opt-125m | 10% | nm_ria_lsa_ls | True | channel_obs_w8_ls | 1.00000 | 0.000% |
| facebook/opt-1.3b | 1% | nm_wanda_lsa_ls | True | dense_fallback | 0.92322 | 8.317% |
| facebook/opt-1.3b | 1% | nm_ria_lsa_ls | True | dense_fallback | 0.92322 | 8.317% |
| facebook/opt-1.3b | 3% | nm_wanda_lsa_ls | True | channel_obs_w32_ls | 0.94128 | 6.238% |
| facebook/opt-1.3b | 3% | nm_ria_lsa_ls | True | channel_obs_w32_ls | 0.94128 | 6.238% |
| facebook/opt-1.3b | 5% | nm_wanda_lsa_ls | True | channel_obs_w16_ls | 0.96007 | 4.159% |
| facebook/opt-1.3b | 5% | nm_ria_lsa_ls | True | channel_obs_w16_ls | 0.96007 | 4.159% |
| facebook/opt-1.3b | 10% | nm_wanda_lsa_ls | True | channel_obs_w8_ls | 1.00000 | 0.000% |
| facebook/opt-1.3b | 10% | nm_ria_lsa_ls | True | channel_obs_w8_ls | 1.00000 | 0.000% |
| facebook/opt-2.7b | 1% | nm_wanda_lsa_ls | True | dense_fallback | 0.92072 | 8.610% |
| facebook/opt-2.7b | 1% | nm_ria_lsa_ls | True | dense_fallback | 0.92072 | 8.610% |
| facebook/opt-2.7b | 3% | nm_wanda_lsa_ls | True | channel_obs_w32_ls | 0.93556 | 6.888% |
| facebook/opt-2.7b | 3% | nm_ria_lsa_ls | True | channel_obs_w32_ls | 0.93556 | 6.888% |
| facebook/opt-2.7b | 5% | nm_wanda_lsa_ls | True | channel_obs_w32_ls | 0.93556 | 6.888% |
| facebook/opt-2.7b | 5% | nm_ria_lsa_ls | True | channel_obs_w32_ls | 0.93556 | 6.888% |
| facebook/opt-2.7b | 10% | nm_wanda_lsa_ls | True | channel_obs_w8_ls | 1.00000 | 0.000% |
| facebook/opt-2.7b | 10% | nm_ria_lsa_ls | True | channel_obs_w8_ls | 1.00000 | 0.000% |

Allowable added work is structural_tiles / CC_tiles - 1; it is an algebraic
break-even sensitivity, not measured hardware overhead. All linear matrix tile
counts include 128-wide rounding, attention projections and the vocabulary head.
The inventory is per scored token, with a vocabulary projection at every token.
Serving prefill with only a final-token head requires a separate schedule.
They exclude attention score/value products, normalization, activation service,
fill/drain, transfer, selectors, metadata and memory. Neither a latency nor area
ratio is established. A nonlinear executed-cost model can reverse this ranking.

### Conservative group-boundary sensitivity

The main packed count allows a three-lane group to straddle a 128-column tile.
That implementation needs boundary handling. The post-hoc sensitivity below
instead limits CC output tiles to 42 complete groups / 126 active lanes; other
matrices and structural controls retain 128-column tiles. It changes no models
or quality thresholds and does not certify an input-delivery implementation.

| Model | Quality limit | CC control | 126-lane CC / structural tile ratio |
|---|---:|---|---:|
| facebook/opt-125m | 1% | nm_wanda_lsa_ls | 0.95227 |
| facebook/opt-125m | 1% | nm_ria_lsa_ls | 0.95227 |
| facebook/opt-125m | 3% | nm_wanda_lsa_ls | 0.97080 |
| facebook/opt-125m | 3% | nm_ria_lsa_ls | 0.97080 |
| facebook/opt-125m | 5% | nm_wanda_lsa_ls | 0.97080 |
| facebook/opt-125m | 5% | nm_ria_lsa_ls | 0.97080 |
| facebook/opt-125m | 10% | nm_wanda_lsa_ls | 1.01013 |
| facebook/opt-125m | 10% | nm_ria_lsa_ls | 1.01013 |
| facebook/opt-1.3b | 1% | nm_wanda_lsa_ls | 0.92801 |
| facebook/opt-1.3b | 1% | nm_ria_lsa_ls | 0.92801 |
| facebook/opt-1.3b | 3% | nm_wanda_lsa_ls | 0.94618 |
| facebook/opt-1.3b | 3% | nm_ria_lsa_ls | 0.94618 |
| facebook/opt-1.3b | 5% | nm_wanda_lsa_ls | 0.96507 |
| facebook/opt-1.3b | 5% | nm_ria_lsa_ls | 0.96507 |
| facebook/opt-1.3b | 10% | nm_wanda_lsa_ls | 1.00520 |
| facebook/opt-1.3b | 10% | nm_ria_lsa_ls | 1.00520 |
| facebook/opt-2.7b | 1% | nm_wanda_lsa_ls | 0.92469 |
| facebook/opt-2.7b | 1% | nm_ria_lsa_ls | 0.92469 |
| facebook/opt-2.7b | 3% | nm_wanda_lsa_ls | 0.93958 |
| facebook/opt-2.7b | 3% | nm_ria_lsa_ls | 0.93958 |
| facebook/opt-2.7b | 5% | nm_wanda_lsa_ls | 0.93958 |
| facebook/opt-2.7b | 5% | nm_ria_lsa_ls | 0.93958 |
| facebook/opt-2.7b | 10% | nm_wanda_lsa_ls | 1.00431 |
| facebook/opt-2.7b | 10% | nm_ria_lsa_ls | 1.00431 |

A full 42-group tile may require 168 distinct 16-bit input words per token.
A straddling 128-lane tile can require 171-172 supported input words, versus
128 for a full direct tile. This capacity/traffic difference must be scheduled;
neither double-input lanes nor shared neighboring inputs make delivery free.

The separate payload column counts 16 bits per retained linear weight plus two
selection bits per four original FC2 entries. It includes the vocabulary head
once, excludes biases/nonlinear weights, compiler descriptors and bank padding,
and assumes the static column permutation is folded into producer ordering.
It is ideal stored payload, not measured traffic. At equal MACs, CC has *more*
payload than the coupled channel control because of its selector bits.

The same-format Wanda/RIA controls and standard OBS/LS are established components.
A positive table does not establish algorithmic novelty or independent replication.

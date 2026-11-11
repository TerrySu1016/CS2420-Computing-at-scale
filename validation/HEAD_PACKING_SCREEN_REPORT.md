# Exact-cost head/FFN packing calibration screen

This screen reads no new model-quality data. All 36 support maps matched the original candidate cache. Whole-platform area is charged, and the direct baseline jointly selects heads and FFN widths using the same candidate scores and cost budget. The exact frontier is checked against exhaustive enumeration in a targeted unit test.

| Dense cost budget | Direct proxy | Hybrid proxy | Ratio | Hybrid CC blocks |
|---:|---:|---:|---:|---:|
| 95% | 0.00632006135368474 | 0.025295571582168924 | 4.00242500295049 | 3 |
| 90% | 0.03860757417487081 | 0.06085570831862734 | 1.5762634565690368 | 7 |
| 85% | 0.08731149118616593 | 0.1065571325015355 | 1.2204250672381018 | 8 |
| 80% | 0.14830123266600106 | 0.17077198990042408 | 1.151521041534637 | 8 |

The prespecified 85% pilot branch is **False**. A passing branch authorizes an assembled-model development test of both newly allocated methods; it is not evidence of better perplexity, independent replication or hardware acceleration. The additive proxy omits interactions and may rank the assembled models incorrectly. The physical ratio remains a small-macro sensitivity assumption.

[Protocol](HEAD_PACKING_SCREEN_PROTOCOL.md) | [Raw screen](results/head_packing_screen.json)

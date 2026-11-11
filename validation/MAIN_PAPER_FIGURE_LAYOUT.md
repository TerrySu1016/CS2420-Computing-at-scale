# Readable manuscript figures from the complete frozen analysis

Layout specified before main quality evaluation. The originally frozen
figure generator remains unchanged. Its four-comparator horizontal cost
figure is useful for a wide-screen audit but is too wide for a paper page.

The additional manuscript layout separates the two primary cost comparisons
from the two prespecified secondary comparisons using their frozen roles,
not their results. Each figure stacks the two models and retains every
workload, all three pipelines, actual cost and the synthetic oracle.
Quality displays both models' three compressed families. Each model's task
figure displays its three compressed families on all three full tasks.
Cost panels also include the already frozen cycle-only ratio, shown as an
imposed equal-area sensitivity rather than a measured common platform. See
the [cost-component reporting scope](MAIN_COST_COMPONENTS_PROTOCOL.md).
The full original report still retains all CC/direct contrasts and both
accuracy metrics. No uncertainty is recomputed or threshold changed.

Markers distinguish conditional pipeline averages from individual pipeline
points (geometric-mean ratios for PPL, arithmetic differences for accuracy).
Cost ranges are descriptive pipeline spread, not confidence
intervals. Original figures and their provenance remain available. The new
figures have their own source/analysis hashes and must be visually checked
after the numerical campaign finishes.

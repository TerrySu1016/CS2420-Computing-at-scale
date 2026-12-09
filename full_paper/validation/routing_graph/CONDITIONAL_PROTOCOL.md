# Conditional recoding at fixed inference cost

Adaptive development extension, frozen before this screen's outputs. Use the
six previously recorded FC2 probes (125M: 0/5/11; 350M: 0/11/23), the exact
cached seed-0 moments, and the same eight historical development documents.
No new independent confirmation claim follows from reusing these probes.

Freeze the four-code baseline's input pairings. Instead of choosing each pair
direction using only its isolated constraint cost, jointly score all four
constraints within each eight-input macro using the corresponding submatrix
of the inverse damped full input covariance. Make exactly two deterministic
coordinate sweeps, checking four directions at each of four pair positions.
Then do one global constrained LS fit. No gradients, recovery training,
new coefficients, new dictionary directions or extra inference selectors.
The local search objective ignores simultaneous constraints in other macros;
a decrease in that proxy does not guarantee held-out reconstruction gains.

Compare to the exact previously stored baseline endpoint, without refitting
it. Report actual FP16-preadd forward NMSE as the primary score and ideal
matrix reconstruction as a diagnostic. Require at least 5% geometric mean
NMSE reduction for each model and no individual probe worse by over 5%.
If the gate fails, do not promote this recoding algorithm to a whole-model
campaign or loosen the threshold. The currently running cloud study does not
include it and remains independent of this local screen.

Coordinate descent, constrained projection and Hessian-aware VQ are known
components. GPTVQ (arXiv:2402.15319, section 4) is a relevant established
competitor. Passing this effect-size gate would justify further investigation,
not a claim of algorithmic novelty or matched-area superiority.

# Wiring check

Does leaky diffusion on the ENIGMA HCP structural connectome predict resting-state functional connectivity better than scrambled wiring? These are real group-average data; the scrambles are random controls. Nothing here concerns learning.

Primary method (fixed before scoring): steady state (alpha I + beta L)^-1 with alpha = beta = 1, normalized Laplacian, Spearman correlation over all region pairs, 800 scrambles per control, 10 accepted swaps per connection, 10 length bins, seed 20261228. Link length is the distance between surface centroids, not fibre length.

## Result, next to the proposal's figures

| | 68 regions | proposal | 82 regions | proposal |
| --- | --- | --- | --- | --- |
| Connections | 697 | | 1190 | 1190 |
| Real wiring | 0.340 | 0.437 | 0.178 | 0.196 |
| Same links per region: mean / best | 0.134 / 0.173 | 0.208 / 0.247 | -0.038 / -0.002 | -0.035 / -0.005 |
| Same links per region: scrambles at or above real | 0 | 0 | 0 | 0 |
| Same links per region: links shared with real | 39% | | 47% | |
| Plus similar lengths: mean / best | 0.296 / 0.330 | 0.397 / 0.415 | 0.099 / 0.132 | 0.141 / 0.161 |
| Plus similar lengths: scrambles at or above real | 0 | 0 | 0 | 0 |
| Plus similar lengths: links shared with real | 63% | | 66% | |

## Reading this

- The primary real-wiring scores differ from the proposal's (0.340 vs 0.437; 0.178 vs 0.196).
- After seeing results: `beta_over_alpha_10` reproduces both real-wiring figures to three decimals. The proposal does not state its alpha and beta, so this is the likely explanation, not a confirmed one. The primary setting was not changed.
- The length-matched scramble figures are not reproduced by any setting above. The scramble procedure behind the proposal's figures is not in this repository.
- The result against length-matched scrambles depends on how strict the matching is. Scrambles at or above the real score, by number of length bins: 68 regions, 5 bins: 0 of 800; 68 regions, 20 bins: 78 of 800; 82 regions, 5 bins: 0 of 800; 82 regions, 20 bins: 0 of 800. So 'beats every scrambled version' should not be stated without the settings.
- Functional connectivity is used as published: negative values are already zero, and subcortical values are on a much smaller scale than cortical ones, which plausibly lowers the 82-region scores (not tested).

## Length bins (exploratory, primary prediction)

| Bins | n | mean / best | scrambles >= real | links shared |
| --- | --- | --- | --- | --- |
| 5 | 68 | 0.279 / 0.313 | 0 | 61% |
| 5 | 82 | 0.078 / 0.110 | 0 | 65% |
| 20 | 68 | 0.327 / 0.358 | 78 | 68% |
| 20 | 82 | 0.141 / 0.165 | 0 | 70% |

## Sensitivity (exploratory, not used to pick the method)

| Prediction | n | real | degree mean / best | degree + length mean / best | scrambles >= real (degree, length) |
| --- | --- | --- | --- | --- | --- |
| beta_over_alpha_0.1 | 68 | 0.319 | 0.113 / 0.154 | 0.277 / 0.312 | 0, 0 |
| beta_over_alpha_0.1 | 82 | 0.169 | -0.035 / 0.002 | 0.100 / 0.132 | 0, 0 |
| beta_over_alpha_0.3 | 68 | 0.324 | 0.119 / 0.159 | 0.283 / 0.317 | 0, 0 |
| beta_over_alpha_0.3 | 82 | 0.171 | -0.036 / 0.001 | 0.100 / 0.133 | 0, 0 |
| beta_over_alpha_3 | 68 | 0.377 | 0.159 / 0.200 | 0.315 / 0.351 | 0, 0 |
| beta_over_alpha_3 | 82 | 0.190 | -0.039 / -0.004 | 0.093 / 0.125 | 0, 0 |
| beta_over_alpha_10 | 68 | 0.437 | 0.204 / 0.251 | 0.337 / 0.376 | 0, 0 |
| beta_over_alpha_10 | 82 | 0.196 | -0.044 / -0.006 | 0.062 / 0.103 | 0, 0 |
| beta_over_alpha_100 | 68 | 0.429 | 0.243 / 0.291 | 0.305 / 0.360 | 0, 0 |
| beta_over_alpha_100 | 82 | 0.146 | -0.045 / -0.001 | -0.012 / 0.032 | 0, 0 |
| cosine_normalised_kernel | 68 | 0.339 | 0.134 / 0.173 | 0.296 / 0.330 | 0, 0 |
| cosine_normalised_kernel | 82 | 0.177 | -0.038 / -0.002 | 0.099 / 0.132 | 0, 0 |
| heat_kernel_t1 | 68 | 0.329 | 0.124 / 0.164 | 0.288 / 0.321 | 0, 0 |
| heat_kernel_t1 | 82 | 0.173 | -0.037 / -0.000 | 0.102 / 0.135 | 0, 0 |
| heat_kernel_t3 | 68 | 0.369 | 0.170 / 0.212 | 0.322 / 0.358 | 0, 0 |
| heat_kernel_t3 | 82 | 0.185 | -0.041 / -0.006 | 0.096 / 0.128 | 0, 0 |
| direct_wiring_no_diffusion | 68 | 0.331 | 0.084 / 0.123 | 0.239 / 0.269 | 0, 0 |
| direct_wiring_no_diffusion | 82 | 0.183 | -0.022 / 0.007 | 0.102 / 0.125 | 0, 0 |

## Do the skill tags feel the wiring? (no outcome data used)

8 skills, 28 pairs, 82 regions, 200 scrambles per control. Real and scrambled relatedness are compared across skill pairs; r = 1 means scrambling changes nothing about which pairs rank as related.

| Definition | control | r(real, scrambled) mean / min / max | rank r mean | mean abs change / sd of real |
| --- | --- | --- | --- | --- |
| Before: all regions | degree | 0.998 / 0.997 / 0.999 | 0.997 | 0.07 |
| Before: all regions | degree_length | 0.999 / 0.998 / 0.999 | 0.998 | 0.05 |
| After: unshared only | degree | 0.049 / -0.616 / 0.571 | 0.108 | 0.94 |
| After: unshared only | degree_length | 0.602 / -0.112 / 0.845 | 0.544 | 0.59 |

Regions per skill: 18 to 34 of 82. Off-diagonal relatedness, real wiring: before 0.580 to 0.919, after 0.007 to 0.018. The definition was changed because of this structural check alone. It was the one alternative tried. The new values are much smaller, so any fitted gamma is on a different scale.

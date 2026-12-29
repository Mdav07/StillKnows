# data/brain: sources and licence

## ENIGMA Toolbox (BSD 3-Clause, see LICENSE-ENIGMA.txt)

- Repository: https://github.com/MICA-MNI/ENIGMA, commit `4f4ff060aed4ce66e181988116385d5a21b47cd8`
- Path: `enigmatoolbox/datasets/matrices/hcp_connectivity/`
- Files (copied unchanged): `{struc,func}{Matrix,Labels}_{ctx,with_sctx}.csv`
  - `ctx`: 68 Desikan-Killiany cortical regions
  - `with_sctx`: those 68 plus 14 subcortical regions (82)
- Group averages from Human Connectome Project data. Data were provided in part by the
  Human Connectome Project, WU-Minn Consortium (PIs: David Van Essen and Kamil Ugurbil;
  1U54MH091657). See the toolbox documentation for the processing pipeline and the HCP
  data use terms.
- Citation: Lariviere et al., "The ENIGMA Toolbox", Nature Methods 2021,
  https://doi.org/10.1038/s41592-021-01186-4

Observed in the files: structural matrices are symmetric with non-negative, already
transformed weights (maximum about 12.6); 697 connections at 68 regions and 1,190 at 82.
Functional matrices contain no negative values.

## Derived here

- `centroids.csv`: mean vertex position of each region on ENIGMA's fsaverage5 surfaces
  (cortex: `fsa5_{lh,rh}.gii` with `aparc_fsa5.csv`; subcortex: `fsa5_with_sctx_{lh,rh}.gii`
  with `aparc_aseg_fsa5_with_sctx.csv`). Used only to approximate link length as the
  straight-line distance between centroids. This is not fibre length.
- `wiring_check.json`, `wiring_check.md`: output of `scripts/brain/wiring_check.py`.
- `relatedness.json`: output of `python -m stillknows.brain.build`, from `content/`.

## Rebuild

    .venv/Scripts/python scripts/brain/fetch_enigma.py
    .venv/Scripts/python scripts/brain/centroids.py
    .venv/Scripts/python scripts/brain/wiring_check.py
    .venv/Scripts/python -m stillknows.brain.build

Raw downloads go to `data/raw/enigma/` (git-ignored).

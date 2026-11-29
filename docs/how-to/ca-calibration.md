# Prepare an imposition-scale CA calibration pack

HAR-210 prepares software artifacts for HAR-211 physical plotting. It never opens
a plotter connection and does not claim measured marks, loading or force setup.
Use the [run sheet](ca-calibration-run-sheet.md), [plotter playbook](plotter-playbook.md),
[job preflight](../reference/job-preflight.md) and
[neutral plotting workflow](neutral-logical-layer-plotting.md).

The pack invokes the existing producer CLI on eight native independent J-card
canvases. The same exact neutral source SVGs feed booklet and J-card placement.
No source fit, extra converter fit or pen transport is added to the generator.
The booklet uses individual contain-fit pages with3mm margins; the J-card uses
its verified native dimensions. Blank delta registration uses the full canvas,
not the bounds of visible ink.

## Generate and verify

Use the downstream Python environment with its normal vpype dependencies, an
existing producer checkout and that checkout's Python environment:

```powershell
& $python scripts/prepare_ca_calibration.py `
  --producer-root ../viz_virtualserver `
  --producer-python ../viz_virtualserver/.venv/Scripts/python.exe `
  --output-dir output/ca-calibration/first-pack
& $python scripts/prepare_ca_calibration.py --verify output/ca-calibration/first-pack
```

Explicit `--overwrite` replaces a recognized prior output only after generation,
imposition, conversion and stage preflight succeed, with the prior backup kept
until final published-path/hash/preflight verification also passes. Keep the output path fixed:
resolved plot plans record absolute source paths in the existing schema. The
builder relocates those paths from staging to the final location, checks that
source files exist, and revalidates normal preflight after publication. Moving
the folder later requires regeneration; a missing source is not accepted by the
pack verifier. Generated HP-GL/resolved plans/placement files are hash-addressed
artifacts; do not edit them. Save observations separately.

The command uses existing CA recipes, HAR-194 normalization, booklet/J-card
imposition, v3 pen plans, normal offline conversion, job preflight and HP-GL preview.
Existing global producer, imposition, pen-plan and converter contracts are not
changed. HAR-209 is not required by this pack; explicit control-page assignment
uses already merged generic asset normalization.

## Controls and pens

Eight pages/panels contain asymmetric F scale/orientation at generation0, a nested
cell-size ladder, state-styled hatch-spacing ladder, outline and filled holes,
sparse causal branches, a small reproducible stochastic patch, and a genuinely
empty no-birth delta. Source jobs, recipes, audits and semantic path identities
remain in the pack. The asymmetric control's known top bar is checked against
actual HP-GL endpoints for each physical pass.

The user inventory supplied on November28,2026 is stored as nominal information:
003/0.15mm,005/0.20mm,01/0.25mm,02/0.30mm,03/0.35mm,05/0.45mm,08/0.50mm,
10/0.60mm,12/0.70mm and PN reported as ?-.45mm?. The PN notation is left unresolved
and is not selected. Nominal widths are not operator-measured paper marks.
Default coupon passes use003,02,08,12 in slots1-4 to span0.15-0.70mm. Each pass
merges all active logical channels into that one pen; explicit repeated-layer
accounting creates four passes per placement. Change paper between EVERY pass;
these are comparisons, not a four-pen overprint.

The documented Micron software-force example is archived unchanged and supplies
65gf. Generated FS commands are audited, but AUTO OFF, suitable force/paper and
the actual loaded carriage remain operator checks. No confirmation flag is set,
so offline preflight reports required-before-send even for a single physical pen.
Do not treat the example force as a recommendation for every paper or pen.

## Evidence and physical acceptance

`validation.json` hashes all108 pack artifacts and records source dimensions,
complete source-to-mm matrices, cell/hatch/hole dimensions, source clearance,
nominal pen residuals, converter quantization/settings, selected slots, force
profile and actual HP-GL scale-control errors. Artifact count may change as the
pack evolves. The current device profile defines0.025mm units; its2-unit rounding
envelope is a software bound, not measured mechanical repeatability.

The preview's stroke width and slot colors are diagnostic styling. Use measured
isolated line widths before accepting hatch or hole clearance. Nominal residuals
show where coupon rungs may close: hatch gap=spacing-width; fill-to-geometric-edge
gap=clearance-width/2; gap to a same-pen outline=clearance-width. Negative nominal
values are deliberately testable rungs, not a claim of physically safe separation.

The observation template retains null measured fields. The run sheet requires
three scale measurements, observed repeat spread and chosen open rungs before a
full-art proof. Full-art gates combine the configured unit/rounding floor with
operator repeatability and measured gaps; they never infer accuracy from a preview.
HAR-212 tracks missing core nib/complete imposed-scale metadata; this pack's
supplemental hashes/metrics supply evidence without weakening current preflight.

Key outputs: RUN-SHEET.md, observations.template.json, inventory.json, profile/,
producer-request/, producer-bundle/, jcard-assets/, booklet/ (assets/mapping/imposed
art/guides), jcard/front/, and per-layout plot-passes/ with HP-GL, resolved plan,
placement, offline preflight, actual HP-GL preview and distance metrics.

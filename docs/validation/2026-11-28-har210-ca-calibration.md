# HAR-210 imposition-scale CA calibration validation

November28,2026. Downstream base main69ef359 (merged PR31), isolated branch
feat/har210-ca-calibration. Producer source is the verified shared-CA checkout
42f372c (the content merged by PR139 into main0240634); its exact revision and
producer jobs are archived in the pack. No producer production code changed.

## Delivered pack

One real neutral producer bundle supplies eight case-specific native J-card
panels: asymmetric F scale/orientation seed generation0, nested cell sizes,
state-styled hatch-spacing ladder, outline and filled holes, sparse causal
branches, stochastic patch, and genuinely empty delta generation1. Exact source
SVG bytes are copied into both booklet and independent J-card assets. Normal
imposition and preserve-layout conversion apply physical placement once.

User-provided Micron inventory is recorded as nominal, not measured. Four
representative models003/02/08/12 (0.15/0.30/0.50/0.70mm) use slots1-4, with one
physical pen per pass and separate paper per pass. Each placement has four
explicit repeated-layer passes, for eight HP-GL artifacts total. The unchanged
documented Micron example supplies65gf software force, archived with the profile;
AUTO/loading/suitability are explicitly unconfirmed. No send flag or transport
is exposed. Generated preflights never claim ready-to-send or physical acceptance.

## Actual software evidence

Generated local ignored output: `output/ca-calibration/har210/`, including108
hashed artifacts plus the manifest. Main artifacts are RUN-SHEET.md, null-valued
observations.template.json, inventory/profile, authored producer request and
neutral output, two normalized/imposed layouts and eight immutable plot-pass
sets (HP-GL, resolved plan, placement, preflight, HP-GL preview and metrics).

- Both placements use byte-identical source controls and preserve full logical
  catalogs/semantic IDs; blank delta has0 paths and its full viewport/scale map.
- Per-case matrices run actual basis geometry through existing booklet placement
  and native J-card transforms. Source-to-mm values, cell/hatch/hole sizes,
  requested clearance and nominal/measured distinctions are recorded.
- Actual HP-GL scale control: booklet length9.025mm, maximum endpoint
  displacement0.013001mm; J-card length9.000mm, displacement0.008236mm. The
  configured profile unit is0.025mm and its2-unit rounding envelope is0.05mm.
  Reference checks require continuous collinear pen-down coverage, accepting
  reversed traversal and subdivisions; isolated endpoint ticks fail.
- These are parsed software coordinates, not paper or nib measurements. Physical
  line widths, force suitability, repeatability and folding remain unverified.
- Final CLI build/overwrite and strict --verify succeed. Absolute source sidecar
  paths point at actual files within the published pack; missing sources fail.
  Preserve the output location or regenerate rather than moving it silently.

## Tests and review

Initial12 recipe/metrics tests failed before implementation. The actual
cross-repository pipeline test failed before orchestration existed, then passed
with real CA generation and eight offline conversions. One fresh final read-only
review raised three Important issues; all reproduced RED and were fixed in one
pass: reject empty/truncated/duplicate-pass or incomplete hash inventories; keep
publication rollback available through final path/hash/preflight checks; require
a continuous HP-GL reference bar rather than independent endpoint matches.

The atomic publisher gained an optional `validate_published` callback. Existing
callers retain default behavior. A failure reclaims the rejected new directory,
restores the retained prior backup, and cleans owned staging. Tests cover failed
overwrite and failed first publication; affected existing publication consumers
were included in the final scope.

The review's minor PN-notation suggestion was declined on evidence: the user
supplied `PN (-.45mm) pen`, so reported_width `-.45mm` preserves the literal text.
Its numerical nominal/measured width remains null and PN is not selected. No
unresolved material finding or deferred minor remains. The reviewer did not
judge physical suitability or production-limit throughput; neither is claimed.

Final affected scope: **849 passed in41.61s**, zero warnings/skips, including the
real producer/HP-GL integration and rollback regression. Scoped Ruff for all
changed Python files and diff checks pass. No full-suite baseline/repeat or CI
result was assumed. The affected set covers calibration, booklet/J-card/cootie,
kaleidocycle and packing publication, asset/layout bindings, logical contracts,
pen plans/force, HP-GL mapping/placement/preview, actual converter consumers and
job preflight. Existing unrelated deployment/transport/algorithm examples were
not run in full; no hardware operation was attempted.

From the downstream worktree, with its existing Python environment:

```powershell
$env:CA_CALIBRATION_PRODUCER='<producer-checkout>'
$env:CA_CALIBRATION_PYTHON='<producer-python>'
$affected=Get-ChildItem tests -File | Where-Object {
  $_.Name -match '^test_(ca_calibration|booklet.*|jcard.*|cootie.*|assembled_profiles|independent_artwork_assets|har194_review_regressions|artwork_layout.*|logical_layer_contract|pen.*|neutral.*|dpx.*|job_preflight|hpgl.*|preview_hpgl|kaleidocycle.*|sheet_packing.*|imposition.*|center_origin|command_layout|empty_pen_layers|paper_position|preserved_physical_layout)\.py$'
} | ForEach-Object {$_.FullName}
& $python -m pytest @affected -q -p no:cacheprovider --tb=short --durations=5
& $ruff check imposition/calibration imposition/artwork_io.py scripts/prepare_ca_calibration.py tests/test_ca_calibration.py
git diff --check
```

## Operator gates and reconciliation

RUN-SHEET.md requires isolated measured line widths, three reference-length
readings, repeat spread, orientation/registration and the smallest open hatch/
hole rungs. Full-art gates combine the configured rounding floor with observed
repeatability and measured open gaps; no mechanical rating is invented. Record
the instrument/method/resolution, paper, operator and date separately. Negative
nominal gap estimates identify deliberate coupon challenges, not safe ink gaps.

HAR-212 records missing core per-page scale/measured-nib preflight metadata;
supplemental pack hashes, matrices and measurements bridge it for this study.
Physical plotting, force confirmation, paper observations and full-art acceptance
remain HAR-211. Read the existing playbook/preflight guides; do not overprint
comparison pens or edit the hashed artifacts to add operator observations.

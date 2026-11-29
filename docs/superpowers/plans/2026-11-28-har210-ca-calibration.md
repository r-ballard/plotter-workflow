# HAR-210 CA calibration pack implementation plan

> Inline execution with TDD, affected-scope checks and one fresh final review.

Base downstream main69ef359 (merged PR31); producer main0240634 (merged PR139).
No dependency on the separate unmerged HAR-209 mapping branch.

## Design

Build a small reproducible downstream artifact pack by invoking the existing
producer CLI on authored CA recipes. Eight native J-card panel canvases supply
one authoritative neutral bundle: asymmetric seed/known-length F control; nested
cell-size ladder; vertical state-styled hatch-spacing ladder; outline hole;
filled hole/clearance; sparse causal branches; stochastic patch; genuine blank
delta. No source refit or physical pens in producer parameters. Use exact source
SVGs for both independent native J-card and booklet normalizers/imposers.

Document the user-provided ten-tool Micron inventory; widths are nominal, not
measurements. Default four separate physical plot passes use003/0.15mm,
02/0.30mm,08/0.50mm,12/0.70mm in slots1-4, all active channels merged into each
single pen; separate paper per pass, no overprint. Borrow explicit65gf software
force from the documented Micron example, marking setup unconfirmed. No send or
operator-confirmation switches. PN's reported ?-.45mm? remains unresolved/not used.

Compute source-to-mm maps by running basis geometry through the existing booklet
placement operations and native J-card layout matrices. Record full source/output
hashes, canvas/fit/margin/rotation, cell/hatch/clearance dimensions, nominal pen
residuals and pending measured-width fields. Validate known source control
endpoints against actual HP-GL coordinates after conversion. Preserve-layout
conversion must add no second fit. Use configured0.025mm units and2-unit software
rounding envelope, not an invented machine repeatability rating. Operator coupon
width/repeatability measurements determine full-art acceptance in HAR-211.

Prepare authored/resolved pen plans, HP-GL, placement, offline preflight and HP-GL
preview/metrics per pen and placement. Hash all artifacts in a pack manifest and
supply a concise run sheet and observation template. Preflight operator and force
confirmation remain pending; software-ready never means physically accepted.

## Tasks

- [x] Tests RED for recipe controls/blank delta, inventory/default passes, actual
  placement scale incl blank viewport, measured-vs-nominal clearance and endpoint
  quantization validation. Implement focused recipes/metrics helpers; GREEN.
- [x] Add calibration orchestration and CLI using producer/interpreter paths,
  normalization/imposition/converter/preflight/preview. Verify end-to-end pack,
  consistent exact source bytes, source provenance, blank slots and plot hashes.
- [x] Docs/run sheet, physical acceptance formulas and observation template;
  actual offline pack and affected CA/booklet/J-card/pen/converter/preflight
  regressions. One fresh review and one material RED/GREEN fix pass. Scoped Ruff;
  commit locally and update Linear. No full-suite baseline or hardware send.

## Review focus

Source dimensions and physical scaling exactly once; blank controls keep their
frame; serialized/converted known endpoints agree within profile rounding;
nominal widths never labeled measured; passes are separate sheets; hash/path
references remain valid after output publication; existing tools/force setup are
reused without claiming confirmation. Production-size throughput not promised.

## Ledger

User authorized HAR-210 and supplied actual nominal pen inventory. Builder choices
above implement existing ticket scope. New narrow reconciliation backlog records
missing per-page scale and measured-nib metadata in core preflight; supplemental
pack metadata addresses it without changing global pen or generator contracts.

- Initial12 recipe/scale/pen/reference regressions RED for missing modules, then
  GREEN. Actual cross-repository end-to-end test RED for missing orchestrator,
  then13 tests passed in7.97s including real producer and eight offline conversions.
- Built reviewable pack output/ca-calibration/har210 with108 hashed artifacts.
  Booklet reference length9.025mm, endpoint error0.013001mm; J-card length9.000mm,
  endpoint error0.008236mm, all within the configured2-unit software envelope.
  These are parsed HP-GL measurements, never paper/pen observations.
- Exact source bytes match across both layouts; blank delta path count0 but its
  source-to-mm matrix remains. All8 offline preflights pass geometry/force audits
  and retain required operator confirmation. No send/confirmation flag exists.
- HAR-212 filed for missing core scale/measured-nib metadata; supplemental pack
  dimensions, nominal comparisons and null observation fields supply interim
  evidence. Separate sheets per pen are mandatory to avoid overprint comparisons.
- Ruling: existing resolved sidecars use absolute source paths. Relocate staged
  JSON source references to the fixed output path before publication, manually
  retain source hashes and validate actual final files/preflight on publication.
  The pack verifier refuses missing/out-of-pack source references. Moving a pack
  requires regeneration rather than silently skipping source validation.

- Final review: accepted three Important findings. RED reproduced empty/incomplete
  verification, destructive post-publication failure and endpoint-only reference
  matching; all fixed in one pass. Optional atomic validate_published retains the
  original backup until final checks pass. Continuous collinear bar coverage is
  required. Missing/duplicate pass and unrecorded-file inventories are rejected.
- Final: Ruling: reviewer PN raw-notation minor is not a defect: user supplied
  ?PN (-.45mm) pen?, so the literal reported_width is accurate. Numeric width stays
  null and PN is not selected; no false nominal/measurement was introduced.
- Final scope broadened to all affected publication and converter/pen/preflight
  consumers because of the optional publication hook:849 passed in41.61s, zero
  warnings/skips including actual cross-repository conversions. Scoped Ruff and
  diff checks pass. Default publication callers retain behavior; no unrelated
  transport/deployment full suite or hardware send. Artifacts strictly reverified.
- No material finding or deferred minor remains. Final artifact/run sheet and
  evidence in docs/validation/2026-11-28-har210-ca-calibration.md. Physical
  suitability and production throughput were set aside; only software evidence
  and conservative limits are claimed. HAR-211 owns operator results.

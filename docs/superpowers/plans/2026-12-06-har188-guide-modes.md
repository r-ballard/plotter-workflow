# HAR-188 guide modes / HAR-267 production slice pilot

**Goal:** Full/minimal/off construction guides for kaleidocycle diagnostics and
triangular Truchet sheets, preserving artwork scale, placement, IDs and defaults.
**Authority:** User selected HAR-188 and the scoped local-slice approach and said
proceed. This is the concrete implementation design; no new physical operation.

## Slice map

| Slice | Owner | Inputs / outputs | Acceptance / dependencies |
|---|---|---|---|
| Policy and public configuration | Frontier | Existing Guide records, full/minimal/off; default full | Reject invalid modes/lengths; identical default guide/artwork bytes |
| Vertex marks | Local Qwen tool | Bounded segment pairs and physical mark length; immutable segment pairs | Protected stdlib oracle, independent review; no files except one helper |
| Object/packing/CLI integration | Frontier | Accepted helper; existing guide/artwork pipelines | Modes preserve footprints/transforms/catalogues/art geometry; local slice required |
| Visual and conversion verification | Deterministic + frontier review | Real diagnostic and triangular-sheet fixtures | Compare SVG and HP-GL geometry, no hardware claim |
| Skill scoping notes | Frontier worker | Existing lean reference | Independent of geometry files; may overlap without shared edits |

## Design rulings

Keep original full guides as default. Minimal emits short inward edge stubs at
cut/fold vertices, not registration crosshairs or complete glue outlines; the mark
length defaults to1mm, valid0<length<=5mm. Cap each stub at half its edge so short
edges do not overshoot. Off emits no construction marks. Kind filters remain in
force for packed sheets; art-only sheets stay art-only. Initial new packed controls
apply to kaleidocycles; J-card settings remain rejected until separately scoped.
Neither guide visibility nor mark length can affect the packing footprint.

Local helper `imposition/guide_marks.py::vertex_mark_segments(segments,length_mm)`
uses only math/stdlib. Accept builtin tuple/list collections, at most8192segments,
two builtin int/float finite coordinates per endpoint (no bool), absolute coordinates
at most1e6mm. Reject malformed/unresolvable inputs with ValueError; ignore zero-length
segments. Canonicalize/deduplicate/reorder edges, return deterministic immutable
stubs, no mutation or I/O. Empty input returns empty tuple. New public adapter stays
frontier-owned and preserves Guide.kind. Hidden protected checks are never writable.

Dashed cut guides are optional in the ticket and are not introduced here; all modes
use explicit solid polylines compatible with current conversion. Paper acceptance
and any later dash study remain the existing HAR-179 operator task, not inferred
from previews. No transport or pen assignment changes.

## Execution

- [x] Write protected math check and integration regressions; establish RED.
- [x] Commit clean scoped source/brief/checks, submit one finite local queue job
  under current qualified Strata768k; keep standalone shutdown and resource guard.
- [x] Independently review candidate/check hashes in readonly/no-network Docker;
  integrate accepted one-file diff only. Retain failed outcomes and correction cost.
- [x] Implement common policy adapter, writer/packing/config/CLI wiring, tests/docs.
- [x] Run affected scope and visual/conversion checks, independent final review.
- [x] Record parent/worker review telemetry with append-verified session boundaries;
  report uncovered phases/billing and avoid savings without a matched baseline.
- [x] Stop owned engines, preserve STOP and artifacts, push ready PRs without merge.

Local model execution stays serial on one slot. Frontier scoping/docs may overlap
where independent; first production pilot uses a clear dependency sequence for
attribution, not a rule to serialize all future agent work. Runtime sandbox remains
the merged local-llm worker. Test candidate only inside readonly, nonroot containers.

## Completion evidence

Local original passed registered checks but failed independent subclass review. One
frontier correction changed exactly three type checks; original and final hashes
retained. Final affected scope302 passed, protected oracle7 passed, scoped Ruff clean
with Windows EXE002 bind-mode exception. Six old/full SVG byte comparisons passed;
real cached Truchet assets converted offline in all modes with equal art geometry.
Off requires the explicit artwork-only plan because inactive assignments remain
rejected. Both engines stopped and STOP retained. See validation report and HAR267
receipts; final review ready, no hardware or savings claim.

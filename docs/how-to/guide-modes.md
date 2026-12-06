# Construction guide modes

Kaleidocycle nets, orientation diagnostics and triangular Truchet sample sheets
support `full`, `minimal` and `off`. The default is `full`, retaining the previous
complete solid guides. Artwork geometry, source scale, placement and packing
footprints do not depend on the selected guide mode.

- `full`: complete existing guides; standalone diagnostic glue outlines retained.
- `minimal`: short cut/fold edge marks at vertices; no complete glue outlines.
- `off`: no construction marks. Diagnostic labels/artwork remain diagnostic artwork.

Minimal marks default to1mm along each incident edge, capped at half that edge's
length. Set `guide_mark_mm` between0(exclusive) and5mm(inclusive). A sufficiently
short edge can therefore remain fully marked by its two half-edge stubs. The marks
locate geometry; they do not distinguish mountain/valley folds or prove a folded net.

## Generate diagnostics or triangular samples

```powershell
uv run --locked python scripts/generate_kaleidocycle_orientation_fixture.py --output-dir output/diagnostics-minimal --guide-mode minimal --guide-mark-mm 1
uv run --locked python scripts/generate_triangular_kaleidocycle_samples.py --viz-repo ../viz_virtualserver --output-dir output/triangles-minimal --guide-mode minimal
```

Substitute `full` or `off` as needed. Use fresh output directories; existing overwrite
rules still apply. In triangular samples, `sheet-proof` uses the selected mode;
`sheet-artwork` stays guide-free. No command here transmits to hardware.

For `write_kaleidocycle` JSON, add top-level controls:

```json
{"guide_mode": "minimal", "guide_mark_mm": 1.0}
```

For a packing job, put those controls on each `type: kaleidocycle` object. Existing
`guides: {"cut": true, "fold": true}` selects which kinds may appear; mode does not
enable a disabled kind. Audit JSON records the mode/length. New mode controls are
currently rejected on J-cards; this release does not extend their guide contract.
Older retained eight-cell recipes should explicitly include `tetrahedron_count: 8`
when their prepared assets are eight-cell nets; the current default is six.

## Pen plans and conversion

Full/minimal triangular proof sheets can use
`examples/penplans/triangular-kaleidocycle.penplan.json`. For off or art-only sheets,
use `examples/penplans/triangular-kaleidocycle-artwork-only.penplan.json`, which
retains example slots1–3 and makes no assignment for the empty guide layers.
These are example assignments, not a claim about loaded pens.

An old plan that explicitly assigns inactive guide layers is rejected by normal
preflight. Do not weaken that check or silently reassign pens. Empty logical-layer
catalogues are retained for stable metadata, but do not authorize inactive passes.
Use the existing [triangular plotting guide](plot-triangular-kaleidocycles.md) for
offline conversion/preflight; choose the appropriate plan before conversion.

All three modes emit explicit solid polylines. Dashed cut guides were considered
but are not introduced: dash conversion and paper acceptance are a separate study.
The software SVG/HP-GL previews demonstrate mode behavior only. Physical paper,
pen, cut and fold acceptance remain HAR-179/operator work.

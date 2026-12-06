# Kaleidocycle composition and imposition

The kaleidocycle uses the existing assembled-artwork export, producer,
return adapter, and neutral logical-layer contracts. `tetrahedron_count` defaults
to six and accepts even integers of at least six. Each cell has four triangular
faces, giving 24 faces by default. Slots run from `column-1-a` through
`column-N-d`. Glue tabs are construction geometry, never artwork slots.

The object owns normalized shape, slots and guides; placement supplies physical
size and sheet position. `width_mm` is the total net width including end tabs.
Height is `width_mm * 5 / (2 * tetrahedron_count + 0.35)`. Scaling preserves face
proportions. At a fixed total width, fewer cells produce larger faces. Omitting
width in standalone imposition fits the net to the sheet margins; packing
requires a physical width and preserves that scale.

Historical eight-cell examples and regeneration scripts explicitly select eight.
The commands below reproduce those examples. Use `--tetrahedron-count 6` and
`"tetrahedron_count": 6` in the imposition config for a six-cell design.
New handoffs record their count; historical handoffs without a count still mean
eight. Configs without a count now mean six, so add an explicit eight when using
historical assets. Changing count requires regenerating matching state artwork.
The shared artwork layout limit of 1000 panels applies to each state.

**Physical validation is pending.** The built-in A-D viewing profiles are
illustrative fan projections with explicit radial seam pairings (the eight-cell
projection retains its original square arrangement). They
demonstrate continuous composition and orientation mapping; they are not a
derived 3D folding solution. Their panel ordering, assembled adjacency, reading
orientation, and closure must be checked with a labeled paper fold before
relying on a finished image. Do not interpret passing software checks as proof
that those views match a real folded kaleidocycle.

## Generate four states

From the feature checkout, use your existing plotter Python environment. In a
linked worktree it may be `../../.venv/Scripts/python.exe`.

```powershell
$python = '.venv/Scripts/python.exe'
$vizRepo = 'C:/path/to/viz_virtualserver'
$vizPython = "$vizRepo/.venv/Scripts/python.exe"
$demo = "$PWD/output/kaleidocycle-demo"
foreach ($state in @('A', 'B', 'C', 'D')) {
  & $python scripts/export_artwork_layout.py --layout kaleidocycle-state `
    --state $state --width-mm 240 --tetrahedron-count 8 `
    --job-template examples/assembled-artwork/truchet-recipe.json `
    --output-dir "$demo/$state/export"
  Push-Location $vizRepo
  & $vizPython -B -m viz_virtualserver.cli.domain_bundle `
    "$demo/$state/export/artwork-job.json" --output-dir "$demo/$state/producer"
  Pop-Location
  & $python scripts/prepare_layout_assets.py `
    --producer-bundle "$demo/$state/producer" `
    --handoff "$demo/$state/export/layout-handoff.json" `
    --output-dir "$demo/$state/assets"
}
Copy-Item examples/kaleidocycle/kaleidocycle.json "$demo/kaleidocycle.json"
& $python scripts/kaleidocycle_impose.py "$demo/kaleidocycle.json" `
  --output-dir "$demo/sheet"
```

Stop on an unsuccessful command before proceeding. Existing output directories
require an explicit `--overwrite` on the relevant command. Each state may use
its own recipe and seed; all four returned bundles must retain exactly the same
logical-layer catalog. No catalog renaming or implicit merge occurs.

The example config requires all four state asset directories relative to the
config. Each must contain one prepared surface per tetrahedron with matching
handoff and producer provenance. Count and physical width must match the export.
Letter, A4, A3, and tabloid use the existing booklet sheet dimensions.

## Coordinates and explicit profiles

Every intrinsic source canvas is a 128 by 128 square with a triangular crop.
Integer source vertices and integer built-in transforms make shared seams exact
for the producer's precision checks. These are design coordinates, not physical
96-dpi dimensions. `settings.source_unit_mm` records the physical scale; recipe
spacing in design units scales with it. For width 240 mm, one design unit is
approximately 0.22936 mm for eight cells, or 0.30364 mm for six.
`width_mm` includes the left glue tabs.

The producer generates one composition in a named assembled frame and clips it
into the triangles. Preparation restores local canvases. Imposition applies the
physical scale and translation to the flat net once; it never reapplies an
assembled view transform. Original SVG curves, clips, path IDs, logical layers,
and producer metadata remain available in the imposed artwork.

To supply a corrected viewing arrangement, copy the `layout` object out of an
export's `layout-handoff.json` into a separate JSON file. Change its `profile_id`,
`window`, per-panel `assembled_matrix`, and explicit `settings.adjacency` as needed.
Keep canonical panel identities, local crop/canvas geometry, and bindings.
Each adjacency entry is `[[panel_id, edge_index], [other_panel_id, edge_index]]`;
edge indices follow the crop's ordered vertices. One unique edge pair per cell must
cover all panels and meet in reverse endpoint order. Keep the status
`provisional` until a future physical acceptance workflow establishes validation.

Pass this file as `--profile corrected-A.json` alongside `--state A --width-mm 240`
and the matching `--tetrahedron-count` (eight for historical profiles).
The exporter validates declared seams, bounds, and invertible transforms. It does
not infer a fold state from flat sheet contact. Arbitrary profiles should use
exactly representable shared endpoints; the producer rejects ambiguous gaps.

## Outputs and acceptance

Generate a six-cell labeled diagnostic without accepting any folded view:

```powershell
& $python scripts/generate_kaleidocycle_orientation_fixture.py `
  --tetrahedron-count 6 --width-mm 240 `
  --output-dir output/hardware-acceptance/kaleidocycle-six
```

`panel-orientation/sheet/net-preview.svg` labels all 24 faces. Observation
templates start as `not-tested`; views and audits remain `provisional`.

- `sheet/design.svg`: artwork only, neutral layers, preserved physical placement.
- `sheet/design.json`: hashed artwork inventory and shared layer catalog.
- `sheet/design.imposition.json`: converter-compatible audit and panel geometry.
- `sheet/guides.svg`: separate cut, fold, and diagnostic glue-tab outlines.
- `sheet/net-preview.svg`: colored, labeled flat net for inspecting and printing
  a sacrificial fold sample; this diagnostic contains text and is not plot input.

Use the [neutral plotting workflow](neutral-logical-layer-plotting.md) to assign
pens and convert `design.svg`. Glue outlines overlap some construction edges;
select guide groups intentionally before plotting or cutting them. Guides do not
encode mountain versus valley folds. Follow the reference's assembly sequence.

Before accepting a physical profile, mark triangle IDs and asymmetric up/right
arrows, cut and assemble a sacrificial net, record each visible state's panel
order and reading frame, and verify a continuous motif across closure seams.
The four built-in states cover each artwork panel once. Transitions such as
A-to-B remain deferred; their IDs can be referenced by a later transition model.

The eight-page book is implemented as a separate PocketMod8 object; see the
[booklet reference](../reference/booklet-imposition.md).

For corner-aligned single nets or repeated copies, use the
[corner placement and packing guide](pack-kaleidocycles.md). It includes
committed one-, two- and three-copy Letter configs and a regeneration command.


## Three triangular Truchet samples on Letter

The artwork adapter accepts `truchet-triangular` and
`truchet-triangular-multiscale` recipes using a singular `curve_layer_id`.
Declare that ID in `logical_layers`, and supply `region_fills` (use `{}` for
curves only). Triangular fill keys are `vertex` and `interstitial`.

Generate curves-only, lightly filled, and multiscale samples with the sibling
viz_virtualserver checkout and its existing Python environment:

```powershell
uv run python scripts/generate_triangular_kaleidocycle_samples.py --viz-repo ../viz_virtualserver --output-dir output/triangle-review
```

Use `--viz-python PATH` to select a different producer environment. An existing
recognized sample directory requires `--overwrite`; unrelated destinations are
refused. Keep the output outside the producer repository.

Each sample exports four Aâ€“D handoffs, runs the producer, validates returned
assets, and imposes all 32 panels. All states share the same three artwork
layers, including empty fill layers in curves-only samples. Glue tabs stay blank.
The lightly filled recipe bounds its physical pen and clearance settings across
the affine panel maps for a nominal 0.3 mm pen.

`sheet-artwork/sheet-001/front/design.svg` contains the three nets without
construction guides; `sheet-proof/sheet-001/front/design.svg` includes separate
cut and fold layers. The Letter landscape sheet uses 5 mm margins and gutters.
Each occupied net is 213.531 Ã— 65.30 mm, including glue tabs. Print at 100%.
Individual nets, recipes, producer bundles, handoffs, and packing audits remain
under the output directory; `samples.json` records completion.

These samples use the existing **provisional** square-fan profiles. They do not
establish physical folded continuity or replace the sacrificial folding check
described above. Guide layers do not distinguish mountain and valley folds.

For the complete DPX-3300 command sequence, use
[Plot the three triangular Truchet kaleidocycles](plot-triangular-kaleidocycles.md).
# Construction guide visibility

See [guide modes](guide-modes.md) for opt-in minimal vertex marks or guide-free
output. Full guides remain the default; artwork scale and placement are preserved.

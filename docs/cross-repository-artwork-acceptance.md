# Cross-repository artwork acceptance

HAR-195 maintains a live contract matrix between the `viz_virtualserver` producer
and `plotter-workflow`. It uses the real producer CLI in its own Python environment,
then the normal downstream return, binding, booklet/J-card and neutral converter
inspection paths. It does not transmit HP-GL or establish physical acceptance.

Run from the **plotter-workflow checkout** using its Python environment. Supply an
existing producer checkout and its separately provisioned Python environment:

```powershell
$producerRoot = 'C:\path\to\viz_virtualserver'
$producerPython = Join-Path $producerRoot '.venv\Scripts\python.exe'
.venv\Scripts\python.exe scripts/verify_artwork_handoff.py `
  --producer-root $producerRoot --producer-python $producerPython `
  --output-dir output/cross-repo-acceptance
```

The command runs only `tests/cross_repo`, overrides inherited pytest selection
options, and returns nonzero for failures, errors, skipped tests, empty collection,
missing/duplicate/unexpected required cases, or unavailable prerequisites. The
required 21-case identity matrix is independent of recipe parameterization; update
it deliberately when extending coverage. `validation.json` records both Git commits and dirty
status, runner/fixture/test source SHA-256 values, elapsed time, counts and the
command. The historical v1 fixture has a separately pinned content digest (Git
newline conversion is permitted); its observed byte digest is also recorded.
`pytest.log` and `junit.xml` retain failure details. Output publication is
atomic; `--overwrite` only replaces a report created by this command. Generated
artwork lives in pytest temporary directories, not in the published report.

For one live regression during iteration:

```powershell
$env:ARTWORK_PRODUCER_ROOT = $producerRoot
$env:ARTWORK_PRODUCER_PYTHON = $producerPython
.venv\Scripts\python.exe -m pytest tests/cross_repo/test_live_handoffs.py -q
```

Ordinary pytest collection skips external cases when **neither** setting is present.
Partial or invalid configuration fails. A skipped local run is not cross-repository
acceptance; use the explicit command for that claim. No default pytest selection,
dependency, or full-suite rule is changed.

## Maintained matrix

Opaque versioned recipes are in
[`tests/fixtures/cross-repo/recipes.json`](../tests/fixtures/cross-repo/recipes.json).

| Boundary | Actual coverage |
| --- | --- |
| Shared composition | Truchet, ball-stick and CA: reading-spread export, real CLI, hash/catalog validation, semantic identity, crop offset restored exactly once, full intrinsic viewport, eight explicitly mapped booklet pages |
| Independent generation | All three generators: eight native J-card panels, independent composition request, audited return, native imposition and converter contract |
| Direct assets | All three: audited surfaces copied byte-for-byte into one inventory and explicitly mapped to eight booklet pages, without a generator call |
| Historical replay | Archived schema-v1 Truchet request, canonical request hash, live producer replay and unchanged archived handoff/audit bytes |
| Extensibility | A process-local test generator registration added to a mixed neutral job; a new reflected object profile using existing booklet bindings. Neither changes production registries or imposition dispatch |
| Owning errors | Unknown algorithm, invalid CA parameters and unsupported prism shared composition fail in the producer; corrupted surface hash, incompatible catalog and foreign request fail at consumer return before publication |
| CA series | Real generations 0–7 through HAR-209's maintained adapter, explicit physical order 8/1/2/3/4/5/6/7, audit/surface hashes, byte-preserved generation/birth/motif metadata, blank delta registration and neutral converter inspection |
| Empty CA seed | Empty seed at generation zero retains full canvases/catalog; ordinary booklet no-ink rejection remains in force |

The extension driver is only an acceptance fixture. Its mixed CA/probe job uses
the existing declared-channel projection, so it does not propose a new production
plugin mechanism. Direct aggregation accepts existing compatible catalogs; it does
not silently merge conflicting layer definitions.

## Replay and migration

Keep an archived schema-v1 `layout-handoff.json` intact. Run its exact
`producer_request` through `python -m viz_virtualserver.cli.domain_bundle`, then
return the bundle with that same handoff. Do not edit legacy composition flags
in-place or recompute an archive to pass validation. The maintained example is
[`booklet-v1.json`](../tests/fixtures/artwork-handoffs/booklet-v1.json).

For new jobs, pass the generator recipe unchanged to `write_layout_export`:

```python
from imposition.artwork_export import write_layout_export
from imposition.artwork_layout import resolve_booklet_spread

layout = resolve_booklet_spread(
    sheet_size="letter", pages=(8, 1), margin_mm=3.0, gutter_mm=2.0,
)
write_layout_export(layout, recipe, output_dir)
```

Schema-v2 handoffs express shared/independent composition separately from opaque
algorithm parameters. The producer owns recipe defaults and capability checks.
Two returned reading pages form a partial binding patch; fill all eight physical
page assignments explicitly before imposing a complete booklet. HAR-209 supplies
the generation-series mapping; independent artwork uses `SurfaceAsset` and
`prepare_independent_assets` without generation.

## Verification scope and integration

Run the gate plus affected handoff, binding, independent-asset, generation-booklet,
booklet/J-card, logical-layer/source and preserved-layout regressions, including
legacy/generic cases. Ruff covers changed Python files. No producer implementation
or shared production contract changes in HAR-195 require a full-suite run.

This branch is based on HAR-209 commit `17042f8`, which includes merged HAR-194
(`0894ff9`, main `69ef359`). Producer validation uses `42f372c`, whose shared-CA
content is merged on producer main `0240634`. Integrate HAR-209 before or alongside
HAR-195; HAR-210 calibration remains an independent branch. HAR-211 physical plots
remain in Backlog, and HAR-212 is deferred pending measured evidence of a pen-plan
gap. Software acceptance does not resolve either item.

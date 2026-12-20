# Impose sixteen neutral artworks on Letter

From this repository root, use its existing environment:

```powershell
$python = '.venv/Scripts/python.exe'
& $python scripts/impose_artwork_grid.py C:/path/to/grid.json --output-dir output/review-sheet
```

A linked worktree may use a shared interpreter path instead. Inputs are independent audited neutral bundles, not arbitrary SVGs. The fixed profile is portrait Letter215.9?279.4mm,4?4 row-major,6.35mm margins,3.175mm gutters,44mm maximum source viewport centred in each cell. Aspect and registration are preserved; sparse ink is not auto-enlarged. No generator whitelist or physical pen inference.

Manifest schema:

```json
{"schema_version":1,"items":[
  {"id":"sample-01","label":"First drawing","manifest":"../source/design.json","surface_id":"paper","scale":1.0}
]}
```

Supply exactly16 explicit entries with unique safe IDs. Manifest paths resolve relative to grid.json; scale defaults1 and must be greater than0 and at most1. Repeat sources deliberately or select different audited surfaces. Blank registered sources are retained. Complete catalogues are unioned, but colliding layer IDs must have identical metadata apart from ordinal; conflicts fail instead of silently changing pen meaning.

Plot only surfaces/sheet.svg. review.svg adds labels/cell guides and is not a plot input. design.json is the authoritative catalogue; surfaces/sheet.imposition.json is the ordinary neutral conversion audit. grid.json records matrices, rows/columns, labels, source hashes and effective mm/unit. inventory.json hashes published assets. sources contains selected immutable source bytes with their original audits; replay.json selects those archived snapshots. Some unselected surfaces from original multi-surface audits are not archived; replay uses only the selected surface.

```powershell
& $python scripts/impose_artwork_grid.py output/review-sheet/replay.json --output-dir output/review-replay
```

The plot SVG is byte-identical on replay; provenance paths in audits can change. Existing output is refused and input directories are protected. Sources are validated before copying; fragments render from those verified bytes. Resource limits bound source/copied bytes, catalogues, retained vertices and final output.

For software conversion, expose this environment's Scripts directory on PATH (vpype.exe is a subprocess), use the existing schema3 pen plan, and preserve portrait metadata:

```powershell
$env:PATH = "$PWD/.venv/Scripts;$env:PATH"
& $python scripts/dpx3300_convert.py --input-dir output/review-sheet/surfaces --file sheet.svg `
  --output-dir output/review-sheet/hpgl --page-size letter --paper-position center `
  --margin 4mm --absolute --pen-plan examples/penplans/ca-flash-sheet.penplan.json
& $python scripts/job_preflight.py output/review-sheet/hpgl/sheet.review.hpgl --write-report
```

The CA example plan maps ca-outline/ca-connection/ca-fill to proposed slot1 Micron05, nominal0.45mm. Use a compatible plan for other layer IDs. It cannot detect installed tools or measured nib width. The Letter device profile uses landscape machine axes: vpype rotates the complete portrait page90degrees without rescaling. Do not pass --landscape to misdeclare the source. No send/hardware action is included here.

Use [neutral logical-layer plotting](neutral-logical-layer-plotting.md) for the existing plan/sidecar/preflight contract. CA sources and an editable sixteen-item input are produced by viz_virtualserver/scripts/prepare_ca_flash_sheet.py after the checked mixed-lattice study. Source-to-paper spacing and pen clearance must be authored for the final placement scale.

For an exact offline route replay, pass the same `--routing-seed` on each
conversion. This controls vpype's randomized closed-path starts before path
sorting. Retain the seed with the replay recipe, along with the input SVG,
pen plan, device configuration and vpype version. The preflight report
still applies to the particular HP-GL file hash it records.

```powershell
& $python scripts/dpx3300_convert.py --input-dir output/review-sheet/surfaces --file sheet.svg `
  --output-dir output/review-sheet/hpgl-seeded --page-size letter --paper-position center `
  --margin 4mm --absolute --routing-seed 213 --pen-plan examples/penplans/ca-flash-sheet.penplan.json
```

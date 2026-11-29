# Prepare a generation booklet

Use the existing neutral booklet renderer with an explicit generation-to-page map.
The producer series manifest remains a generation inventory; physical pages are
always logical pages 1-8. Generation zero is a valid source and is never dropped
or implicitly shifted to page zero. The adapter has no CA algorithm registry or
imports; it consumes the audited generation-series contract and HAR-194 assets.

Save a versioned assignment file, as in
[the example](../../examples/generation-booklet/assignments.json):

```json
{"schema_version": 1, "assignments": [
  {"page": 1, "generation": 0, "surface_id": "paper"},
  {"page": 2, "generation": 1, "surface_id": "paper"},
  {"page": 3, "generation": 2, "surface_id": "paper"},
  {"page": 4, "generation": 3, "surface_id": "paper"},
  {"page": 5, "generation": 4, "surface_id": "paper"},
  {"page": 6, "generation": 5, "surface_id": "paper"},
  {"page": 7, "generation": 6, "surface_id": "paper"},
  {"page": 8, "generation": 7, "surface_id": "paper"}
]}
```

All eight pages must appear once; row order is preserved in the mapping and audit.
Repeated generations/surfaces are explicit valid choices. Add `"blank": true` to
a row to request an intentionally blank canvas with that generation/surface's
validated dimensions and full catalog. Its original audit and source hash remain
archived as reference proof. This differs from an empty delta, which copies the
producer's already-empty SVG unchanged. An entirely blank selection retains the normal renderer's "no plottable vector
paths" rejection and publishes no workflow; at least one page must contain ink.
Spreads and inferred generation order are rejected; split a spread into deliberate
individual-page choices before supplying assignments.

```powershell
& $python scripts/prepare_generation_booklet.py `
  --series ../viz_virtualserver/output/ca-pages/manifest.json `
  --assignments examples/generation-booklet/assignments.json `
  --output-dir output/ca-booklet --page-margin-mm 3
```

Options: `--sheet-size letter|a4|a3`, `--fit contain|cover`,
`--page-margin-mm` (default 0), and `--overwrite`. The Python API is
`imposition.generation_booklet.write_generation_booklet(series_manifest=...,
assignments=[...], output_dir=..., sheet_size="letter", fit="contain",
margin_mm=0., overwrite=False)`.

The command validates selected series audit hashes, generation/seed diagnostics,
neutral surface hashes, complete catalogs and intrinsic canvases. Source audit
and surface identities must be unambiguous. It rechecks copied audit proofs,
rejects path escapes and input/output overlap, and retains unused layer metadata.
No generation, source refit, crop restoration or physical pen assignment occurs.
Sources stay byte-identical except deliberately synthesized blanks. Existing
contain/cover fitting and physical page placement run once in the booklet renderer.

Output:

- `assets/`: authoritative normalized audit, exact source-audit archives, SVGs,
  layout and binding patch from the existing independent-asset preparer.
- `booklet.json`: complete individual-page mapping, consumable by the existing
  booklet CLI with the workflow directory as input.
- `booklet.svg`, `booklet.imposition.json`, `booklet.guides.svg`: normal imposed
  artwork, converter audit and separate construction guides.
- `preview.svg`: diagnostic visual copy of the imposed sheet; use `booklet.svg`
  for plot conversion. Physical page orientation remains the normal pocketmod8
  convention. This preview is not physical fold validation.
- `series.json`, `assignments.json`, `validation.json`: exact original series,
  explicit selection and per-page source hashes/proof paths. Synthetic blanks
  retain their referenced original audit under `series-audits/` and their source
  bundle under `blank-sources/`; blank reference paths use the workflow root.

Imposition manifest paths are relative to the workflow, so moving the complete
output directory retains converter validation. Each prepared SVG still points
to its one authoritative assets audit. The output directory is published only
after preparation, normal imposition, converter preflight and a 64 MiB cumulative
workflow-size check pass. An existing destination needs explicit overwrite; input
or staging failures preserve its previous complete contents. Per-input reads are
bounded by the existing 16 MiB handoff limit. Keep output outside the source series.

The existing booklet command can re-impose the mapping without regeneration:

```powershell
& $python scripts/booklet_impose.py output/ca-booklet `
  --output output/ca-booklet-reimposed.svg --guides
```

Legacy automatic L-system, generic SVG and direct neutral inputs retain their
existing entry points. Hardware preflight, pen planning, calibration and paper
fold acceptance remain downstream operator work (HAR-210/HAR-211).

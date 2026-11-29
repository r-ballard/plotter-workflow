# HAR-194 independent and returned artwork bindings

Date: November 28, 2026. Downstream base: `plotter-workflow` main `553f5a6`.
Branch: `feat/har194-asset-bindings`. Worktree: producer workspace
`.worktrees/har194-plotter`.

## Behavior

Explicit `panel_id -> SurfaceAsset(manifest, surface_id)` assignments normalize
separate audited bundles into one authoritative inventory. Unique target names
resolve repeated source IDs such as `paper`. SVG bytes, full logical catalogs
(including unused metadata), source audit bytes/hashes and semantic identities
survive. No generation, source fitting or crop restoration occurs for independent
inputs. Existing returned crops retain their request validation and restoration.

Independent bindings preserve physical fit/margins/rotation. Selected layouts
must be completely assigned; partial objects remain explicit partial patches.
Booklet targets are individual pages. Native J-card/kaleidocycle inputs must
already match exact panel dimensions. Native consumers verify layout hashes and
archived source proofs without requiring fictitious producer handoffs.

## Review and regression evidence

One fresh read-only review raised two critical and six important issues. All
were accepted and fixed in one material pass. Twenty-two new regression cases
failed before fixes; final focused coverage passes 66 tests in 1.98 seconds.
Coverage includes CLI input overlap, concurrent and late destination publication,
blank/visible invalid canvases, local references, typed unused catalog metadata,
nested immutable layout metadata, swapped returned surface IDs, supplemental
path escapes, actual native J-card/kaleidocycle rendering, native packing entry,
archived-proof tampering and identical J-card native fragments through both APIs.

## Final commands

Use the existing downstream virtual environment's Python and Ruff executables.
From the downstream worktree:

```powershell
& $python -m pytest tests/test_har194_review_regressions.py tests/test_independent_artwork_assets.py tests/test_artwork_layout_return.py tests/test_artwork_layout_bindings.py -q -p no:cacheprovider --tb=short
& $python -m pytest tests -q -p no:cacheprovider --durations=10 --tb=short
# Pass all 15 changed Python paths explicitly:
& $ruff check <changed-python-paths>
git diff --check
```

The final full downstream run passed **919 tests in 28.47 seconds**, zero warnings
or skips. This single full run was justified by the shared atomic-publication
race fix affecting exporters and packing consumers. Prior focused consumer
coverage passed 378 tests in 18.66 seconds before the review fixes; final full
coverage supersedes it. No producer full suite was run: producer code is unchanged.

Ruff passes all 15 changed Python files. Whole-tree `ruff check .` inherits the
outer viz repository's Ruff settings in this nested worktree and reports 140
findings, all in untouched files; this is not a clean whole-tree lint claim.
Explicit downstream/isolated Ruff configurations also expose unrelated existing
lint debt, so no unrelated cleanup was included. `git diff --check` passes.

## Actual CA corpus proof

Inputs are the existing producer audit fixtures under
`output/ca-corpus-audit/eight-generations/` and `empty-delta/`, produced from merged
viz main `c861858`. Each generation supplies its own valid audit and `paper` SVG.
The offline evidence script explicitly maps generation 0-7 to pages 1-8; HAR-209
will own a maintained selection adapter. Existing page fitting preserves a 3 mm
margin. All copied source SVGs are byte-identical to their inputs.

| Proof | Surfaces | Catalog channels | Archived audits | Semantic paths |
| --- | ---: | ---: | ---: | ---: |
| Generations 0-7 | 8 | 3 | 8 | 1,623 |
| Generations 0-6, empty final delta | 8 | 3 | 8 | 1,059 |

Per-generation retained path counts are 7, 36, 64, 148, 176, 260, 368 and 564.
The blank-delta variant omits the final 564 paths while preserving its assigned
page. Both actual imposed SVGs pass the normal converter's manifest-aware
`_neutral_context`, retaining the unused connection channel at ordinal 2 rather
than requiring active ordinal contiguity.

Local ignored artifacts under `output/har194-ca/`: `evidence_final.py`,
`results.json`, `generations-final.svg`, `blank-delta-final.svg`, matching
imposition audits/guides/prepared directories, `full-tests.log` and
`ruff-findings.json`. Automated committed fixtures cover the reusable behavior;
these local artifacts record the real cross-repository corpus run.

## Limits and next work

Windows publication and offline render/packing/converter paths were exercised.
Linux renameat2 execution, hardware output, physical folding and CI were not
run or assumed. HAR-209 owns generation selection; HAR-195 owns durable
cross-repository integration coverage; HAR-211 owns operator-observed physical
proofs. This branch is committed locally, with no push, PR or merge implied.

# HAR-209 generation-to-booklet validation

November 28, 2026. Downstream branch `feat/har209-ca-booklet`, based on HAR-194
`0894ff9` (PR31 open). Producer HAR-208 PR139 is separately open. Both milestone
PRs were mergeable when checked; no PR-triggered Actions runs were reported.
No PR was merged by this work.

## Behavior and decisions

A thin audited-series adapter accepts eight explicit ordered page/generation/
surface assignments, including generation zero, repeated sources and deliberate
blank rows. It uses HAR-194 independent normalization and the existing booklet
renderer and converter validation. No CA import/algorithm whitelist, common
binding contract changes, source refit, extra physical placement or legacy input
mode changes. Nonblank source bytes and full catalogs are preserved. Blank rows
preserve the referenced original audit/hash alongside a dimensioned blank source.

The complete workflow publishes atomically with one authoritative assets audit,
booklet mapping, imposed SVG/audit, separate guides, diagnostic preview, exact
series bytes and ordered source selection/proofs. Imposition source-manifest paths
are relative, retaining converter validation after staging rename or relocation.
Inputs cannot overlap output. Reads are bounded to 16MiB and the final workflow
to64MiB; renderer work limits remain active.

Ruling: an entirely empty selection keeps the existing renderer's no-plottable-
paths rejection and publishes no output. Individual blank/empty delta pages are
supported. This preserves existing renderer behavior rather than weakening it.

## Verification

Focused adapter coverage: **23 passed, 1 skipped in1.65s**. Final affected consumer
scope: **272 passed, 1 skipped in4.04s**, no warnings. Skip is native file-symlink
creation: this Windows account lacks privilege1314. Equivalent resolved-manifest
boundary behavior runs in a separate regression and passes. Changed Python files
pass Ruff and diff checks pass. No full-suite run or CI success was assumed.

From this downstream worktree, using its existing shared virtual environment:

```powershell
$affected = Get-ChildItem tests -File | Where-Object {
  $_.Name -match '^test_(generation_booklet|booklet.*|independent_artwork_assets|har194_review_regressions|artwork_layout.*|logical_layer_contract|imposition.*)\.py$'
} | ForEach-Object { $_.FullName }
& $python -m pytest @affected -q -p no:cacheprovider --tb=short --durations=5
& $ruff check imposition/generation_booklet.py scripts/prepare_generation_booklet.py tests/test_generation_booklet.py
git diff --check
```

Coverage includes ordinary L-system/generic/neutral booklet consumers, existing
asset and returned bindings, explicit numbering/order/repetition, empty pages,
corrupt audit/surface hashes, wrong generation/catalog/surface, path escapes,
malformed/typed diagnostics, changed source audits between selection and copy,
CLI assignment-input overlap, no-clobber and late-render failure atomicity, blank
reference archives, all-blank rejection and relative converter audit paths.

Thirteen initial mapping regressions failed before implementation. Three malformed
provenance cases reproduced further rejection issues and passed after validation
fixes. One fresh read-only final review raised one Important issue: a linked
`design.json` could escape after checking only its containing directory. The
resolved-boundary regression reproduced RED; complete manifest resolution and
containment checks now reject it before source loading. No deferred minors or
additional review round. Reviewer did not judge physical quality or maximum-size
throughput; neither is claimed.

## Actual CA corpus and CLI proofs

The existing producer generation0-7 corpus feeds the new normal CLI without hand
editing eight bundle audits or relaxing neutral validation:

```powershell
& $python scripts/prepare_generation_booklet.py `
  --series <producer>/output/ca-corpus-audit/eight-generations/manifest.json `
  --assignments examples/generation-booklet/assignments.json `
  --output-dir output/har209/eight-generations --page-margin-mm 3
```

Result: eight surfaces, three catalog channels, **1,623 semantic paths** in the
imposed SVG, plus preview/guides/mapping. Normal `_neutral_context` succeeds from
the published workflow. After the reviewed path fix, explicit overwrite repeated
the proof with the same count and valid relative source audit.

A fresh producer series using delta mode and a no-birth rule contains seven seed
paths at generation0, and empty generations1-7. All eight page assignments pass
through the same CLI: page1 retains7 paths; pages2-8 retain fixed viewports and
catalogs with0 semantic paths. The imposed sheet contains7 paths and passes normal
converter validation. This proves empty deltas, distinct from synthetic blanks.

Local ignored evidence: `output/har209/{eight-generations,delta-series,
delta-booklet,assignments.json,delta-job.json,consumers-final.log}`. Maintained
behavior is covered by committed synthetic fixtures and the example assignments.

No physical pen assignment, plot transport or paper folding was performed. Those
remain HAR-210/HAR-211. Maximum-size throughput was not benchmarked. Branch
integration depends on PR31; this task remains a separate commit/branch so its
mapping policy can be reviewed independently.

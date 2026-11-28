# HAR-194: authoritative prepared artwork assets

Base: plotter-workflow main `553f5a6`. Inline execution; one final fresh review.
Requirements: HAR-194 and docs/har191-layout-recipe-contract.md. HAR-209 owns
generation-to-physical-page selection; this task supplies generic normalization.

## Design and interfaces

Keep returned-source validation/restoration in `artwork_return`: it proves
correspondence to an exported request and restores rebased crop coordinates.
Add `prepare_independent_assets(layout, assets, output_dir, overwrite=False)`
with explicit panel -> `SurfaceAsset(manifest, surface_id)` assignments. Each
selected source must belong to its declared neutral audit and pass hash/catalog,
SVG and intrinsic-canvas validation. Copy independent SVG bytes unchanged; no
generation, automatic fitting, assembly transform or crop restoration occurs.
Existing physical placement remains the only fitting/scale operation.

Both paths call a common bounded/atomic prepared-bundle publisher. Target panel
IDs produce unique paths and authoritative surface identities, while original
source IDs/path metadata remain in the SVG and source provenance. Store every
distinct original source manifest by SHA-256 and record the source surface and
hash for each assignment. Repeated source placements are explicit and safe.
Require complete assignments for the selected layout, including blank assets;
existing partial-layout binding patches continue to report incomplete objects.
Catalog equality includes labels, ordinals and metadata; do not merge or flatten.

Add a separate thin independent-preparation CLI taking a resolved layout JSON
and a versioned asset map. Keep the existing returned-preparation CLI compatible.
Do not add generator switches, CA imports or physical pen/hardware operations.

## Tasks

1. Write failing independent preparation tests: multiple generation-style bundles
   with identical `paper` IDs; repeated/blank inputs; exact assignment and catalog
   validation; corrupt/foreign inputs; path escapes; no-clobber/failure atomicity.
2. Add source validation and common publisher; route returned preparation through
   it without changing existing schema/geometry/provenance behavior. Verify existing
   returned-artwork tests and the new independent tests.
3. Add CLI and docs. Exercise a real CA 0–7 series through one authoritative
   derivative and actual booklet imposition. Cover J-card and kaleidocycle binding,
   blank pages, source provenance and exactly-once placement using existing tests.
4. Run focused imposition/binding/object consumers and Ruff. No mandatory full
   suite: impact is bounded to prepared assets and their known consumers. Broaden
   only if a change/failure exposes uncertain shared-contract impact. Record
   count, duration, warnings and omissions; request a fresh final read-only review.
5. Commit locally and update Linear. No push/PR/merge or physical send is implied.

## Verification focus

- Same source IDs across distinct audits never collide in the prepared inventory.
- Source SVG bytes and original source/path/generation identities survive.
- Existing generated crops are restored exactly once; independent assets are not.
- All surfaces share one validated catalog and one authoritative derivative audit.
- Failure at any input/staging step preserves the existing destination and sources.
- Booklet/J-card/cootie/kaleidocycle bindings retain existing physical semantics.

## Execution ledger

Initial worktree: `.worktrees/har194-plotter` inside the writable producer workspace,
on isolated downstream branch `feat/har194-asset-bindings`; both original checkouts
are left unchanged. Existing plotter virtual environment is reused.

- Initial RED: all 12 independent preparation tests failed for the missing module.
  Shared publisher plus independent normalization passed existing returned/binding
  tests. Expanded focused coverage passes 39 cases, including real CLI and booklet
  imposition, blank/repeated sources, catalog/hash checks, staging failures and
  J-card/kaleidocycle binding identities.
- Ruling: independent binding patches replace sources while preserving existing
  physical fit/margin/rotation settings. Returned-crop patches retain their
  existing zero-extra-margin behavior. Three RED regressions exposed unwanted
  independent fit replacement and implicit spread splitting; they now pass.
  Independent spread-to-page conversion is explicit caller work (HAR-209).
- Ruling: preserve original independent SVG bytes and audit provenance; do not
  claim correspondence to a generated recipe return. Intrinsic source dimensions
  remain honest and physical fitting stays with the existing object consumer.
  Callers must choose the returned-restoration API for rebased generated crops.
- Source guides contain legacy non-UTF8 bytes; inserted ASCII documentation by
  byte-preserving replacement rather than reencoding unrelated content.

- Fresh final review: one pass completed, with two critical and six important
  findings. Accepted all eight: protect CLI layout/map inputs; prevent concurrent
  default publication from replacing a newly created destination; consume
  independent collections through real native J-card/kaleidocycle paths; validate
  degenerate/blank canvases and local references; compare complete JSON catalogs
  type-sensitively; thaw nested layout metadata; enforce returned surface/domain
  correspondence; constrain supplemental publication paths and collisions.
  The 22 review regressions failed before fixes. All now pass, with five further
  source-proof/final-commit regressions and J-card geometry equivalence coverage.
- Native consumer ruling: independent inputs must already match the exact native
  panel frame. Validate hashed layout and archived source proofs; never fabricate
  producer recipe/handoff files. Keep existing native profile, state, dimension
  and assembly placement checks. J-card uses independent mode. Arbitrary source
  fitting remains the established booklet behavior or explicit upstream work.
- Publication ruling: recheck destination protection/overwrite policy after
  staging; commit default publication using Windows no-replace rename (Linux
  renameat2 RENAME_NOREPLACE equivalent). Keep explicit overwrite rollback.
  This shared-writer behavior change justified one final downstream full suite,
  superseding the initially bounded-consumer verification scope in task 4.
- Final checks: 66 focused tests passed in 1.98s; full downstream suite 919 passed
  in 28.47s, zero warnings/skips. Changed Python files pass Ruff; whole-tree Ruff
  under inherited enclosing-viz settings reports 140 findings in untouched files.
  Actual CA generation and blank-delta booklet outputs retain 1,623 and 1,059
  semantic paths respectively and pass manifest-aware converter validation.
- All material review findings resolved; no additional review round. Physical
  hardware/folding evidence stays with HAR-211, and generation selection policy
  stays with HAR-209. Linux no-replace execution and CI were not run/assumed.
  See ../../validation/2026-11-28-har194-asset-bindings.md for evidence and scope.

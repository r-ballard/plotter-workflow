# HAR-209 Generation Booklet Implementation Plan

> Execute inline with TDD and one fresh final read-only review.

Base: plotter-workflow HAR-194 0894ff9, PR31 pending. Branch
feat/har209-ca-booklet is separate; producer PR139 supplies optional shared CA.
User requested PR publication followed by next roadmap work. HAR-209 supplies
explicit generation->logical-page mapping, not implicit generation selection.

## Design

A generic generation-series adapter consumes the producer's version-1 pages
inventory plus eight explicit ordered assignments: {page, generation, surface_id,
blank?}. Generation zero and repeated generations are valid. A blank assignment
retains the chosen generation's validated canvas/catalog but emits no drawable
content. It is recorded as synthetic blank with original audit/source provenance.
All eight physical pages 1-8 are required once. Spreads are rejected; no implicit
conversion of reading spreads or seed/page renumbering. Global contain/cover fit,
page margin and sheet size use existing booklet settings.

Validate bounded series/assignment JSON, unambiguous generation/index/path/hash,
selected audits, generation diagnostics and declared surfaces. Never import CA or
modify the imposition algorithm registry. Reject path escapes, foreign/corrupt
assets, catalog conflicts and input/output overlap. Reuse SurfaceAsset and
prepare_independent_assets; copy semantic source SVG bytes unchanged except
explicit synthetic blanks. Preserve full series bytes and ordered selection,
source audit hashes and blank provenance. No weak validation or catalog merging.

Publish a complete workflow directory atomically: assets/, booklet.json,
booklet.svg, booklet.imposition.json, separate guides, diagnostic preview.svg,
series.json, assignments.json, and validation.json. Rewrite imposition audit's
source manifest path to a relocatable relative assets/design.json before moving
staging. Validate through the normal converter. CLI prepares and imposes in one
call; the normal booklet CLI can also consume the resulting booklet.json.
No pen/hardware sends. 64MiB final workflow cap; existing renderer limits apply.

## Tasks and review focus

- [x] RED: explicit order/zero/repetition/blank, full catalog and generation paths,
  input overlap, corrupt hash/foreign generation/path escape, exact assignment.
- [x] Add imposition/generation_booklet.py and scripts/prepare_generation_booklet.py
  with bounded reads, normalization and outer atomic publication. GREEN focused tests.
- [x] Exercise actual 0-7 CA series through CLI, preview/imposition/converter;
  regress existing booklet generic/L-system/neutral plus asset/binding consumers.
- [x] One fresh final review; fix material findings RED/GREEN, run affected tests
  and changed-file Ruff. Scope tests, no automatic full suite. Commit locally;
  update Linear. Keep PR31 prerequisite visible; no merge without instruction.

Review conditions: staging rename must leave valid relative audit paths; blank
source provenance must retain its original proof; empty delta catalogs must stay
complete; changed sources between validation/copy must fail; malformed/large
series must fail before touching destination. Keep unrelated input modes intact.

## Ledger

Approach: wrapper on HAR-194 normalization plus existing renderer; direct renderer
loosening would bypass the authoritative-manifest contract, and producer-side
physical page policy would cross the established repository boundary. Existing
explicit ticket scope and request to proceed supply authorization. No shared
binding contract changes are intended.

- Initial 13 mapping tests failed for missing adapter, then passed. Added three
  malformed diagnostic/typed-seed RED cases and fixed contextual rejection;
  late render failures, changed-source proof checks and CLI input overlap pass.
- Actual existing CA0-7 CLI produced eight surfaces/1,623 paths and converter
  preflight passed. Fresh producer delta0-7 produced seven seed paths on page1
  and dimensioned empty pages2-8; normal wrapper/converter passed.
- Affected consumer scope passed269 tests in4.13s, zero warnings/skips before
  final review changes. Only new adapter/CLI production files; no common contract
  or legacy input handler changes.
- One fresh final review: accepted one Important finding, complete generation
  audit path could be a file symlink outside the bounded series directory.
  A platform-independent resolved-boundary regression reproduced RED; resolve
  and bound the complete audit path before loading it. Native file-link test
  cannot create a symlink on this Windows account (privilege1314), so it skips;
  equivalent resolved-path behavior is exercised explicitly and does not skip.
- Ruling: retain normal no-ink rejection for an entirely empty booklet, rather
  than changing the shared renderer. Individual explicit blank/empty delta pages
  remain supported. A complete blank selection produces no output directory.
- Review set aside physical fold/plot quality and maximum-size throughput.
  No hardware/fold acceptance claimed; conservative byte/work limits retained;
  production maximum throughput was not benchmarked. No deferred minor findings.

- Final affected checks after review fix:272 passed,1 native-symlink privilege
  skip in4.04s, no warnings. Equivalent resolved-boundary regression runs. Scoped
  Ruff and diff checks pass. Both actual series CLI/converter proofs reran with
  unchanged1,623/7 path counts. See ../../validation/2026-11-28-har209-generation-booklet.md.

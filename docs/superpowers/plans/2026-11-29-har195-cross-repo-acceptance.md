# HAR-195 maintained cross-repository acceptance plan

> Inline execution, scoped verification and one fresh final review.

Base downstream HAR-20917042f8 on merged HAR-194 contract; producer merged shared
CA main0240634. HAR-209 is intentionally included for the actual series adapter
acceptance. HAR-210 remains independent; HAR-211 and HAR-212 stay in Backlog.

## Design

Promote temporary compatibility probes into downstream maintained recipes, test
helpers and live subprocess acceptance tests. Keep ordinary unit tests as local
boundary coverage. Add an explicit command requiring producer checkout/Python;
it invokes only the cross-repository module, records both revisions/source hashes,
logs and built-in JUnit results, and fails on missing prerequisites, failures,
zero executed cases or skips. Default pytest may skip these external integration
cases only when neither producer setting is provided; explicit gate never does.
No automatic full-suite rule, dependencies, CI assumptions or hardware steps.

Matrix: real Truchet, ball-stick and CA shared booklet exports/returns, independent
eight-panel native J-card exports/returns/imposition, and direct aggregation of
already-generated audited sources without a producer invocation. Validate exact
request correspondence, hashes, catalogs, surface inventory, semantic attributes,
intrinsic dimensions, crop restoration once and neutral converter contracts.

Add archived v1 live producer replay and v2 migration fixture examples. Add a
small test-only producer registry extension through an external driver and a new
generic object-layout fixture; demonstrate no downstream algorithm switches or
producer object-specific edits. Exercise unsupported shared modes and invalid
producer rules at the producer boundary; corrupt/hash/catalog/foreign surfaces
at the consumer boundary. Cover CA seed0/empty delta, generation/birth/motif
attributes and real series0-7 -> HAR-209 booklet, preserving explicit page order.

## Tasks and verification

- [x] RED tests for explicit gate prerequisite/result handling; implement the
  small report command and reject skipped/empty acceptance results.
- [x] Maintained opaque recipe fixtures, optional external producer helper and
  actual matrix, legacy replay, extension/object and failure-boundary tests.
  Run the actual acceptance command with the two real repository environments.
- [x] Migration/replay how-to and recorded revisions/evidence; affected handoff,
  binding/booklet/J-card/neutral and runner tests, scoped Ruff. One final review,
  material fixes RED/GREEN, commit locally and update Linear. No push/merge implied.

## Review focus

No false green from skips/empty results or invalid subprocess setup. Avoid
in-process producer imports that accidentally use the wrong checkout. Cached
producer fixtures must be immutable between tests; tampering uses independent
copies. Direct aggregation proves zero producer invocation. Test-only extension
must not change either production registry or leak into later cases. Recorded
revisions and source hashes must describe the tested working trees. Output reports
must not overwrite inputs; failure evidence should remain inspectable.

## Ledger

Approach: maintained downstream acceptance module with real producer subprocess,
not duplicated producer implementations or regenerated fixture mocks. Explicit
acceptance command records provenance/JUnit; standard default pytest semantics
remain untouched. Existing user direction and HAR-195 scope authorize execution.

Runner RED: seven missing-module failures before implementation; GREEN7/7 in1.44s.
Live fixture iteration corrected consumer API assumptions (partial spread binding,
`source` mapping key and polygon domain schema); no production contract defect.
Actual gate21/21 in17.719s elapsed before final review; no skips or warnings.
Affected consumer scope334 passed/1 skipped in7.11s. The skip is Windows file
symlink privilege unavailable; the equivalent resolved-boundary regression passed.

Final review: three material findings accepted, no deferred minors. Fixed reduced
matrix false positives with an independently required JUnit identity set; guarded
actual subprocess creation in direct aggregation; pinned historical fixture content
independently and added its byte digest to report provenance. Five review regression
cases RED (5fail/7pass), then GREEN12/12 in1.19s. New subprocess regression proved
an injected generation process escaped the old helper-only guard. Historical pin
allows Git CRLF/LF conversion while preserved archive copies remain byte exact.
Final affected-scope/gate/Ruff verification and local commit follow; no re-review,
no full suite, no hardware or publication.

Final verification: strict required-matrix gate21 passed in17.81s (18.129s command
elapsed), zero skips/warnings/missing/unexpected/duplicate cases. Consumer scope
339 passed/1 Windows privilege skip in7.28s, no warnings. Scoped Ruff check and
format check clean for all7 changed Python files. Relevant omitted coverage: full
producer/downstream suites, hardware, serial transport and calibration branch;
no production generator/imposition contract was changed. Report retained locally
at `output/har195/acceptance/` with logs/JUnit/revisions and source hashes. The
report truthfully records precommit consumer17042f8 plus dirty working-tree source
hashes, producer42f372c clean; final documentation ledger edits do not alter tested
source hashes. No CI result assumed. One review completed and all3 findings fixed.
Branch retained locally for integration with HAR-209; no push/PR/merge requested.

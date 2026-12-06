# Bounded physical guide vertex marks

Implement only imposition/guide_marks.py, exporting
`vertex_mark_segments(segments, length_mm=1.0)`; Python3.12 standard library only.
Input is a builtin list/tuple with at most8192 segments, each a builtin list/tuple
of exactly two endpoints, each endpoint a builtin list/tuple of exactly two plain
int/float coordinates (no bool or numeric subclasses), finite and abs<=1000000.
length_mm is plain int/float, finite and0<value<=5. Raise ValueError for all invalid
inputs, overflow and unresolvable nonzero marks. No input mutation or external effects.

Convert coordinates to float. Canonicalize each nonzero edge by lexicographically
sorting its endpoints; deduplicate reversed/duplicate edges; process edges in sorted
order. Ignore zero-length edges. For each edge A->B of length L=math.hypot(dx,dy),
d=min(length_mm,L/2). Return two segments `(A,A+d*(B-A)/L)` and
`(B-d*(B-A)/L,B)` in that order. Direction normalization before multiplication avoids
unnecessary numerical instability. If a nonzero stub collapses to identical floating
endpoints, raise ValueError rather than emit a degenerate segment. No extension past
endpoints, no crossing or global graph simplification. Entire result is a tuple of
two-point tuples of float pairs. Empty input returns (). Canonical output must be
stable across reversed input order and reversed endpoints.

Keep implementation within150lines/12000bytes. Read only this brief and your allowed
output. Run the registered check, use feedback for at most2attempts/12rounds under
600seconds, then return concise status. Checks are staged for execution but are not
model-readable. No extra prose round is needed once all registered checks pass.

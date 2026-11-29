# CA pen and spacing coupon run sheet

Software preparation only. No hardware has been sent or measured. Use the existing
plotter playbook, neutral plotting and job-preflight guides before any transport.
This pack uses the documented Micron software-force example at65gf; verify that
setting is appropriate, confirm AUTO OFF and the actual carriage before sending.
No force/setup acknowledgement is supplied by this builder.

Load003,02,08,12 into slots1-4 as printed in the resolved plans. Their user-supplied
nominal sizes are0.15,0.30,0.50,0.70mm; these are not measured paper marks. Use a
SEPARATE sheet for every HP-GL pass. Never overprint the comparison pens. Start
with one sacrificial coupon, inspect its HP-GL preview and preflight, then stop
and measure before running the rest. Keep guides separate from artwork.

Controls by page/panel:1 upright F and known horizontal length (seed generation0);
2 nested cell-size ladder;3 top-to-bottom hatch-spacing ladder;4 outline hole;
5 filled hole with requested source clearance;6 sparse causal branches;
7 stochastic patch;8 genuinely empty delta with the full viewport/catalog.
Booklet page orientations follow pocketmod8; J-card front is native exact scale.
Expected physical dimensions and source-to-mm matrices are in validation.json.
Preview stroke width is styling, not a nib measurement.

Copy observations.template.json to a separate observations file; retain generated
plot-pass artifacts unchanged. Record paper, adapter/tool identity and measured
line width from isolated straight strokes, not crossings. For every coupon,
measure the F top bar three times and enter all readings. Compare with the
per-pass reference.expected_length_mm; record repeat_spread=max-min.

The current profile has0.025mm plotter units. Its2-unit software coordinate
rounding envelope is0.05mm, not a mechanical repeatability guarantee. Before a
full artwork proof require scale error abs(mean-expected) <= max(2*unit,repeat_spread),
and choose only measured-open hatch/hole features with gap >=
4*max(2*unit,repeat_spread). If there is no such rung, stop: increase spacing or
use a finer pen and regenerate. Do not relax the gate automatically. Record
orientation, clipping, hole closure, hatching density and blank-page registration.

Nominal estimates guide inspection only. Centerline hatch gap is spacing-width;
fill-to-geometric-boundary clearance is requested distance-width/2; the gap to a
same-pen outline is requested distance-width. Use the measured line width before
accepting those gaps. Deliberately tight coupon rungs can close; that is a recorded
calibration result, not proof that all production settings are safe.

Run normal offline preflight again on each immutable HP-GL with its matching
resolved plan and placement sidecars. A successful software report still requires
operator carriage/force confirmation. Physical plotting, observations and full-art
acceptance are HAR-211; no automatic sender is part of this calibration command.


Offline command examples (from the downstream repository, with its Python):

```powershell
& $python scripts/prepare_ca_calibration.py --verify <pack>
& $python scripts/job_preflight.py <pack>/booklet/plot-passes/booklet.pen-003.hpgl `
  --vpype-config <pack>/profile/vpype.toml
```

After the physical carriage/force check, operator confirmation belongs in the
normal reviewed preflight/send procedure from the playbook; it is not supplied
by this builder. Do not use --write-report inside the immutable generated pack.
Record the instrument, its resolution and measurement method in the separate
observations file, along with operator/date and paper. Do not overwrite generated
preflight/placement/pen-plan artifacts with paper measurements or confirmations.

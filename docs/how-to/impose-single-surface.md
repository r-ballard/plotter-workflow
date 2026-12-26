# Place a native surface on a standard sheet

Use this command for a single audited surface from a native artwork bundle.
The artwork keeps its own viewport and logical layers. This command supplies
the paper size, orientation, scale and placement. The pen plan is supplied at
conversion.

```powershell
uv run --locked python scripts/impose_single_surface.py path/to/design.json panel --output-dir output/section --margin-mm 4
uv run --locked python scripts/impose_single_surface.py path/to/design.json panel --output-dir output/section-a4 --sheet a4 --orientation portrait --position-mm 10 25
```

The first command centers the selected surface on landscape US Letter. The
second places its top-left corner 10 mm from the left and 25 mm from the top.
Both use the default scale of 1 mm per source unit. Use `--mm-per-unit` for an
explicit scale. Placement fails if the whole viewport cannot fit inside the
sheet margins at the requested scale.

The fresh output contains `sheet.svg`, `sheet.imposition.json` and a copy of
the selected source with its original manifest. Supply `sheet.svg` and a pen
plan to the standard offline converter.

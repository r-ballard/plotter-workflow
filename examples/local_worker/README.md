# Local worker examples

`preview_width.py` is a standalone standard-library helper. It converts an explicit
physical stroke width through a declared uniform affine DU-to-mm transform. It does
not choose a fit, pen, measured nib width or page placement, and does not touch transport.

```python
import runpy

stroke_width_du = runpy.run_path("examples/local_worker/preview_width.py")["stroke_width_du"]
assert stroke_width_du(0.3, [0.5, 0, 0, 0.5, 10, 10]) == 0.6
```

Plain numeric types, finite positive scales/results, rotation/reflection and individually
normalized orthogonality are required. Invalid data raises ValueError. The protected
gate includes extreme scales, subnormal values, under/overflow, shear and type subclasses.
Nominal width examples are not calibration or physical-print approval. HAR-212 stays deferred.

```powershell
python tests/local_worker_contracts/plotter-width/check.py examples/local_worker/preview_width.py
python -m pytest tests/test_local_worker_preview_width.py -q
```

Locally generated under HAR-265, independently reviewed, then mechanically cleaned
for repository style. Protected test logic matches the v2/v1 gates in local-llm, modulo mechanical
formatting and standard-library import sorting; no cases were removed or relaxed. No production callers are changed.

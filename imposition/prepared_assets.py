"""One authoritative neutral asset inventory and binding patch, published atomically."""

from pathlib import PurePosixPath

from logical_layer_contract import load_logical_layer_manifest, validate_surface_against_manifest

from .artwork_bindings import build_layout_bindings
from .artwork_io import atomic_directory, json_bytes
from .source import inspect_svg_source

MAX_PREPARED_BYTES = 64 * 1024 * 1024


def publish_prepared_assets(
    *,
    layout,
    prepared,
    catalog,
    contract,
    provenance,
    source_files,
    panel_records,
    output_dir,
    overwrite=False,
    protected=(),
    extra_manifest=None,
    preserve_placement=False,
):
    paths = {p.panel_id: f"surfaces/{p.panel_id}.svg" for p in layout.panels}
    if len(prepared) != len(paths) or {name for name, _, _ in prepared} != set(paths.values()):
        raise ValueError("prepared assignments must match layout panels exactly")
    bindings = build_layout_bindings(layout, paths, preserve_placement=preserve_placement)
    derivative = {
        "schema": "plotter-workflow/assembled-artwork-assets/v1",
        "schema_version": 1,
        "logical_layer_contract": contract,
        "logical_layers": catalog,
        "surfaces": [record for _, _, record in prepared],
        "adapter_provenance": provenance,
    }
    extra = extra_manifest or {}
    if derivative.keys() & extra.keys():
        raise ValueError("asset metadata cannot replace authoritative inventory fields")
    derivative.update(extra)
    files = dict(source_files)
    names = set()
    for name, data in files.items():
        if (
            not isinstance(name, str)
            or not name
            or "\\" in name
            or ":" in name
            or PurePosixPath(name).is_absolute()
            or ".." in PurePosixPath(name).parts
            or str(PurePosixPath(name)) != name
            or name.split("/")[0].lower()
            in {"design.json", "bindings.json", "asset-preparation.json", "surfaces"}
            or not isinstance(data, bytes)
        ):
            raise ValueError(
                "supplemental paths must be safe relative names outside reserved paths"
            )
        key = name.casefold()
        if key in names:
            raise ValueError("supplemental path collision")
        names.add(key)
    if any(
        str(parent).casefold() in names
        for name in files
        for parent in PurePosixPath(name).parents
        if str(parent) != "."
    ):
        raise ValueError("supplemental file/directory collision")
    files.update(
        {
            "design.json": json_bytes(derivative),
            "bindings.json": json_bytes(bindings),
            "asset-preparation.json": json_bytes(
                {
                    "schema_version": 1,
                    "adapter": derivative["schema"],
                    "provenance": provenance,
                    "panels": panel_records,
                    "complete_imposition_manifest": bindings["complete"],
                }
            ),
        }
    )
    total = sum(len(data) for _, data, _ in prepared) + sum(map(len, files.values()))
    if total > MAX_PREPARED_BYTES:
        raise ValueError("prepared bundle exceeds cumulative size limit")

    def write(stage):
        (stage / "surfaces").mkdir()
        for name, data, _ in prepared:
            (stage / name).write_bytes(data)
        for name, data in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        manifest = load_logical_layer_manifest(stage / "design.json")
        for name, _, _ in prepared:
            validate_surface_against_manifest(stage / name, manifest)
            if preserve_placement:
                from .independent_svg import validate_independent_svg

                validate_independent_svg((stage / name).read_bytes(), stage / name)
            if inspect_svg_source(stage / name) is None:
                raise ValueError("prepared artwork requires an explicit intrinsic canvas")

    return atomic_directory(output_dir, write, overwrite=overwrite, protected=protected)

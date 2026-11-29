"""Reproducible CA source -> two physical layouts -> reviewed offline plot passes."""

import hashlib
import math
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

from pen_plan import validate_resolved_sidecar_for_hpgl

from scripts import booklet_impose as booklet
from scripts.dpx3300_convert import _neutral_context
from scripts.job_preflight import run_job_preflight

from ..artwork_export import write_layout_export
from ..artwork_io import atomic_directory, check_destination, json_bytes, read_json
from ..artwork_layout import MM_TO_PX, ArtworkLayout, PanelLayout, affine
from ..independent_assets import SurfaceAsset, prepare_independent_assets
from ..jcard_artwork import resolve_jcard_layout
from ..jcard_config import load_jcard_config
from ..jcard_impose import impose_jcard
from .artifacts import convert_placement, relocate_json_paths
from .metrics import assess_spacing, booklet_matrix
from .recipes import INVENTORY, SELECTED, calibration_recipe, pen_plan

ROOT = Path(__file__).resolve().parents[2]


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _path_count(path):
    return sum(1 for node in ET.parse(path).iter() if node.get("data-viz-path-id"))


def _case_metrics(control, matrix):
    scale = math.hypot(matrix[0], matrix[1])
    result = {
        "source_to_mm_matrix": matrix,
        "mm_per_source_unit": scale,
        "cell_sizes_mm": [s * scale for s in control["cell_sizes_units"]],
        "hatch_spacings_mm": [s * scale for s in control["hatch_spacings_units"]],
        "requested_clearance_mm": control["requested_clearance_units"] * scale,
        "measurement_status": "pending",
        "cell_openings_nominal_mm": {
            model: [
                s * scale - next(p["nominal_width_mm"] for p in INVENTORY if p["model"] == model)
                for s in control["cell_sizes_units"]
            ]
            for model in SELECTED
        },
    }
    if "hole_size_units" in control:
        result["hole_size_mm"] = control["hole_size_units"] * scale
        result["hole_openings_nominal_mm"] = {
            model: result["hole_size_mm"]
            - next(p["nominal_width_mm"] for p in INVENTORY if p["model"] == model)
            for model in SELECTED
        }
    result["nominal_pen_comparisons"] = {
        model: [
            assess_spacing(
                scale_mm_per_unit=scale,
                spacing_units=spacing,
                clearance_units=control["requested_clearance_units"],
                nominal_width_mm=next(
                    p["nominal_width_mm"] for p in INVENTORY if p["model"] == model
                ),
            )
            for spacing in control["hatch_spacings_units"]
        ]
        for model in SELECTED
    }
    return result


def verify_calibration_pack(root):
    root = Path(root).resolve()
    manifest = read_json(root / "validation.json")
    if (
        not isinstance(manifest, dict)
        or type(manifest.get("schema_version")) is not int
        or manifest["schema_version"] != 1
        or manifest.get("software_status") != "validated"
        or manifest.get("hardware_accepted") is not False
        or not isinstance(manifest.get("files"), dict)
        or not isinstance(manifest.get("plot_passes"), list)
        or len(manifest["plot_passes"]) != 8
    ):
        raise ValueError("invalid calibration manifest or incomplete plot passes")
    expected = {
        f"booklet/plot-passes/booklet.pen-{model}.hpgl": ("booklet", slot, model)
        for slot, model in enumerate(SELECTED, 1)
    }
    expected.update(
        {
            f"jcard/front/plot-passes/design.pen-{model}.hpgl": ("jcard", slot, model)
            for slot, model in enumerate(SELECTED, 1)
        }
    )
    entries = manifest["plot_passes"]
    if any(not isinstance(item, dict) or item.get("hpgl") not in expected for item in entries) or {
        item["hpgl"] for item in entries
    } != set(expected):
        raise ValueError("calibration passes must cover four distinct pens in both placements")
    required = {
        "profile/vpype.toml",
        "profile/micron-force-example.json",
        "inventory.json",
        "producer-request/artwork-job.json",
        "producer-bundle/design.json",
        "jcard-assets/design.json",
        "booklet/assets/design.json",
        "RUN-SHEET.md",
        "observations.template.json",
        "booklet/booklet.svg",
        "booklet/booklet.imposition.json",
        "jcard/front/design.svg",
        "jcard/front/design.imposition.json",
    }
    for name in expected:
        base = name[:-5]
        required.update(
            base + suffix
            for suffix in (
                ".hpgl",
                ".resolved.penplan.json",
                ".placement.json",
                ".preflight.json",
                ".metrics.json",
                ".preview.svg",
            )
        )
    actual = {
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file() and p != root / "validation.json"
    }
    if set(manifest["files"]) != actual or not required <= actual:
        raise ValueError(
            "calibration artifact hash inventory is incomplete or has unrecorded files"
        )
    for name, digest in manifest["files"].items():
        if (
            not isinstance(name, str)
            or not name
            or "\\" in name
            or ":" in name
            or PurePosixPath(name).is_absolute()
            or ".." in PurePosixPath(name).parts
            or str(PurePosixPath(name)) != name
            or not isinstance(digest, str)
            or not re.fullmatch("[0-9a-f]{64}", digest)
        ):
            raise ValueError("calibration artifact path/hash is invalid")
        path = (root / name).resolve()
        if not path.is_relative_to(root) or _hash(path) != digest:
            raise ValueError("calibration artifact hash/path mismatch")
    for item in manifest["plot_passes"]:
        hpgl = root / item["hpgl"]
        placement, slot, model = expected[item["hpgl"]]
        if item.get("placement") != placement or item.get("physical_slot") != [slot]:
            raise ValueError("calibration pass placement/slot differs from selected pen")
        plan = validate_resolved_sidecar_for_hpgl(hpgl)
        if plan.pass_id != "pen-" + model or plan.physical_slots != (slot,):
            raise ValueError("resolved calibration pass differs from expected selected pen")
        source = Path(plan.source_svg).resolve()
        if not source.is_relative_to(root) or not source.is_file():
            raise ValueError("resolved calibration source path does not resolve within pack")
        report, _ = run_job_preflight(
            hpgl, config_path=root / "profile/vpype.toml", operator_confirmed=False
        )
        if report.ready_to_send or report.operator_confirmation_status != "required-before-send":
            raise ValueError("physical setup must remain unconfirmed in offline pack")
    return manifest


def build_calibration_pack(*, producer_root, producer_python, output_dir, overwrite=False):
    producer_root = Path(producer_root).resolve()
    producer_python = Path(producer_python).resolve()
    destination = check_destination(output_dir)
    if (
        not (producer_root / "viz_virtualserver/cli/domain_bundle.py").is_file()
        or not producer_python.is_file()
    ):
        raise ValueError("provide an existing producer checkout and its Python interpreter")
    force_source = ROOT / "examples/penplans/micron-eight-software.penplan.json"
    config_source = ROOT / "vpype.toml"

    def build(stage):
        (stage / "profile").mkdir()
        (stage / "profile/vpype.toml").write_bytes(config_source.read_bytes())
        (stage / "profile/micron-force-example.json").write_bytes(force_source.read_bytes())
        inventory = list(INVENTORY)
        inventory[-1] = {
            **inventory[-1],
            "reported_width": "-.45mm",
            "notes": "Unresolved notation; PN is not selected in this pack.",
        }
        (stage / "inventory.json").write_bytes(json_bytes(inventory))
        placeholder = stage / "placeholder.json"
        placeholder.write_text("{}", encoding="utf-8")
        config = load_jcard_config(
            {
                "schema_version": 1,
                "sheet": "a3",
                "faces": "front",
                "guides": {"cut": False, "fold": False, "registration": False},
                "front_artwork": {"template": str(placeholder), "mode": "independent"},
            },
            base_dir=stage,
        )
        layout = resolve_jcard_layout(config, "front")
        template, controls = calibration_recipe(layout)
        (stage / "recipe.json").write_bytes(json_bytes(template))
        export = write_layout_export(layout, template, stage / "producer-request")
        command = [
            str(producer_python),
            "-m",
            "viz_virtualserver.cli.domain_bundle",
            str(export / "artwork-job.json"),
            "--output-dir",
            str(stage / "producer-bundle"),
        ]
        produced = subprocess.run(command, cwd=producer_root, capture_output=True, text=True)
        if produced.returncode:
            raise ValueError("CA production failed: " + produced.stderr[-2500:])
        (stage / "producer-command.json").write_bytes(json_bytes(command))
        (stage / "producer-revision.json").write_bytes(
            json_bytes(
                {
                    "commit": subprocess.check_output(
                        ["git", "-C", str(producer_root), "rev-parse", "HEAD"], text=True
                    ).strip()
                }
            )
        )
        source = stage / "producer-bundle/design.json"
        jcard_assets = prepare_independent_assets(
            layout=layout,
            assets={p.panel_id: SurfaceAsset(source, p.panel_id) for p in layout.panels},
            output_dir=stage / "jcard-assets",
        )
        impose_jcard(config, assets_by_face={"front": jcard_assets}, output_dir=stage / "jcard")
        book = stage / "booklet"
        book.mkdir()
        panels = tuple(
            PanelLayout(
                f"page-{i}",
                p.canvas_polygon,
                p.crop_polygon,
                (1, 0, 0, 1, 0, 0),
                {"kind": "booklet-page", "page": i},
            )
            for i, p in enumerate(layout.panels, 1)
        )
        width = max(p.canvas_polygon[1][0] for p in panels)
        height = max(p.canvas_polygon[2][1] for p in panels)
        book_layout = ArtworkLayout(
            "ca-calibration-pages", "svg-px", (0, 0, width, height), panels, "validated", {}
        )
        prepare_independent_assets(
            layout=book_layout,
            assets={
                f"page-{i}": SurfaceAsset(source, p.panel_id)
                for i, p in enumerate(layout.panels, 1)
            },
            output_dir=book / "assets",
        )
        mapping = {
            "schema_version": 1,
            "layout": "pocketmod8",
            "pages": [
                {
                    "page": i,
                    "source": f"assets/surfaces/page-{i}.svg",
                    "fit": "contain",
                    "margin_mm": 3.0,
                    "gutter_mm": 0.0,
                }
                for i in range(1, 9)
            ],
        }
        (book / "booklet.json").write_bytes(json_bytes(mapping))
        entries = booklet.load_manifest(
            book,
            book / "booklet.json",
            default_fit="contain",
            default_margin_mm=3.0,
            default_gutter_mm=0.0,
        )
        booklet.render_booklet(
            entries,
            book / "booklet.svg",
            sheet_name="letter",
            quantization_mm=0.01,
            write_guides=True,
            overwrite=False,
        )
        audit = read_json(book / "booklet.imposition.json")
        audit["source_manifest_path"] = "assets/design.json"
        (book / "booklet.imposition.json").write_bytes(json_bytes(audit))
        plan = pen_plan(read_json(force_source))
        (book / "booklet.penplan.json").write_bytes(json_bytes(plan))
        face = stage / "jcard/front"
        (face / "design.penplan.json").write_bytes(json_bytes(plan))
        face_audit = read_json(face / "design.json")
        tx, ty = face_audit["face_matrix_mm"][4:]
        metrics = []
        for i, (control, panel) in enumerate(zip(controls, layout.panels, strict=True), 1):
            w, h = control["canvas_units"]
            bmatrix = booklet_matrix(w, h, page=i, sheet_name="letter", margin_mm=3.0)
            jmatrix = (
                1 / MM_TO_PX,
                0,
                0,
                1 / MM_TO_PX,
                tx + panel.assembled_matrix[4] / MM_TO_PX,
                ty,
            )
            current = {
                **control,
                "source_path_count": _path_count(
                    stage / f"producer-bundle/surfaces/{panel.panel_id}.svg"
                ),
                "source_sha256": _hash(stage / f"producer-bundle/surfaces/{panel.panel_id}.svg"),
                "placements": {
                    "booklet": _case_metrics(control, bmatrix),
                    "jcard": _case_metrics(control, jmatrix),
                },
            }
            if control.get("empty_delta") and current["source_path_count"] != 0:
                raise ValueError("blank delta control unexpectedly contains paths")
            if not control.get("empty_delta") and current["source_path_count"] == 0:
                raise ValueError("nonblank calibration control contains no paths")
            if (jcard_assets / f"surfaces/{panel.panel_id}.svg").read_bytes() != (
                book / f"assets/surfaces/page-{i}.svg"
            ).read_bytes():
                raise ValueError("calibration placements must use byte-identical source controls")
            metrics.append(current)
        passes = []
        for name, svg, sheet, sheet_mm in (
            ("booklet", book / "booklet.svg", "letter", (279.4, 215.9)),
            ("jcard", face / "design.svg", "a3", (420.0, 297.0)),
        ):
            _neutral_context(svg)
            matrix = metrics[0]["placements"][name]["source_to_mm_matrix"]
            reference = tuple(affine(matrix, p) for p in controls[0]["reference_points_units"])
            converted = convert_placement(
                svg,
                repo=ROOT,
                config=stage / "profile/vpype.toml",
                sheet=sheet,
                reference_sheet_mm=reference,
                sheet_mm=sheet_mm,
            )
            for item in converted:
                hpgl = item.pop("hpgl_path")
                passes.append(
                    {
                        **item,
                        "placement": name,
                        "hpgl": hpgl.relative_to(stage).as_posix(),
                        "paper_change_required": True,
                        "operator_confirmed": False,
                    }
                )
        observations = {
            "schema_version": 1,
            "physical_status": "not-plotted",
            "paper": None,
            "pens": [{**p, "measured_width_mm": None} for p in inventory if p["model"] in SELECTED],
            "coupons": [
                {
                    "hpgl": p["hpgl"],
                    "measured_reference_lengths_mm": [None, None, None],
                    "smallest_open_hatch_rung": None,
                    "hole_observation": None,
                    "registration_error_mm": None,
                    "accepted_for_full_art": None,
                }
                for p in passes
            ],
        }
        (stage / "observations.template.json").write_bytes(json_bytes(observations))
        (stage / "RUN-SHEET.md").write_text(
            (ROOT / "docs/how-to/ca-calibration-run-sheet.md").read_text(encoding="utf-8"),
            encoding="utf-8",
            newline="\n",
        )
        relocate_json_paths(stage, destination)
        files = {
            p.relative_to(stage).as_posix(): _hash(p)
            for p in sorted(stage.rglob("*"))
            if p.is_file()
        }
        manifest = {
            "schema_version": 1,
            "software_status": "validated",
            "hardware_accepted": False,
            "physical_measurement_status": "pending",
            "controls": metrics,
            "plot_passes": passes,
            "pen_selection": list(SELECTED),
            "fit": {
                "booklet": "contain with 3mm margin",
                "jcard": "native exact-scale; no fit",
                "converter": "preserve physical SVG; no second fit",
            },
            "quantization": {
                "imposition_mm": 0.01,
                "neutral_converter_px": 0.1,
                "profile": "profile/vpype.toml",
            },
            "software_source_sha256": {
                str(p.relative_to(ROOT)): _hash(p)
                for p in (
                    Path(__file__),
                    Path(__file__).with_name("recipes.py"),
                    Path(__file__).with_name("metrics.py"),
                    Path(__file__).with_name("artifacts.py"),
                    ROOT / "scripts/dpx3300_convert.py",
                    ROOT / "scripts/booklet_impose.py",
                    ROOT / "imposition/artwork_io.py",
                )
            },
            "converter_settings": {
                "velocity": None,
                "coordinates": "absolute",
                "paper_position": "center",
                "margin": "3mm",
                "optimization": ["linemerge", "linesimplify", "reloop", "linesort"],
            },
            "force_profile": "profile/micron-force-example.json",
            "force_setup_confirmed": False,
            "measurement_policy": {
                "scale_error": "abs(mean(measurements)-expected) <= max(2*unit,repeat_spread)",
                "minimum_open_gap": "at least 4*max(2*unit,repeat_spread)",
                "status": "operator measurements and readable rungs required before full art",
            },
            "files": files,
        }
        (stage / "validation.json").write_bytes(json_bytes(manifest))

    return atomic_directory(
        destination,
        build,
        overwrite=overwrite,
        validate_published=verify_calibration_pack,
        protected=(
            ROOT / "imposition",
            ROOT / "scripts",
            ROOT / "docs",
            force_source,
            config_source,
            producer_root / "viz_virtualserver",
            producer_python,
        ),
    )

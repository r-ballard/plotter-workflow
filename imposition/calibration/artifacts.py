"""Existing offline conversion, preflight and HP-GL preview with reference evidence."""

import json
import os
import subprocess
import sys
from pathlib import Path

from scripts import preview_hpgl
from scripts.job_preflight import run_job_preflight

from ..artwork_io import json_bytes
from .metrics import reference_audit


def convert_placement(source, *, repo, config, sheet, reference_sheet_mm, sheet_mm):
    output = source.parent / "plot-passes"
    env = dict(os.environ)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    command = [
        sys.executable,
        str(repo / "scripts/dpx3300_convert.py"),
        "--input-dir",
        str(source.parent),
        "--file",
        source.name,
        "--output-dir",
        str(output),
        "--vpype-config",
        str(config),
        "--page-size",
        sheet,
        "--paper-position",
        "center",
        "--landscape",
        "--margin",
        "3mm",
        "--absolute",
    ]
    result = subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True)
    if result.returncode:
        raise ValueError("offline conversion failed: " + result.stderr[-3000:])
    (source.parent / "conversion-command.json").write_bytes(json_bytes(command))
    passes = []
    for hpgl in sorted(output.glob("*.hpgl")):
        report, _ = run_job_preflight(hpgl, config_path=config, operator_confirmed=False)
        if report.ready_to_send or report.placement_status != "pass":
            raise ValueError("offline calibration must retain pending operator confirmation")
        hpgl_bytes = hpgl.read_bytes()
        segments, selections, count = preview_hpgl.trace(hpgl_bytes.decode("ascii"))
        unit, bounds = preview_hpgl.placement_data(hpgl.with_suffix(".placement.json"), hpgl)
        svg, metrics = preview_hpgl.output(segments, selections, count, unit, bounds, hpgl_bytes)
        hpgl.with_suffix(".preview.svg").write_text(svg, encoding="utf-8", newline="\n")
        hpgl.with_suffix(".metrics.json").write_bytes(json_bytes(metrics))
        hpgl.with_suffix(".preflight.json").write_bytes(json_bytes(report.to_dict()))
        sw, sh = sheet_mm
        reference = tuple((x - sw / 2, sh / 2 - y) for x, y in reference_sheet_mm)
        placement = json.loads(hpgl.with_suffix(".placement.json").read_text())
        proof = reference_audit(
            segments,
            expected_points_mm=reference,
            unit_mm=unit,
            tolerance_units=placement["tolerance_units"],
        )
        passes.append(
            {
                "hpgl_path": hpgl,
                "physical_slot": list(report.physical_pen_order),
                "reference": proof,
                "plotter_unit_mm": unit,
            }
        )
    if len(passes) != 4:
        raise ValueError("calibration must produce four separate physical pen passes")
    return passes


def relocate_json_paths(stage, destination):
    """Make generated absolute source references point at their published location."""
    prefix = str(stage)

    def relocate(value):
        if isinstance(value, str) and (value == prefix or value.startswith(prefix + os.sep)):
            return str(destination) + value[len(prefix) :]
        if isinstance(value, list):
            return [relocate(v) for v in value]
        if isinstance(value, dict):
            return {k: relocate(v) for k, v in value.items()}
        return value

    for path in stage.rglob("*.json"):
        value = json.loads(path.read_text(encoding="utf-8"))
        updated = relocate(value)
        if updated != value:
            path.write_bytes(json_bytes(updated))

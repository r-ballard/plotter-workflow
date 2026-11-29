"""Explicit series-to-booklet mapping preserves source proof and physical numbering."""

import hashlib
import json
import xml.etree.ElementTree as E

import pytest
from imposition.artwork_io import json_bytes
from tests.test_independent_artwork_assets import bundle


def series(root):
    root.mkdir()
    entries = []
    for g in range(8):
        audit_path = bundle(root / f"g{g}", generation=g, blank=g == 7)
        audit = json.loads(audit_path.read_text())
        audit.update(
            seed=17,
            generation_audit={
                "ca": {"generations": [{"domain_id": "paper", "visible_generation": g}]}
            },
        )
        audit_path.write_bytes(json_bytes(audit))
        entries.append(
            dict(
                index=g + 1,
                generation=g,
                path=f"g{g}",
                audit_sha256=hashlib.sha256(audit_path.read_bytes()).hexdigest(),
            )
        )
    manifest = root / "manifest.json"
    manifest.write_bytes(
        json_bytes(
            dict(
                schema_version=1,
                pass_id="ca",
                seed=17,
                mode="snapshot",
                parameters={},
                frame={},
                pages=entries,
            )
        )
    )
    return manifest


def assignments():
    return [
        dict(page=p, generation=g, surface_id="paper")
        for g, p in enumerate((8, 1, 2, 3, 4, 5, 6, 7))
    ]


def prepare(tmp_path, *, mapping=None, source=None, **kwargs):
    from imposition.generation_booklet import write_generation_booklet

    return write_generation_booklet(
        series_manifest=source or series(tmp_path / "series"),
        assignments=assignments() if mapping is None else mapping,
        output_dir=tmp_path / "booklet",
        **kwargs,
    )


def semantic_paths(path):
    return [p for p in E.parse(path).iter() if p.get("data-viz-path-id")]


def test_explicit_zero_order_repetition_blank_and_relocatable_converter(tmp_path):
    source = series(tmp_path / "series")
    mapping = assignments()
    mapping[1]["generation"] = 0
    mapping[2]["blank"] = True
    out = prepare(tmp_path, mapping=mapping, source=source, margin_mm=3.0)
    audit = json.loads((out / "validation.json").read_text())
    assert [r["page"] for r in audit["assignments"]] == [8, 1, 2, 3, 4, 5, 6, 7]
    assert audit["assignments"][0]["generation"] == 0
    assert (out / "series.json").read_bytes() == source.read_bytes()
    assert (out / "assets/surfaces/page-8.svg").read_bytes() == (
        source.parent / "g0/surfaces/paper.svg"
    ).read_bytes()
    assert not semantic_paths(out / "assets/surfaces/page-2.svg")
    assert not semantic_paths(out / "assets/surfaces/page-7.svg")  # source's empty delta
    book = json.loads((out / "booklet.json").read_text())
    assert all(p["margin_mm"] == 3.0 for p in book["pages"])
    assert [p["page"] for p in book["pages"]] == [8, 1, 2, 3, 4, 5, 6, 7]
    imposed = json.loads((out / "booklet.imposition.json").read_text())
    assert imposed["source_manifest_path"] == "assets/design.json"
    assert (out / "preview.svg").is_file() and (out / "booklet.guides.svg").is_file()
    from scripts.dpx3300_convert import _neutral_context

    contract, _ = _neutral_context(out / "booklet.svg")
    assert contract.mode.value == "neutral"
    layers = json.loads((out / "assets/design.json").read_text())["logical_layers"]
    assert len(layers) == 2 and layers[1]["metadata"] == {"calibration": "a"}


@pytest.mark.parametrize("change", ["duplicate", "missing", "unknown", "bool", "spread"])
def test_invalid_physical_assignments_fail_before_publication(tmp_path, change):
    mapping = assignments()
    if change == "duplicate":
        mapping[-1]["page"] = 8
    elif change == "missing":
        mapping.pop()
    elif change == "unknown":
        mapping[0]["generation"] = 99
    elif change == "bool":
        mapping[0]["generation"] = True
    else:
        mapping[0]["spread"] = [8, 1]
    with pytest.raises(ValueError):
        prepare(tmp_path, mapping=mapping)
    assert not (tmp_path / "booklet").exists()


@pytest.mark.parametrize("change", ["hash", "escape", "generation", "catalog", "surface"])
def test_corrupt_or_foreign_series_assets_fail(tmp_path, change):
    source = series(tmp_path / "series")
    data = json.loads(source.read_text())
    mapping = assignments()
    if change == "hash":
        data["pages"][0]["audit_sha256"] = "0" * 64
    elif change == "escape":
        data["pages"][0]["path"] = "../foreign"
    elif change == "surface":
        mapping[0]["surface_id"] = "foreign"
    else:
        path = source.parent / "g0/design.json"
        audit = json.loads(path.read_text())
        if change == "generation":
            audit["generation_audit"]["ca"]["generations"][0]["visible_generation"] = 4
        else:
            audit["logical_layers"][1]["metadata"]["calibration"] = "conflict"
        path.write_bytes(json_bytes(audit))
        data["pages"][0]["audit_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    source.write_bytes(json_bytes(data))
    with pytest.raises(ValueError):
        prepare(tmp_path, mapping=mapping, source=source)
    assert not (tmp_path / "booklet").exists()


def test_no_clobber_and_failed_overwrite_preserve_complete_output(tmp_path):
    source = series(tmp_path / "series")
    out = prepare(tmp_path, source=source)
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    with pytest.raises(ValueError):
        prepare(tmp_path, source=source)
    mapping = assignments()
    mapping[0]["surface_id"] = "foreign"
    with pytest.raises(ValueError):
        prepare(tmp_path, source=source, mapping=mapping, overwrite=True)
    assert before == {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}


def test_output_cannot_overwrite_its_source_series(tmp_path):
    from imposition.generation_booklet import write_generation_booklet

    source = series(tmp_path / "series")
    with pytest.raises(ValueError, match="overlap"):
        write_generation_booklet(
            series_manifest=source,
            assignments=assignments(),
            output_dir=source.parent,
            overwrite=True,
        )


@pytest.mark.parametrize("bad", ["seed_type", "diagnostics_type", "record_type"])
def test_malformed_generation_provenance_rejects_with_value_error(tmp_path, bad):
    source = series(tmp_path / "series")
    manifest = json.loads(source.read_text())
    path = source.parent / "g0/design.json"
    audit = json.loads(path.read_text())
    if bad == "seed_type":
        manifest["seed"] = 1
        audit["seed"] = True
        for entry in manifest["pages"][1:]:
            other = source.parent / entry["path"] / "design.json"
            value = json.loads(other.read_text())
            value["seed"] = 1
            other.write_bytes(json_bytes(value))
            entry["audit_sha256"] = hashlib.sha256(other.read_bytes()).hexdigest()
    elif bad == "diagnostics_type":
        audit["generation_audit"] = {"ca": []}
    else:
        audit["generation_audit"]["ca"]["generations"] = [None]
    path.write_bytes(json_bytes(audit))
    manifest["pages"][0]["audit_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    source.write_bytes(json_bytes(manifest))
    with pytest.raises(ValueError):
        prepare(tmp_path, source=source)


def test_late_render_failure_preserves_existing_workflow(tmp_path, monkeypatch):
    from imposition import generation_booklet

    source = series(tmp_path / "series")
    out = prepare(tmp_path, source=source)
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}

    def failed(*args, **kwargs):
        raise ValueError("late render failure")

    monkeypatch.setattr(generation_booklet.booklet, "render_booklet", failed)
    with pytest.raises(ValueError, match="late render"):
        prepare(tmp_path, source=source, overwrite=True)
    assert before == {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert not list(tmp_path.glob(".artwork-*"))


def test_source_changed_between_series_validation_and_copy_is_rejected(tmp_path, monkeypatch):
    from imposition import generation_booklet

    source = series(tmp_path / "series")
    real = generation_booklet.prepare_independent_assets

    def changed(**kwargs):
        path = source.parent / "g0/design.json"
        audit = json.loads(path.read_text())
        audit["extra"] = "changed"
        path.write_bytes(json_bytes(audit))
        return real(**kwargs)

    monkeypatch.setattr(generation_booklet, "prepare_independent_assets", changed)
    with pytest.raises(ValueError, match="changed"):
        prepare(tmp_path, source=source)
    assert not (tmp_path / "booklet").exists()


def test_cli_accepts_versioned_mapping_and_protects_assignment_input(tmp_path):
    from scripts.prepare_generation_booklet import main

    source = series(tmp_path / "series")
    mapping = tmp_path / "assignment.json"
    mapping.write_bytes(json_bytes({"schema_version": 1, "assignments": assignments()}))
    out = tmp_path / "booklet"
    args = ["--series", str(source), "--assignments", str(mapping), "--output-dir", str(out)]
    assert main(args) == 0
    inside = out / "assignment.json"
    inside.write_bytes(mapping.read_bytes())
    args[3] = str(inside)
    with pytest.raises(SystemExit):
        main([*args, "--overwrite"])
    assert inside.read_bytes() == mapping.read_bytes()


def test_blank_reference_archive_remains_verifiable(tmp_path):
    mapping = assignments()
    mapping[0]["blank"] = True
    out = prepare(tmp_path, mapping=mapping)
    proof = json.loads((out / "validation.json").read_text())["assignments"][0]
    original = (out / proof["source_manifest_path"]).read_bytes()
    assert hashlib.sha256(original).hexdigest() == proof["source_manifest_sha256"]
    normalized = json.loads((out / "assets/design.json").read_text())
    synthetic = normalized["source_assets"]["page-8"]["manifest_path"]
    archived = json.loads((out / "assets" / synthetic).read_text())
    assert archived["blank_reference"]["manifest_sha256"] == proof["source_manifest_sha256"]


def test_all_blank_workflow_keeps_normal_no_ink_rejection(tmp_path):
    rows = assignments()
    for row in rows:
        row["blank"] = True
    from scripts.booklet_impose import ImpositionError

    with pytest.raises(ImpositionError, match="no plottable"):
        prepare(tmp_path, mapping=rows)
    assert not (tmp_path / "booklet").exists()


def test_linked_generation_audit_cannot_escape_series_directory(tmp_path):
    import shutil

    source = series(tmp_path / "series")
    external = tmp_path / "external"
    shutil.copytree(source.parent / "g0", external)
    audit = source.parent / "g0/design.json"
    audit.unlink()
    try:
        audit.symlink_to(external / "design.json")
    except OSError as error:
        if getattr(error, "winerror", None) == 1314:
            pytest.skip(
                "File-symlink privilege unavailable; resolved-boundary case runs separately"
            )
        raise
    with pytest.raises(ValueError, match="escapes"):
        prepare(tmp_path, source=source)
    assert not (tmp_path / "booklet").exists()


def test_cli_reports_all_blank_as_normal_input_error(tmp_path, capsys):
    from scripts.prepare_generation_booklet import main

    source = series(tmp_path / "series")
    mapping = assignments()
    for row in mapping:
        row["blank"] = True
    assignment = tmp_path / "assignments.json"
    assignment.write_bytes(json_bytes({"schema_version": 1, "assignments": mapping}))
    with pytest.raises(SystemExit) as error:
        main(
            [
                "--series",
                str(source),
                "--assignments",
                str(assignment),
                "--output-dir",
                str(tmp_path / "blank"),
            ]
        )
    assert error.value.code == 2
    assert "no plottable" in capsys.readouterr().err


def test_resolved_audit_boundary_is_checked_before_source_loading(tmp_path, monkeypatch):
    import shutil
    from pathlib import Path

    source = series(tmp_path / "series")
    external = tmp_path / "external"
    shutil.copytree(source.parent / "g0", external)
    linked = source.parent / "g0/design.json"
    original = Path.resolve

    def resolved(path, *args, **kwargs):
        if path.absolute() == linked.absolute():
            return original(external / "design.json")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolved)
    with pytest.raises(ValueError, match="escapes"):
        prepare(tmp_path, source=source)
    assert not (tmp_path / "booklet").exists()

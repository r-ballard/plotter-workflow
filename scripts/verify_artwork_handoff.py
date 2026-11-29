#!/usr/bin/env python3
"""Run the explicit live producer/downstream contract matrix and retain revision evidence."""

import argparse
import hashlib
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imposition.artwork_io import atomic_directory, check_destination, json_bytes, read_json

ROOT = Path(__file__).resolve().parents[1]
KIND = "cross-repo-artwork-acceptance/v1"
# Deliberately independent of recipe-driven pytest parameterization: removing a
# recipe or a test must fail acceptance rather than shrink the required matrix.
REQUIRED_CASES = frozenset(
    ("tests.cross_repo.test_live_handoffs", name)
    for name in (
        *(
            f"{test}[{generator}]"
            for test in (
                "test_shared_composition_restore_once_and_booklet",
                "test_independent_native_jcard_all_eight_slots",
                "test_direct_audited_aggregation_invokes_no_generator",
            )
            for generator in ("truchet", "ball-stick", "cellular-automata")
        ),
        "test_archived_v1_live_replay_and_v2_migration",
        "test_new_object_profile_needs_no_producer_algorithm_change",
        "test_new_generator_registry_extension_needs_no_imposition_change",
        "test_empty_ca_seed_preserves_registration_and_complete_catalog",
        *(
            f"test_recipe_errors_belong_to_producer[{fault}]"
            for fault in ("algorithm", "parameters", "unsupported-shared")
        ),
        *(
            f"test_return_errors_belong_to_consumer_and_publish_nothing[{fault}]"
            for fault in ("hash", "catalog", "foreign-request")
        ),
        *(
            f"test_real_ca_generation_series_zero_through_seven[{mode}]"
            for mode in ("snapshot", "delta")
        ),
    )
)


def summarize_junit(path, returncode, *, required_cases=None):
    try:
        nodes = ET.parse(path).getroot().findall(".//testcase")
    except (OSError, ET.ParseError) as error:
        return {"status": "failed", "tests": 0, "error": str(error), "returncode": returncode}
    summary = {
        "tests": len(nodes),
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "returncode": returncode,
    }
    for node in nodes:
        for tag in ("failure", "error", "skipped"):
            if node.find(tag) is not None:
                key = {"failure": "failures", "error": "errors", "skipped": "skipped"}[tag]
                summary[key] += 1
    summary["status"] = (
        "passed"
        if (
            returncode == 0
            and nodes
            and not any(summary[k] for k in ("failures", "errors", "skipped"))
        )
        else "failed"
    )
    if required_cases is not None:
        identities = [(n.get("classname"), n.get("name")) for n in nodes]
        observed = set(identities)
        summary["missing_cases"] = sorted("::".join(c) for c in required_cases - observed)
        summary["unexpected_cases"] = sorted(
            "::".join(str(v) for v in c) for c in observed - required_cases
        )
        summary["duplicate_cases"] = len(identities) - len(observed)
        if summary["missing_cases"] or summary["unexpected_cases"] or summary["duplicate_cases"]:
            summary["status"] = "failed"
    return summary


def _revision(root):
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, stderr=subprocess.PIPE
        ).strip()
        status = subprocess.check_output(
            ["git", "-C", str(root), "status", "--porcelain"], text=True, stderr=subprocess.PIPE
        ).splitlines()
    except subprocess.SubprocessError as error:
        raise ValueError(f"cannot record repository revision at {root}") from error
    return {
        "root": str(root),
        "commit": commit,
        "dirty": bool(status),
        "working_tree_changes": status,
    }


def run_acceptance(*, producer_root, producer_python, output_dir, overwrite=False):
    producer = Path(producer_root).resolve()
    python = Path(producer_python).resolve()
    if (
        not (producer / "viz_virtualserver/cli/domain_bundle.py").is_file()
        or not (producer / "examples/cellular-automata/generation_pages.py").is_file()
        or not python.is_file()
    ):
        raise ValueError("provide the real producer checkout and its existing Python environment")
    destination = check_destination(
        output_dir,
        (
            ROOT / "tests",
            ROOT / "scripts",
            producer / "viz_virtualserver",
            producer / "examples",
            python,
        ),
    )
    if destination.exists() and overwrite:
        if read_json(destination / "validation.json").get("artifact_type") != KIND:
            raise ValueError("overwrite requires this command's own prior acceptance report")
    revisions = {"producer": _revision(producer), "consumer": _revision(ROOT)}
    sources = [
        Path(__file__),
        *sorted((ROOT / "tests/cross_repo").glob("*.py")),
        ROOT / "tests/fixtures/cross-repo/recipes.json",
        ROOT / "tests/fixtures/artwork-handoffs/booklet-v1.json",
    ]
    hashes = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources
    }
    outcome = {}

    def build(stage):
        env = dict(os.environ)
        env.pop("PYTEST_ADDOPTS", None)
        env["ARTWORK_PRODUCER_ROOT"] = str(producer)
        env["ARTWORK_PRODUCER_PYTHON"] = str(python)
        command = [
            sys.executable,
            "-m",
            "pytest",
            "tests/cross_repo",
            "-q",
            "-p",
            "no:cacheprovider",
            "--tb=short",
            "--durations=5",
            "-o",
            "addopts=",
            "--junitxml",
            str(stage / "junit.xml"),
        ]
        started = time.perf_counter()
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
        (stage / "pytest.log").write_text(
            result.stdout + result.stderr, encoding="utf-8", newline="\n"
        )
        outcome.update(
            summarize_junit(stage / "junit.xml", result.returncode, required_cases=REQUIRED_CASES)
        )
        outcome.update(
            artifact_type=KIND,
            schema_version=1,
            revisions=revisions,
            source_sha256=hashes,
            elapsed_seconds=round(time.perf_counter() - started, 3),
            hardware_exercised=False,
            command=command[:-1] + ["junit.xml"],
        )
        (stage / "validation.json").write_bytes(json_bytes(outcome))

    atomic_directory(
        destination, build, overwrite=overwrite, protected=(producer / "viz_virtualserver", python)
    )
    return destination, outcome


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer-root", type=Path, required=True)
    parser.add_argument("--producer-python", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        root, summary = run_acceptance(
            producer_root=args.producer_root,
            producer_python=args.producer_python,
            output_dir=args.output_dir,
            overwrite=args.overwrite,
        )
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(
        f"{summary['status']}: {summary['tests']} live contract tests; {root / 'validation.json'}"
    )
    return 0 if summary["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

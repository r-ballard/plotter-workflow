"""The explicit live-contract gate never treats skipped or empty tests as acceptance."""

import hashlib
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest


def test_gate_requires_real_producer_before_touching_output(tmp_path):
    from scripts.verify_artwork_handoff import main

    with pytest.raises(SystemExit):
        main(
            [
                "--producer-root",
                str(tmp_path / "missing"),
                "--producer-python",
                sys.executable,
                "--output-dir",
                str(tmp_path / "report"),
            ]
        )
    assert not (tmp_path / "report").exists()


@pytest.mark.parametrize(
    "body,code,expected",
    [
        ('<testcase name="ok" time=".2"/>', 0, "passed"),
        ('<testcase name="skip"><skipped/></testcase>', 0, "failed"),
        ('<testcase name="bad"><failure/></testcase>', 1, "failed"),
        ("", 0, "failed"),
        ('<testcase name="ok"/>', 2, "failed"),
    ],
)
def test_junit_summary_never_reports_skipped_empty_or_failed_runs_as_pass(
    tmp_path, body, code, expected
):
    from scripts.verify_artwork_handoff import summarize_junit

    report = tmp_path / "junit.xml"
    report.write_text("<testsuites><testsuite>" + body + "</testsuite></testsuites>")
    summary = summarize_junit(report, code)
    assert summary["status"] == expected
    assert summary["tests"] == (0 if not body else 1)


def test_missing_or_invalid_junit_is_failure_evidence(tmp_path):
    from scripts.verify_artwork_handoff import summarize_junit

    report = tmp_path / "missing.xml"
    assert summarize_junit(report, 0)["status"] == "failed"
    report.write_text("broken")
    assert summarize_junit(report, 0)["status"] == "failed"


@pytest.mark.parametrize("change", ["missing-case", "missing-generator", "duplicate-case"])
def test_required_matrix_rejects_partial_green_results(tmp_path, change):
    from scripts.verify_artwork_handoff import REQUIRED_CASES, summarize_junit

    cases = list(REQUIRED_CASES)
    if change == "missing-case":
        cases.pop()
    elif change == "missing-generator":
        cases = [c for c in cases if "[ball-stick]" not in c[1]]
    else:
        cases.append(cases[0])
    body = "".join(f'<testcase classname="{c}" name="{n}"/>' for c, n in cases)
    report = tmp_path / "junit.xml"
    report.write_text("<testsuites><testsuite>" + body + "</testsuite></testsuites>")
    assert summarize_junit(report, 0, required_cases=REQUIRED_CASES)["status"] == "failed"


def test_direct_asset_acceptance_catches_real_subprocess_creation(tmp_path, monkeypatch):
    from tests.cross_repo import test_live_handoffs as live

    producer = SimpleNamespace(
        calls=0,
        run=lambda *a, **k: None,
        case=lambda *a: (None, SimpleNamespace(panels=()), None, tmp_path, None, None),
    )

    def accidental_generation(**kwargs):
        subprocess.run([sys.executable, "-c", "pass"], check=True)
        raise RuntimeError("subprocess escaped the direct-assets guard")

    monkeypatch.setattr(live, "prepare_independent_assets", accidental_generation)
    with pytest.raises(pytest.fail.Exception, match="direct aggregation invoked"):
        live.test_direct_audited_aggregation_invokes_no_generator(
            producer, "truchet", tmp_path, monkeypatch
        )


def test_historical_fixture_cannot_be_rewritten_with_a_new_self_consistent_hash(
    tmp_path, monkeypatch
):
    from imposition.artwork_io import json_bytes
    from tests.cross_repo import test_live_handoffs as live

    archive = live.ROOT / "tests/fixtures/artwork-handoffs/booklet-v1.json"
    payload = json.loads(archive.read_text())
    payload["producer_request"]["seed"] += 1
    payload["job_sha256"] = hashlib.sha256(json_bytes(payload["producer_request"])).hexdigest()
    copied = tmp_path / "tests/fixtures/artwork-handoffs/booklet-v1.json"
    copied.parent.mkdir(parents=True)
    copied.write_bytes(json_bytes(payload))
    monkeypatch.setattr(live, "ROOT", tmp_path)
    with pytest.raises(AssertionError, match="historical fixture"):
        live.test_archived_v1_live_replay_and_v2_migration(
            SimpleNamespace(generate=lambda *a, **k: None), tmp_path
        )

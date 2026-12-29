"""Exercise the real optional JobQA CLI; set JOBQA_TEST_ROOT to its checkout."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "non_pii"


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    profile = json.loads((FIXTURES / "profile.synthetic.json").read_text())
    profile["forbidden_claims"] = ["Kubernetes production clusters"]
    role = json.loads((FIXTURES / "roles" / "synthetic_quality_gate_pass.json").read_text())
    role.update(
        ats_platform="lever",
        remote_status="global",
        allowed_regions=["global"],
        sponsorship_available="available",
        sponsorship_evidence="Synthetic scenario only: sponsorship available.",
        required_skills=["Python"],
    )
    (tmp_path / "roles").mkdir()
    (tmp_path / "profile.json").write_text(json.dumps(profile))
    (tmp_path / "roles" / "demo.json").write_text(json.dumps(role))
    return tmp_path


def run_packet(workspace: Path, checker: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(ROOT / "src" / "generate_application.py"),
            "--role",
            "demo",
            "--jobqa-root",
            str(checker),
        ],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


@pytest.fixture
def checker() -> Path:
    value = os.environ.get("JOBQA_TEST_ROOT")
    if not value:
        pytest.skip("Set JOBQA_TEST_ROOT to test the real optional checker")
    path = Path(value).resolve()
    assert (path / "scripts" / "jobqa.py").is_file()
    return path


def test_actual_checker_reads_both_generated_pdfs(workspace: Path, checker: Path) -> None:
    result = run_packet(workspace, checker)
    assert result.returncode == 0, result.stdout + result.stderr
    output = workspace / "generated" / "synthetic_quality_gate_pass_jobqa" / "output"
    manifest = json.loads((output / "manifest.json").read_text())
    report = json.loads((output / "qa-report.json").read_text())
    assert len(manifest["outputs"]) == 2
    assert all(item["path"].endswith(".pdf.txt") for item in manifest["outputs"])
    assert report["claim_checks"]["matches"] == ["Python"]
    assert manifest["approval"]["status"] == "pending"


@pytest.mark.parametrize("document", ["cv", "cover_letter"])
def test_false_claim_in_either_pdf_blocks(workspace: Path, checker: Path, document: str) -> None:
    path = workspace / "roles" / "demo.json"
    role = json.loads(path.read_text())
    claim = "Built Kubernetes production clusters for 40 fictional services."
    if document == "cv":
        role["experience_overrides"]["job_1"]["bullets"].append(claim)
    else:
        role["cover_letter"]["paragraphs"].append(claim)
    path.write_text(json.dumps(role))
    result = run_packet(workspace, checker)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "Unsupported claim" in result.stdout
    assert "Done." not in result.stdout


def test_unknown_remote_blocks(workspace: Path, checker: Path) -> None:
    path = workspace / "roles" / "demo.json"
    role = json.loads(path.read_text())
    role.pop("remote_status")
    path.write_text(json.dumps(role))
    result = run_packet(workspace, checker)
    assert result.returncode == 2
    assert "JobQA did not complete" in result.stdout


def test_missing_checker_blocks(workspace: Path) -> None:
    result = run_packet(workspace, workspace / "missing-checker")
    assert result.returncode == 2
    assert "JobQA not found" in result.stdout


def test_missing_skill_evidence_is_warning(workspace: Path, checker: Path) -> None:
    path = workspace / "roles" / "demo.json"
    role = json.loads(path.read_text())
    role["required_skills"].append("Terraform")
    path.write_text(json.dumps(role))
    result = run_packet(workspace, checker)
    assert result.returncode == 0
    assert "Missing evidence for required skill: Terraform" in result.stdout

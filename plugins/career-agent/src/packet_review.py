"""Run the optional local JobQA checker on text extracted from generated PDFs."""

from __future__ import annotations

import json

# Runs only the explicitly selected local checker, without a shell.
import subprocess  # nosec B404
import sys
from pathlib import Path
from typing import Any, cast

from jobqa_workspace import WorkspaceTranslationError, generate_jobqa_workspace
from quality_gates import QualityGateError


def review_packet(
    profile_path: Path,
    role_path: Path,
    artifacts: list[Path],
    jobqa_root: Path,
    workspace: Path,
) -> dict[str, Any]:
    """Require a completed JobQA result; a missing checker never counts as success."""
    checker = jobqa_root.resolve() / "scripts" / "jobqa.py"
    if not checker.is_file():
        raise QualityGateError("JobQA not found. Set --jobqa-root to its repository root.")
    try:
        generate_jobqa_workspace(profile_path, role_path, workspace, artifacts)
    except (WorkspaceTranslationError, OSError, ValueError) as error:
        raise QualityGateError(f"JobQA workspace failed: {error}") from error
    # Use the same interpreter as PDF generation; no shell or global PATH dependency.
    try:
        result = subprocess.run(  # nosec B603
            [sys.executable, str(checker), "run", str(workspace.resolve()), "--format", "json"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise QualityGateError(
            "JobQA could not run. Check the local installation and retry."
        ) from error
    (workspace / "checker.stdout.txt").write_text(result.stdout, encoding="utf-8")
    (workspace / "checker.stderr.txt").write_text(result.stderr, encoding="utf-8")
    try:
        report = json.loads(result.stdout)
        if not isinstance(report, dict):
            raise ValueError("Expected a report object")
    except ValueError as error:
        raise QualityGateError(
            f"JobQA did not complete. See {workspace / 'checker.stderr.txt'}. "
            "Check role eligibility and input fields; do not treat this packet as approved."
        ) from error
    qa = report.get("qa_report", {})
    manifest = report.get("manifest", {})
    if (
        result.returncode != 0
        or qa.get("status") not in {"pass", "warn"}
        or manifest.get("policy_gates", {}).get("status") != "pass"
        or len(manifest.get("outputs", [])) != len(artifacts)
    ):
        raise QualityGateError(
            f"JobQA blocked the packet: {qa.get('errors', [])}. "
            f"Review {workspace / 'output' / 'qa-report.json'}."
        )
    print(f"\nJobQA: {qa['status'].upper()} — human review required; no submission approval.")
    for warning in qa.get("warnings", []):
        print(f"  WARN {warning}")
    print(f"  Report: {workspace / 'output' / 'qa-report.json'}")
    return cast(dict[str, Any], report)

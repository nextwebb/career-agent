#!/usr/bin/env python3
"""Replay synthetic Nextwebb packet checks without a model, network, or submission."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "non_pii"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobqa-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    profile = json.loads((FIXTURES / "profile.synthetic.json").read_text())
    profile["forbidden_claims"] = ["Kubernetes production clusters"]
    base_role = json.loads((FIXTURES / "roles" / "synthetic_quality_gate_pass.json").read_text())
    base_role.update(
        ats_platform="lever",
        remote_status="global",
        allowed_regions=["global"],
        sponsorship_available="available",
        required_skills=["Python"],
        sponsorship_evidence="Synthetic scenario only: sponsorship available.",
    )
    results = []
    for name, expected in [
        ("clean", 0),
        ("false-cv-claim", 2),
        ("false-letter-claim", 2),
        ("unknown-eligibility", 2),
        ("missing-skill-evidence", 0),
    ]:
        workspace = output / name
        (workspace / "roles").mkdir(parents=True)
        role = deepcopy(base_role)
        role["output_prefix"] = name
        claim = "Built Kubernetes production clusters for 40 fictional services."
        if name == "false-cv-claim":
            role["experience_overrides"]["job_1"]["bullets"].append(claim)
        elif name == "false-letter-claim":
            role["cover_letter"]["paragraphs"].append(claim)
        elif name == "unknown-eligibility":
            role.pop("remote_status")
        elif name == "missing-skill-evidence":
            role["required_skills"].append("Terraform")
        (workspace / "profile.json").write_text(json.dumps(profile, indent=2))
        (workspace / "roles" / "demo.json").write_text(json.dumps(role, indent=2))
        command = [
            sys.executable,
            str(ROOT / "src" / "generate_application.py"),
            "--role",
            "demo",
            "--jobqa-root",
            str(args.jobqa_root.resolve()),
        ]
        result = subprocess.run(
            command, cwd=workspace, capture_output=True, text=True, timeout=60, check=False
        )
        (workspace / "run.log").write_text(result.stdout + result.stderr)
        qa_path = workspace / "generated" / f"{name}_jobqa" / "output" / "qa-report.json"
        qa = json.loads(qa_path.read_text()) if qa_path.exists() else None
        results.append(
            {
                "scenario": name,
                "exit_code": result.returncode,
                "expected_exit_code": expected,
                "matched": result.returncode == expected,
                "command": command,
                "qa_report": qa,
            }
        )
        print(f"{name}: exit {result.returncode} (expected {expected})")
    evidence = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "synthetic_only": True,
        "claude_model_run": False,
        "submission_attempted": False,
        "results": results,
    }
    (output / "evidence.json").write_text(json.dumps(evidence, indent=2))
    lines = [
        "# Nextwebb career-agent demonstration",
        "",
        "Actual local execution with synthetic fixtures. No Claude model was invoked.",
        "",
        "| Scenario | Exit | Expected | Evidence |",
        "| --- | --- | --- | --- |",
    ]
    for item in results:
        name = item["scenario"]
        lines.append(
            f"| {name} | {item['exit_code']} | {item['expected_exit_code']} | [Log]({name}/run.log) |"
        )
    lines += [
        "",
        "[Clean CV](clean/generated/clean_CV.pdf) · "
        "[Clean cover letter](clean/generated/clean_CoverLetter.pdf)",
        "",
        "A clean packet still requires human review. JobQA may warn about absolute local "
        "manifest paths. It checks configured forbidden phrases and missing skill evidence; "
        "it is not a general factual verifier. Blocked draft PDFs remain for inspection.",
        "",
        "Read evidence.json for the recorded checker results.",
    ]
    (output / "README.md").write_text("\n".join(lines) + "\n")
    return 0 if all(item["matched"] for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

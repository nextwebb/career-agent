# Review actual generated PDFs with Job Application Quality

Set `JOBQA_ROOT` to a local Job Application Quality checkout, then use
`/career-agent:generate-cv <role_id>` in Claude Code. The generator automatically
requires the external checker when that environment variable is set. It can
also be selected explicitly:

```bash
python3 src/generate_application.py --role <role_id> --jobqa-root /path/to/job-application-quality
```

Run from the applicant workspace containing `profile.json` and `roles/`;
use an absolute generator path when the package is elsewhere. Install
`requirements.txt` into a virtual environment and launch Claude with that
interpreter on PATH. For an unreleased local checkout, load it with
`claude --plugin-dir /path/to/career-agent`.

The optional checker must be present when requested. Missing installations,
failed policy gates, forbidden claims and unreadable PDFs block completion.
Both CV and cover-letter text are extracted from their actual PDFs. A manifest
records the checked text hashes and leaves approval pending. Generated drafts
remain on disk when blocked; existence of a PDF does not mean approval.

JobQA's checks are bounded: it detects configured forbidden phrases and compares
required skills against source experience statements. It does not prove every
claim true. Missing skill evidence is a warning. Absolute manifest paths can
also produce warnings. Report them instead of describing a warning result as
an unconditional pass.

## Inputs

- `profile.forbidden_claims`: array of phrases that must not appear.
- `profile.eeo`: explicit work-authorization facts if available; omitted facts
  do not establish authorization.
- `role.sponsorship_available`: available, unavailable or unknown.
- `role.sponsorship_evidence`: source statement, if provided.
- `role.remote_status`: global, regional, onsite, hybrid or unknown.
- `role.allowed_regions`: list of verified regions for a regional role.
- `role.required_skills`: skills to compare with source evidence.

The conservative adapter policy allows Ashby, Greenhouse and Lever, blocks
unknown remote eligibility and unknown sponsorship when support may be needed,
and always requires human approval. This review command does not submit.

## Reproduce the synthetic demonstration

From this source checkout, with Python dependencies installed:

```bash
python3 scripts/run_quality_demo.py \
  --jobqa-root /path/to/job-application-quality \
  --output-dir /path/to/new-demo-folder
JOBQA_TEST_ROOT=/path/to/job-application-quality python3 -m pytest tests/test_jobqa_integration.py -q
```

The output directory must be new. Five scenarios run the real generator and
checker: clean packet, false CV claim, false cover-letter claim, unknown remote
eligibility, and missing skill evidence. The fixtures represent no real person,
company, employment history or customer. Evidence JSON and logs record actual
exit codes; the demo exits unsuccessfully if any expected outcome differs.

This script is a local deterministic demonstration. Only a separately recorded
Claude-hosted session can substantiate a live Claude workflow claim. Package
validation and successful local execution do not substitute for that session.

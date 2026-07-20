# TUT-006 — Implementation

## File: `.github/workflows/tutorial-verify.yml`

GitHub Actions workflow:
- Triggers: push/PR on idaes_examples/** or .claude/skills/idaes-tutorial/**
- Steps: checkout → conda setup → IPOPT install → verify.py → upload artifact
- Tolerance: 1e-3 (stdout-parsed metrics)
- Artifact: verification_report.json
- Summary step prints PASS/FAIL per case

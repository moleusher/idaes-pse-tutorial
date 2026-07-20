# TUT-004 — Implementation

## File: `.claude/skills/idaes-tutorial/verify.py` (~330 lines)

Standalone batch verification harness:
- `discover_notebooks()` — finds all .ipynb in idaes_examples/*/ipynb/
- `_load_reference()` — runs reference simulation for baseline values
- `_parse_metrics()` — regex extracts 13+ key metrics from notebook stdout
- `verify_single()` — execute notebook, extract metrics, compare against ref
- `verify_all()` — batch verifier with aggregate reporting
- `main()` — CLI: --cases-dir, --tolerance, --output, --notebook

## Test Results
- 1/1 PASS with default tolerance (1e-3) ✓
- Max deviation: 2.92e-04 (stdout truncation, not math error)
- JSON report generated with full metric breakdown ✓

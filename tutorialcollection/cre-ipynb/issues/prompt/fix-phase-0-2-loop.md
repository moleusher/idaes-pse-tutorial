# fix-phase-0-2-loop — Tutorial Issues Batch

> `/loop` 执行。TUT-001～TUT-006，6 issues。Pipeline: read→explore→plan→implement→verify→close。

## Config

```bash
REPO="moleusher/idaes-pse-tutorial"
ROOT="/home/admin/pse/tutorialcollection/cre-ipynb"
ISSUE_BASE="$ROOT/issues"
VENV="/home/admin/miniconda3/envs/pse/bin/python"
```

## Issue DAG

```
TUT-001 → TUT-002          (Phase 0: viz gap)
TUT-003 → TUT-004 ∥ TUT-005 (Phase 1: builder + verify + case2)
TUT-004 → TUT-006           (Phase 2: CI)
```

## /loop Control

**Self-pacing**: read/close 60s, explore/plan 120s, implement 180s, verify 60s.

**Stop**: TUT-006 closed → "All done." | 3x same-phase fail → escalate | budget exhausted → save state.

## Startup (each iteration)

**Init** (first run): create `$ISSUE_BASE/prompt/loop_state.json` with all 6 issues `status:pending`.

**Select next**: resolve dep graph, pick first unblocked pending issue.

**Read**: extract title/description/location/spec_ref/depends_on from `$ROOT/issues.json`.

## Pipeline (`$ISSUE_BASE/PA-<ID>/`)

1. READ→`01_brief.md`: scope, criteria, refs
2. EXPLORE→`02_explore.md`: read spec_ref files + existing code + wiki
3. PLAN→`03_plan.md`: file list, outline, design decisions. No code.
4. IMPLEMENT→`04_impl.md`+files: code per plan, selfcheck, **write to target path** (not only subfolder)
5. VERIFY→`05_verify.md`: spawn subagent; completeness+refs+integration checks. FAIL→IMPLEMENT (max 3)
6. CLOSE→`06_close.md`: `gh issue close <N> -R "$REPO"`, update loop_state

## Anti-False-Completion (5 checks)

1. `ls` all outputs exist
2. `wc -l` > min threshold
3. 01-06 files present+non-empty
4. Output at `location` path, not only subfolder
5. `gh issue view <N> --json state` = CLOSED

## Quick-Ref

| # | ID | Output | Path |
|---|------|--------|------|
| 1 | TUT-001 | networkx flowsheet | `propenedimer.ipynb` §4a |
| 2 | TUT-002 | IFV screenshot | `propenedimer.ipynb` opt |
| 3 | TUT-003 | builder.py | `.claude/skills/idaes-tutorial/builder.py` |
| 4 | TUT-004 | verify.py | `.claude/skills/idaes-tutorial/verify.py` |
| 5 | TUT-005 | EG PFR notebook | `pfr-config/ipynb/ethylene_glycol_pfr.ipynb` |
| 6 | TUT-006 | CI workflow | `.github/workflows/tutorial-verify.yml`

## Resume: `/loop fix-phase-0-2-loop`

Read `loop_state.json`: closed→skip, pending→READ, in_progress→resume at phase. Cross-check: GitHub closed + missing 06→reset.

> Budget: ≤0.8K tokens | Issues: 6 | Cmd: `/loop fix-phase-0-2-loop`

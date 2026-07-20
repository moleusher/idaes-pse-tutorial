# TUT-003 — Brief

## Scope
Complete the parameterized builder.py in `.claude/skills/idaes-tutorial/builder.py`.

## Gap
Current skeleton has: param/ref extraction, Section 1-2 templates, CLI, verify stub.
Missing: Sections 3-10 templates, full generate_notebook(), verify_notebook() comparison logic.

## Target
Complete builder.py so `generate_notebook(case_dir, output_path)` produces a full 10-section notebook matching build_notebook.py output exactly, with all values parameterized via params/ref dicts.

## Files
1. `.claude/skills/idaes-tutorial/builder.py` — primary target
2. `build_notebook.py` — reference implementation (687 lines, proven)
3. `src/eg_cstr_pfr/` — source of params/ref extraction

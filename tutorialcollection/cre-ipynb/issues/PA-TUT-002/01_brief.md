# TUT-002 — Brief

## Scope
Add optional IFV screenshot cell after Section 4a in propenedimer.ipynb.

## Issue
Complement the networkx graph (TUT-001) with a professional IFV flowsheet diagram via idaes_ui.fv.visualize() in screenshot mode.

## Design
- Cell guarded by try/except ImportError for idaes_ui
- Constructs minimal IDAES-standards model (CSTR + Mixer + PFR with Arcs + Feed sources) 
- Calls visualize(screenshot=True, browser=False) to produce PNG
- Displays PNG inline via IPython.display.Image
- If idaes_ui not installed: prints helpful install message

## Location
After Section 4a code cell (365e10a0), before Section 5 (097685e1).

## Acceptance Criteria
1. Cell gracefully handles idaes_ui absence
2. With idaes_ui installed: produces and displays PNG
3. Does NOT break the computational model (separate model construction)
4. Notebook executes fully

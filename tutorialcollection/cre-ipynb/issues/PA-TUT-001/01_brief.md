# TUT-001 — Brief

## Scope
Add a programmatic IDAES-style flowsheet topology visualization section to `propenedimer.ipynb`.

## Issue
The notebook lacks a dedicated flowsheet visualization section. Section 1 has a Mermaid diagram but no auto-generated topology display.

## Decision
Use **networkx + matplotlib** (zero extra deps beyond networkx already in env) to auto-generate a directed graph from the model's FlowsheetBlock structure showing:
- Nodes: Feed, CSTR, Mixer, PFR
- Edges: material streams with labels for key species flows

Add sidebar note about IFV for interactive visualization.

## Location
`idaes_examples/cstrpfrinseries/ipynb/propenedimer.ipynb` — new Section 4a between Section 4 (Flowsheet Construction) and Section 5 (Initialization).

## Acceptance Criteria
1. New markdown cell "## 4a. Flowsheet Topology Visualization" with narrative
2. New code cell using networkx + matplotlib producing a DiGraph plot
3. Renders inline in Jupyter Lab
4. Sidebar note about `idaes_ui.fv.visualize()` for interactive use
5. Notebook still executes fully (IPOPT solve + all metrics unchanged)
6. networkx import does not break existing code

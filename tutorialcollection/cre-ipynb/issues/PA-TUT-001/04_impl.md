# TUT-001 — Implementation

## Changes Made

### File: `idaes_examples/cstrpfrinseries/ipynb/propenedimer.ipynb`

**2 new cells inserted after Section 4 (cell b2570885, before Section 5 cell 097685e1):**

1. **Markdown cell (278e99d3)**: "## 4a. Flowsheet Topology Visualization"
   - Describes networkx approach for inline rendering
   - Sidebar note about idaes_ui for interactive 3D visualization

2. **Code cell (365e10a0)**: networkx + matplotlib DiGraph
   - Creates DiGraph with 5 nodes: Feed, CSTR, Mixer, PFR, B Cold Injection
   - 4 directed edges with stream labels (flow rates, temperatures)
   - Shell/box layout with color-coded nodes
   - Edge labels with white-background text boxes for readability
   - Left-to-right layout: Feed → CSTR → Mixer → PFR

## Self-check
- [x] Code cell imports networkx (available v3.4.2)
- [x] Uses matplotlib (already imported in Section 7)
- [x] References FEED, T_FEED, B_INJ, T_INJ from Section 4
- [x] No new dependencies beyond networkx (already installed)
- [x] Inline rendering via plt.show()

# TUT-002 — Plan

## Implementation
Insert 2 new cells after Section 4a code cell (365e10a0):

1. **Markdown cell**: "## 4b. IFV Flowsheet Diagram (Optional)"
   - Note that this requires idaes_ui
   - Explain it's separate from computational model

2. **Code cell**: try/except for idaes_ui
   - Import idaes_ui, IPython.display
   - Build minimal IDAES model with proper unit models:
     - Feed source → CSTR → Mixer → PFR
     - With pyomo.network.Arc connections
   - Call idaes_ui.fv.visualize(screenshot=True)
   - Display PNG inline
   - On ImportError: print install instructions

## Anti-False-Completion
1. Cells inserted after 365e10a0 ✓
2. Notebook executes (return code 0) ✓
3. idaes_ui import check works ✓

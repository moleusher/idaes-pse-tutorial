# TUT-001 — Explore

## Existing notebook structure
- 10 sections, 18 cells (markdown + code alternating)
- Section 4 (cell b2570885): Full flowsheet construction with CSTR/Mixer/PFR Var/Constraint/Expression
- Section 4 declares: `FEED`, `COMPS`, `m.fs.*` with all operating specs
- After Section 4, the model is fully constructed and discretized (m.fs has cstr_F, cstr_T, mix_F, mix_T, pfr_F, pfr_T, conversion, etc.)

## networkx availability
- networkx 3.4.2 available in `pse` conda env ✓

## idaes_ui availability  
- `idaes_ui.fv.visualize` importable ✓
- IFV launches separate web app (not inline); screenshot mode available

## Model structure for graph
After Section 4 execution:
- `m.fs` is a FlowsheetBlock with:
  - `cstr_F[COMPS]`, `cstr_T`, `cstr_V`, `cstr_UA`, `cstr_Tc` — CSTR vars
  - `mix_F[COMPS]`, `mix_T` — Mixer vars  
  - `pfr_F[COMPS, nu]`, `pfr_T[nu]` — PFR vars
  - `FEED` dict with inlet flows
  - `B_INJ` — intermediate B injection
- The flowsheet topology is: **Feed → CSTR → Mixer → PFR** with cold B injection into Mixer

## Graph design
- Directed graph (DiGraph) capturing material flow direction
- Nodes: Feed (source), CSTR, Mixer, PFR (sink)
- Edges: 
  - Feed → CSTR: "A=5.0, B=3.0 mol/s"
  - CSTR → Mixer: "A,B,C,D mol/s" (actual solved values if available)
  - B Injection → Mixer: "B=2.0 mol/s, 300K"  
  - Mixer → PFR: combined stream
- Layout: multipartite or shell layout for clean left-to-right

## Reference values (for edge labels)
- FEED["A"]=5.0, FEED["B"]=3.0
- B_INJ=2.0
- Post-solve values available from cstr_out, mix_out, pfr_out dicts

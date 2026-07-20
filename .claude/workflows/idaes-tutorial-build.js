// IDAES Tutorial Builder — fan-out research → synthesize → verify
//
// Usage:    /workflow idaes-tutorial-build
//           Workflow({name: "idaes-tutorial-build", args: {caseDir: "path/to/case"}})
//
// args.caseDir: path to case directory containing src/ and caseinstruction/ (default: auto-detect)
// args.notebookPath: where to write the .ipynb
// args.refConfigName: YAML config name for reference results (default: "forward_simulation.yaml")
//
// Phases:
//   1. Understand — parallel: read case instructions, explore source code, read ref config
//   2. Build     — synthesize property/reaction configs, write model, create notebook
//   3. Verify    — execute notebook, diff against reference, report

export const meta = {
  name: 'idaes-tutorial-build',
  description: 'Fan-out research IDAES API + build a self-contained tutorial notebook with inline exercises. Matches existing pure-Pyomo results within 1e-6.',
  whenToUse: 'Building IDAES tutorial notebooks for reactor engineering cases (CSTR, PFR, Mixer). Use when you have a working pure-Pyomo model and need a self-contained .ipynb tutorial.',
  phases: [
    { title: 'Understand', detail: 'Read case instructions, source code, config, and IDAES API' },
    { title: 'Build', detail: 'Synthesize property/reaction configs and generate notebook' },
    { title: 'Verify', detail: 'Execute notebook and diff against reference results' },
  ],
}

// ── Resolve paths ──────────────────────────────────────────────────
const CASE_DIR = args?.caseDir || 'idaes_examples/cstrpfrinseries'
const NOTEBOOK_PATH = args?.notebookPath || `${CASE_DIR}/ipynb/tutorial.ipynb`
const REF_CONFIG = args?.refConfigName || 'forward_simulation.yaml'

phase('Understand')

// 1a. Read case instruction and source code in parallel
const [instructions, sourceTree, refResults] = await parallel([
  () => agent(
    `Read ALL files in ${CASE_DIR}/caseinstruction/ and ${CASE_DIR}/src/.

    Extract:
    1. The reaction chemistry (stoichiometry, kinetics params, heat of reaction)
    2. Physical properties (Cp, density, molecular weights)
    3. Reactor configuration (feed rates, volumes, UA values, temperatures)
    4. All numerical constants needed to reproduce the model

    Output a structured summary.`,
    { label: 'read-case', schema: { type: 'object', properties: {
      chemistry: { type: 'string' }, properties: { type: 'string' },
      reactors: { type: 'string' }, constants: { type: 'string' }
    }, required: ['chemistry', 'properties', 'reactors', 'constants'] }}
  ),
  () => agent(
    `Read the config file ${CASE_DIR}/configs/${REF_CONFIG} and run the reference pure-Pyomo simulation.

    Command template:
      cd ${CASE_DIR} && PYTHONPATH=src /home/admin/miniconda3/envs/pse/bin/python -c "
      from eg_cstr_pfr.config import load_config
      from eg_cstr_pfr.runner import run_simulation
      config = load_config('configs/${REF_CONFIG}')
      model, result = run_simulation(config)
      print(f'CSTR_T={result.cstr_temperature_K:.15f}')
      print(f'CSTR_FA={result.cstr_outlet_flows_mol_s[\"A\"]:.15f}')
      ... (print all key values at full precision)
      "

    Capture all numerical reference values at full precision. Also record the PFR axial profile at key points (nu=0, 0.25, 0.5, 0.75, 1.0).

    Output a list of reference values for comparison.`,
    { label: 'ref-results', schema: { type: 'object', properties: {
      cstr_T: { type: 'number' }, cstr_F_out: { type: 'string' }, cstr_Q: { type: 'number' },
      mix_T: { type: 'number' },
      pfr_T_out: { type: 'number' }, pfr_F_out: { type: 'string' },
      conversion: { type: 'number' },
      pfr_profile: { type: 'string' }
    }, required: ['cstr_T', 'conversion', 'pfr_T_out'] }}
  ),
])

phase('Build')
log(`Chemistry: ${!!instructions?.chemistry}, Reference results: ${!!refResults?.cstr_T}`)

// 2. Build the notebook generator script
const buildResult = await agent(
  `Create a Python script that generates a self-contained Jupyter notebook (.ipynb) for this CSTR+PFR case.

Context from previous phases:
  Instructions: ${JSON.stringify(instructions)}
  Reference results: ${JSON.stringify(refResults)}

Requirements:
1. Self-contained — NO imports from the existing pure-Pyomo code
2. Embed ALL kinetic functions, balance equations, and constants inline
3. Use IDAES FlowsheetBlock + GenericParameterBlock for the framework feel
4. Use manual reactor equations that EXACTLY match the pure-Pyomo model (this is critical for 1e-6 accuracy — use the pfr_material_rhs/pfr_energy_rhs pattern from the balances module)
5. Notebook sections: Problem Statement, Imports, Property Package, Flowsheet Construction, Initialization, Solve, Profiles, Stream Table, Optimization, Summary
6. Include 4-5 inline exercises (marked with "Inline Exercise N:")
7. Fogler-style narrative (Elements of Chemical Reaction Engineering)
8. Output path: ${NOTEBOOK_PATH}
9. Keep total notebook under 100K tokens

KEY LESSONS LEARNED (apply these):
- IDAES CSTR/PFR unit models don't expose heat_transfer_coefficient/coolant_temperature — their 'heat' Var requires custom constraints, making exact matching hard. Use manual reactor equations inside FlowsheetBlock instead.
- The pfr_energy_rhs function MUST return (heat_gen - heat_rem) * V_total / cp_flow, NOT (heat_gen - heat_rem) * V_total. The /cp_flow prevents DAE stiffness.
- Use FpcTP state definition (not FTPx) for compatibility.
- Use pyomo.environ.exp (not math.exp) inside expression rules.
- CSTR volume should be a Var (bounds) that can be unfixed for optimization.
- PFR discretization: TransformFactory('dae.collocation'), nfe=20, ncp=3, scheme='LAGRANGE-RADAU'.

Write the complete Python generator script using nbformat.
Use code(r'''...''') syntax for code cells that contain docstrings (never use code(r"""...""") — inner """ breaks the outer raw string).
Use # comments instead of triple-quoted docstrings inside generated code cells.`,
  { label: 'write-notebook-generator', schema: { type: 'object', properties: {
    script: { type: 'string', description: 'Complete Python script that generates the notebook' },
    cell_summary: { type: 'string', description: 'List of cells and their purpose' }
  }, required: ['script'] }}
)

phase('Verify')

// 3. Execute and verify
const verifyResult = await agent(
  `Execute the following steps and report results:

1. Run the notebook generator script:
   /home/admin/miniconda3/envs/pse/bin/python <generator_script_path>

2. Extract all code cells from the generated notebook and execute them as one script:
   import nbformat, subprocess, os
   nb = nbformat.read('${NOTEBOOK_PATH}', as_version=4)
   code = '\\n\\n'.join(c.source for c in nb.cells if c.cell_type == 'code')
   os.chdir(os.path.dirname('${NOTEBOOK_PATH}'))
   result = subprocess.run(['/home/admin/miniconda3/envs/pse/bin/python', '-c', code],
                           capture_output=True, text=True, timeout=600,
                           env={**os.environ, 'MPLBACKEND': 'Agg'})

3. Compare simulation results against reference:
   Reference: ${JSON.stringify(refResults)}
   Max allowed deviation: 1e-6

4. Verify:
   - All cells execute without error
   - Simulation results match reference within 1e-6
   - Optimization converges to a feasible optimum
   - Notebook size is under 100K tokens (~33K bytes expected)

Output: PASS/FAIL with specific deviations for each metric.`,
  { label: 'verify', schema: { type: 'object', properties: {
    verdict: { type: 'string', enum: ['PASS', 'FAIL'] },
    max_deviation: { type: 'number' },
    notebook_tokens: { type: 'number' },
    errors: { type: 'string' },
    summary: { type: 'string' }
  }, required: ['verdict', 'max_deviation', 'summary'] }}
)

return { instructions, refResults, buildResult, verifyResult }

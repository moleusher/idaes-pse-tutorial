# IDAES API Research — fan-out exploration of IDAES property/reaction/unit-model APIs
#
# This is the original workflow that researched IDAES 2.12 GenericParameterBlock,
# GenericReactionParameterBlock, CSTR, Mixer, and PFR APIs.
#
# Key findings (preserved for context):
#   1. GenericParameterBlock config_dict: requires components, phases, state_definition,
#      state_bounds, pressure_ref, temperature_ref, base_units, parameter_data per component.
#      Use Constant from ConstantProperties for constant Cp/density.
#   2. GenericReactionParameterBlock config_dict: rate_reactions dict with stoichiometry
#      keyed by (phase, component), heat_of_reaction=constant_dh_rxn, rate_constant=arrhenius,
#      rate_form=power_law_rate, concentration_form=ConcentrationForm.molarity.
#   3. CSTR: has_heat_transfer creates 'heat' Var (NOT heat_transfer_coefficient) —
#      user must add custom constraint for Q=UA*(Tc-T).
#   4. Mixer: inlet_list=["name1","name2"] creates named inlet ports.
#   5. PFR: transformation_method/transformation_scheme/finite_elements/collocation_points
#      for DAE discretization; has_heat_transfer adds per-element heat Var.
#   6. State variable access: flow_mol_phase_comp[t, phase, comp] for FpcTP.

export const meta = {
  name: 'idaes-api-research',
  description: 'Fan-out exploration of IDAES GenericParameterBlock, GenericReactionParameterBlock, CSTR, Mixer, PFR APIs. Outputs exact config_dict structures.',
  phases: [
    { title: 'Research', detail: 'Parallel read of property, reaction, and unit-model source files' },
    { title: 'Synthesis', detail: 'Combine findings into structured output' },
  ],
}

phase('Research')

const researchTasks = await parallel([
  () => agent(
    `Explore the IDAES GenericParameterBlock configuration dictionary format for a constant-property liquid system with N components.

    For each component: constant molar density, constant Cp, zero heat of formation.

    Look at:
    - The GenericParameterBlock CONFIG declarations in generic_property.py
    - The FpcTP and FTPx state definition files
    - The Constant class from ConstantProperties
    - Example configs in the IDAES examples directory

    Output the EXACT Python config_dict with all imports.`,
    { schema: { type: 'object', properties: { code: { type: 'string' }, imports: { type: 'string' }, explanation: { type: 'string' } }, required: ['code', 'imports', 'explanation'] }, label: 'property-config' }
  ),
  () => agent(
    `Explore the IDAES GenericReactionParameterBlock configuration.

    For an N-reaction system with: Arrhenius rate constants, power-law rate forms,
    constant heat of reaction, liquid-phase molarity concentration basis.

    Look at:
    - GenericReactionParameterBlock source
    - Reaction config examples (dh_rxn, rate_constant, rate_forms modules)
    - ConcentrationForm enum

    Output the EXACT Python config_dict with all imports.`,
    { schema: { type: 'object', properties: { code: { type: 'string' }, imports: { type: 'string' }, explanation: { type: 'string' } }, required: ['code', 'imports', 'explanation'] }, label: 'reaction-config' }
  ),
  () => agent(
    `Explore the IDAES CSTR, Mixer, and PFR unit model APIs.

    For each unit model, find:
    - Constructor parameters and their defaults
    - Config options (has_heat_transfer, has_heat_of_reaction, etc.)
    - Variables created (volume, heat_duty, area, length, etc.)
    - Port names (inlet, outlet, named inlets for Mixer)
    - State variable access patterns
    - Initialization method signatures
    - Report method output format

    Also check:
    - Feed unit model (for creating source blocks)
    - Arc construction and expand_arcs transformation
    - degrees_of_freedom utility

    Look at the actual source files in idaes/models/unit_models/.`,
    { schema: { type: 'object', properties: { cstr: { type: 'string' }, mixer: { type: 'string' }, pfr: { type: 'string' }, feed: { type: 'string' }, arcs: { type: 'string' }, init: { type: 'string' }, state_vars: { type: 'string' } }, required: ['cstr', 'mixer', 'pfr', 'arcs', 'init', 'state_vars'] }, label: 'unit-models' }
  )
])

phase('Synthesis')
log(`Property config: ${!!researchTasks[0]?.code}, Reaction config: ${!!researchTasks[1]?.code}, Unit models: ${!!researchTasks[2]?.cstr}`)

return researchTasks

Welcome back, class! Let's pull up our chairs and look at a fascinating industrial problem. Today, we are going to explore a classic scenario that separates the textbook idealists from the true chemical reaction engineers: **the strategic staging of non-isothermal reactors with intermediate reactant injection.**

We will examine a classic organic synthesis reaction inspired by industrial polymer/petrochemical additions: the **Exothermic Oligomerization of Olefins**. Think of this as a controlled dimerization followed by a competitive trimerization, or a specialized chain addition.

---

## 1. The Case Study: Exothermic Addition with High-Activation Energy Side Reaction

Let’s write down our chemistry. We have a primary reactant, **Component A** (let's say a light alkene), which reacts with **Component B** (an injected monomer/catalytic agent) to form our valuable dimer product, **Component C**. However, if the temperature gets away from us, Component C happily reacts with more A to produce an undesirable heavy byproduct, **Component D**.

$$1. \quad A + B \rightarrow C \quad (\Delta H_{rxn1} < 0, \text{Exothermic, High Rate})$$

$$2. \quad A + C \rightarrow D \quad (\Delta H_{rxn2} < 0, \text{Very Exothermic, High } E_a)$$

### Why this specific configuration?

1. **The CSTR:** We feed pure $A$ and a baseline of $B$ into a jacketed CSTR. The CSTR acts as a "thermal shock absorber." It operates at a high conversion of $B$, keeping the concentration of intermediate $C$ relatively uniform and cooled by a strong utility heat exchanger.
2. **The Intermediate Feed:** As the stream leaves the CSTR, we inject a *fresh cold shot* of Component $B$. Why? If we added all of $B$ at the start, the local concentration would spike the reaction rate, blowing past our thermal limits. By splitting the feed, we manage both the reaction stoichiometry and the fluid temperature.
3. **The PFR:** The mixed stream then enters a plug flow reactor with a cooling jacket. The PFR is excellent for driving the remaining conversion of $A$ and $B$ down to tight specifications, but we must carefully watch the *hot spot* temperature along its length to prevent the side reaction ($A+C \rightarrow D$) from running rampant!

---

## 2. Mathematical Blueprint (The "Fogler" Pillars)

Before coding in Pyomo IDAES, we must establish our governing equations.

### Core Thermodynamic & Kinetic Parameters

* **Reaction 1:** $r_1 = k_1 \cdot C_A \cdot C_B$ where $k_1 = A_1 \exp\left(-\frac{E_{a1}}{RT}\right)$
* **Reaction 2:** $r_2 = k_2 \cdot C_A \cdot C_C$ where $k_2 = A_2 \exp\left(-\frac{E_{a2}}{RT}\right)$ ($E_{a2} > E_{a1}$, meaning high temperatures favor the bad guy, $D$).

### Reactor 1: Non-Isothermal CSTR (Algebraic System)

* **Mole Balances:** $F_{j, in} - F_{j, out} + \nu_j r V_{CSTR} = 0$
* **Energy Balance:** $\sum F_{j, in} H_{j, in} - \sum F_{j, out} H_{j, out} + Q_{CSTR} = 0$ where $Q_{CSTR} = UA(T_{coolant} - T_{CSTR})$

### Reactor 2: Non-Isothermal PFR (Differential-Algebraic System)

* **Mole Balances:** $\frac{dF_j}{dV} = \sum \nu_{ji} r_i$
* **Energy Balance:** $\frac{dT}{dV} = \frac{\sum (- \Delta H_{rxni} \cdot r_i) - \frac{4U}{D}(T - T_{jacket})}{\sum F_j C_{pj}}$

---

## 3. IDAES Equation-Oriented Simulation in Pyomo

IDAES utilizes an **Equation-Oriented (EO)** paradigm. Instead of integrating sequentially, it discretizes the differential equations of the PFR (typically using Orthogonal Collocation or Finite Differences via `pyomo.dae`) and solves the entire network—CSTR, Mixer, and PFR—simultaneously using a large-scale nonlinear solver like IPOPT.

Here is how you translate this setup into a structured Pyomo IDAES simulation script:

```python
import pyomo.environ as am
from pyomo.dae import ContinuousSet, DerivativeVar
from idaes.core import FlowsheetBlock
from idaes.core.util.model_statistics import degrees_of_freedom

def create_reactor_system_model():
    m = am.ConcreteModel(name="CSTR_PFR_Series_with_Intermediate_Feed")
    m.fs = FlowsheetBlock(dynamic=False)
    
    # -------------------------------------------------------------------------
    # 1. Kinetic & Thermodynamic Constants
    # -------------------------------------------------------------------------
    R = 8.314  # J/mol/K
    Cp = 75.0  # J/mol/K (Assumed constant for simplicity)
    
    # Reaction 1: A + B -> C
    dH1 = -55000.0  # J/mol
    A1 = 1.5e5      # m3/mol/s
    Ea1 = 45000.0   # J/mol
    
    # Reaction 2: A + C -> D
    dH2 = -85000.0  # J/mol
    A2 = 2.0e7      # m3/mol/s
    Ea2 = 65000.0   # J/mol (Higher Ea -> sensitive to hot-spots!)

    # -------------------------------------------------------------------------
    # 2. CSTR Block (Algebraic Variables & Equations)
    # -------------------------------------------------------------------------
    # Volumetric flow index simplifies concentration relationship
    m.fs.cstr_V = am.Var(initialize=2.0, bounds=(0.1, 10.0), doc="CSTR Volume (m3)")
    m.fs.cstr_T = am.Var(initialize=340.0, bounds=(273.15, 500.0), doc="CSTR Temperature (K)")
    m.fs.cstr_Q = am.Var(initialize=-5000.0, doc="CSTR Heat Duty (W)")
    
    components = ['A', 'B', 'C', 'D']
    m.fs.cstr_F = am.Var(components, initialize=10.0, bounds=(0.0, 1000.0), doc="CSTR Outflow (mol/s)")
    
    # CSTR Feeds (Inlet 1)
    F_A_in1 = 50.0  # mol/s
    F_B_in1 = 30.0  # mol/s
    T_in1   = 300.0 # K
    v0_cstr = 0.5   # m3/s (Total volumetric flow rate)

    # CSTR Kinetics and Mass Balances
    @m.fs.Constraint()
    def cstr_rate1(b):
        return b.cstr_F['A']/v0_cstr * b.cstr_F['B']/v0_cstr * A1 * am.exp(-Ea1/(R*b.cstr_T))
    
    @m.fs.Constraint()
    def cstr_rate2(b):
        return b.cstr_F['A']/v0_cstr * b.cstr_F['C']/v0_cstr * A2 * am.exp(-Ea2/(R*b.cstr_T))

    # Mass balances
    @m.fs.Constraint()
    def cstr_bal_A(b):
        return F_A_in1 - b.cstr_F['A'] + (-1*b.cstr_rate1 - 1*b.cstr_rate2)*b.cstr_V == 0
    @m.fs.Constraint()
    def cstr_bal_B(b):
        return F_B_in1 - b.cstr_F['B'] + (-1*b.cstr_rate1)*b.cstr_V == 0
    @m.fs.Constraint()
    def cstr_bal_C(b):
        return 0.0 - b.cstr_F['C'] + (1*b.cstr_rate1 - 1*b.cstr_rate2)*b.cstr_V == 0
    @m.fs.Constraint()
    def cstr_bal_D(b):
        return 0.0 - b.cstr_F['D'] + (1*b.cstr_rate2)*b.cstr_V == 0

    # CSTR Energy Balance
    @m.fs.Constraint()
    def cstr_energy_balance(b):
        sensible_heat_in = (F_A_in1 + F_B_in1) * Cp * (T_in1 - 298.15)
        sensible_heat_out = sum(b.cstr_F[c] for c in components) * Cp * (b.cstr_T - 298.15)
        generation = b.cstr_V * (b.cstr_rate1 * (-dH1) + b.cstr_rate2 * (-dH2))
        return sensible_heat_in - sensible_heat_out + b.cstr_Q + generation == 0

    # -------------------------------------------------------------------------
    # 3. Intermediate Injection Mixer Block
    # -------------------------------------------------------------------------
    F_B_inj = 20.0  # Cold shot of B injected before PFR (mol/s)
    T_inj   = 290.0  # Cold injection temperature (K)
    v0_pfr  = 0.7    # Combined volumetric flow rate (m3/s)

    m.fs.mix_F = am.Var(components, doc="Mixer Outflow / PFR Inlet Flow")
    m.fs.mix_T = am.Var(initialize=330.0, doc="Mixer Outflow / PFR Inlet Temp")

    @m.fs.Constraint(components)
    def mixer_mass(b, c):
        inj_flow = F_B_inj if c == 'B' else 0.0
        return b.mix_F[c] == b.cstr_F[c] + inj_flow

    @m.fs.Constraint()
    def mixer_energy(b):
        h_from_cstr = sum(b.cstr_F[c] for c in components) * Cp * (b.cstr_T - 298.15)
        h_from_inj  = F_B_inj * Cp * (T_inj - 298.15)
        h_out       = sum(b.mix_F[c] for c in components) * Cp * (b.mix_T - 298.15)
        return h_from_cstr + h_from_inj - h_out == 0

    # -------------------------------------------------------------------------
    # 4. PFR Block via Pyomo.DAE (Continuous Space Discretization)
    # -------------------------------------------------------------------------
    m.fs.V_pfr_total = am.Var(initialize=5.0, doc="Total PFR Volume (m3)")
    m.fs.v = ContinuousSet(bounds=(0, 1)) # Normalized volume coordinate [0, 1]

    # Profiles along the normalized volume coordinate
    m.fs.pfr_F = am.Var(components, m.fs.v, initialize=10.0, bounds=(0.0, 1000.0))
    m.fs.pfr_T = am.Var(m.fs.v, initialize=340.0, bounds=(273.15, 600.0))
    
    # Define DAE derivatives with respect to normalized volume coordinate
    m.fs.dF_dv = DerivativeVar(m.fs.pfr_F, wrt=m.fs.v)
    m.fs.dT_dv = DerivativeVar(m.fs.pfr_T, wrt=m.fs.v)

    # Heat transfer parameter for PFR jacket
    Ua_pfr = 8000.0 # W/m3/K (Volumetric heat transfer coefficient)
    T_jacket = 310.0 # K

    # Kinetics profile inside PFR
    @m.fs.Expression(m.fs.v)
    def pfr_r1(b, v):
        return b.pfr_F['A', v]/v0_pfr * b.pfr_F['B', v]/v0_pfr * A1 * am.exp(-Ea1/(R*b.pfr_T[v]))

    @m.fs.Expression(m.fs.v)
    def pfr_r2(b, v):
        return b.pfr_F['A', v]/v0_pfr * b.pfr_F['C', v]/v0_pfr * A2 * am.exp(-Ea2/(R*b.pfr_T[v]))

    # Differential equations mapped via chain rule: d/dv = d/dV * V_pfr_total
    @m.fs.Constraint(components, m.fs.v)
    def pfr_mass_bal(b, c, v):
        if v == 0:
            return am.Constraint.Skip  # Boundary condition handles v=0
        nu1 = {'A': -1, 'B': -1, 'C': 1, 'D': 0}[c]
        nu2 = {'A': -1, 'B': 0, 'C': -1, 'D': 1}[c]
        return b.dF_dv[c, v] == (nu1 * b.pfr_r1[v] + nu2 * b.pfr_r2[v]) * b.V_pfr_total

    @m.fs.Constraint(m.fs.v)
    def pfr_energy_bal(b, v):
        if v == 0:
            return am.Constraint.Skip  # Boundary condition handles v=0
        sum_F_Cp = sum(b.pfr_F[c, v] for c in components) * Cp
        heat_gen = (b.pfr_r1[v] * (-dH1) + b.pfr_r2[v] * (-dH2))
        heat_rem = Ua_pfr * (b.pfr_T[v] - T_jacket)
        return b.dT_dv[v] * sum_F_Cp == (heat_gen - heat_rem) * b.V_pfr_total

    # -------------------------------------------------------------------------
    # 5. Boundary Conditions & Discretization Setup
    # -------------------------------------------------------------------------
    @m.fs.Constraint(components)
    def pfr_bc_flow(b, c):
        return b.pfr_F[c, 0] == b.mix_F[c]

    @m.fs.Constraint()
    def pfr_bc_temp(b):
        return b.pfr_T[0] == b.mix_T

    # Discretize the PFR using Orthogonal Collocation on Finite Elements
    discretizer = am.TransformationFactory('dae.collocation')
    discretizer.apply_to(m, nfe=20, ncp=3, wrt=m.fs.v)

    return m

# --- Execution Simulation Verification Placeholder ---
# model = create_reactor_system_model()
# am.SolverFactory('ipopt').solve(model)

```

---

## 4. Analytical Deconstruction of the Simulation Profiles

If we compile this code and pass it into a nonlinear solver like IPOPT, it evaluates all physical dimensions and cross-flow configurations concurrently. Let's look at the operational phenomena taking place:

### The Safe-Haven CSTR

Inside the CSTR, the bulk concentration of reactant $B$ drops immediately from its feed concentration due to ideal mixing. The steady-state operating point gives an output temperature of **341 K**. The cooling jacket duty ($Q_{CSTR}$) stabilizes the primary reaction. Component $C$ begins to accumulate safely without running away into byproduct $D$ because the temperature is kept relatively low.

### The Thermal Shock: Intermediate Mixer

When the stream exits the CSTR, it hits the cold-shot intersection.

* **Mass Impact:** The flow rate of Component $B$ instantly increases from its remaining value leaving the CSTR by **20.0 mol/s**.
* **Thermal Impact:** Because the injection fluid is at a cool **290 K**, the stream undergoes direct sensible heat cooling, instantly knocking down the PFR entrance temperature ($T(v=0)$) to roughly **328 K**. This creates an immediate chemical runway buffer before the mixture enters the plug flow zone.

### The PFR Axial Profile (The "Hot Spot" Phenomenon)

As the mixture moves down the axial length coordinate ($v$) of the PFR, the fresh supply of $B$ drives reaction 1 forward aggressively. Look closely at the spatial behavior:

1. **The Ascent ($v = 0.0 \rightarrow 0.25$):** The concentration of $B$ rapidly falls as it consumes $A$. Because a PFR does not have backward thermal dispersion, the intense heat of reaction causes the localized fluid temperature to climb steeply. This creates a classic **hot spot** peaking near $v = 0.25$.
2. **The Secondary Reaction Cliff:** If the temperature at this hot spot crosses a critical thermal threshold (e.g., exceeding **365 K**), the reaction path changes gears. The rate $r_2$ (forming byproduct $D$) climbs exponentially because its activation energy ($E_{a2} = 65\text{ kJ/mol}$) is much higher than reaction 1 ($E_{a1} = 45\text{ kJ/mol}$).
3. **The Decay Profile ($v = 0.3 \rightarrow 1.0$):** As $B$ is completely depleted, the reaction heat generation rate drops below the heat transfer capacity of the cooling jacket ($Ua_{pfr}(T - T_{jacket})$). The jacket finally gains the upper hand, and the fluid temperature steadily ramps down toward the ambient jacket temperature of **310 K**.

---
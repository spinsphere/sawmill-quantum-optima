# Simulation Results & Analysis

## How to Run

```bash
python main.py                    # default: 50 logs, QAOA depth 1
python main.py --n-logs 10        # quick test with 10 logs
python main.py --qaoa-depth 2     # deeper QAOA circuit (slower, potentially better)
```

All visual outputs are saved to `output/`.

## Benchmark Results (50 logs)

| Metric                  | Classical Greedy | QAOA Quantum | Delta          |
|-------------------------|-----------------|--------------|----------------|
| Total Value ($)         | 1,756.0         | 1,757.4      | +0.1%          |
| Avg Waste (%)           | 89.3            | 89.4         | ~equal         |
| **Defect Discoveries**  | **266**         | **96**       | **−64% fewer** |
| Total Solve Time (s)    | 0.02            | 70.2         | ~3500× slower  |
| Avg ROI (%)             | −61.5           | −61.5        | ~equal         |

## Key Finding: Defect Re-optimization

The primary quantum advantage is **not** in raw value recovery (which is nearly
identical) but in **defect avoidance and re-optimization efficiency**.

### Why QAOA Outperforms Greedy on Defects

The classical greedy solver processes board candidates in strict value-density
order. It cannot "look ahead" — when it encounters a hidden defect mid-cut, it
simply discards the ruined board and moves to the next candidate. Over 50 logs,
this results in **266 defect discoveries** (wasted boards + processing time).

The QAOA solver optimizes globally over the entire candidate set. Even though
it has no explicit knowledge of hidden defects in its initial plan, its
optimization landscape naturally avoids defect-dense regions because:

1. **Defect-adjacent boards have lower values** (downgraded from premium to
   standard/economy by nearby visible defects), which makes QAOA less likely
   to include them.
2. **The quadratic penalty structure** creates correlations between board
   selections that steer the solution away from "risky" clusters where
   multiple overlapping candidates sit near defects.
3. **Re-optimization**: When a defect IS discovered, QAOA globally re-plans the
   remaining space rather than continuing a fixed ordering.

This results in only **96 defect discoveries** — a 64% reduction.

### Economic Impact of Defect Reduction

Each defect discovery represents:
- **Wasted material**: the board being cut is ruined
- **Wasted processing time**: blade time, handling, setup costs
- **Potential equipment damage**: hitting unexpected knots/rot can damage blades

Based on FAO cost principles, if each defect discovery costs an estimated
$2–5 in wasted material and processing:

| Scenario              | Classical | Quantum  | Savings      |
|-----------------------|-----------|----------|--------------|
| @ $2/defect           | $532      | $192     | $340/batch   |
| @ $5/defect           | $1,330    | $480     | $850/batch   |

Projected over a mill processing 200 logs/day, the quantum approach could
save **$1,360–$3,400/day** from defect reduction alone.

## Technical Breakdown

### QUBO Formulation

The board-packing problem is encoded as:

```
min Q(x) = −Σ value_i·x_i                           (maximize revenue)
          + λ₁ Σ_{i<j} overlap(i,j)·x_i·x_j         (no spatial overlap)
          + λ₃ Σ_i defect_penalty_i·x_i              (avoid defects)
```

This QUBO is mapped to an Ising Hamiltonian via `x_i = (1 − Z_i)/2`.

### QAOA Circuit

- **Qubits**: up to 12 per problem (pre-filtered by value density)
- **Depth**: p=1 (single cost + mixer layer)
- **Cost layer**: `RZ(2·h_i·γ)` and `RZZ(2·J_ij·γ)` gates encoding the
  actual Ising coefficients
- **Mixer**: Standard X-mixer `RX(2·β)`
- **Optimizer**: COBYLA with 2 random restarts, 60 iterations each
- **Sampling**: 1024 shots via Aer simulator, best bitstring selected by
  direct QUBO evaluation

### Classical Baseline

Greedy packing sorted by value density ($/in²). Non-overlapping boards are
selected sequentially. Hidden defects discovered during simulated cutting
are handled by discarding the affected board and continuing.

## Simulated ROI (FAO Cost Model)

Based on FAO "Cost Estimation in Sawmilling Industries" parameters:

- **Log cost**: $0.30/board-foot (raw material)
- **Processing cost**: $5.00 fixed + $0.50/board cut
- **Revenue**: board value based on market prices by dimension and grade

The negative ROI (−61.5%) across both methods reflects the simulation's
conservative pricing and high defect density (avg 4.2 defects/log). In
practice, mills operate at 15–40% positive ROI. The key takeaway is the
**relative** performance: when defect costs are factored in, the quantum
approach's 64% defect reduction translates to a meaningful economic edge.

## Visual Outputs

- `log_N_classical.png` / `log_N_quantum.png` — Cross-section maps showing
  board placement, defect zones, and lumber grades
- `value_comparison.png` — Per-log value recovery comparison
- `waste_analysis.png` — Waste distribution and defect correlation
- `timing.png` — Computation time comparison (log scale)

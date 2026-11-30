# CartIQ Advanced Optimization & Combinatorial Research Guide

> **V2 Innovation Foundation**  
> This module explores constraint-aware multi-objective shopping setup optimization,
> comparing Bounded Branch-and-Bound Backtracking search with Greedy heuristic baselines.
> The core academic application remains completely isolated and stable.

---

## 1. Problem Formulation & Mathematical Model

In standard e-commerce, recommendation engines recommend items independently ($p_i \in \text{Candidates}$).
In goal-based setup shopping, the shopper requires an entire **coherent bundle of mutually compatible equipment** across multiple categories (e.g. Laptop, Mouse, Hub, Bag, Storage) subject to multiple hard constraints and optimization goals.

### Variables & Constraints
Let $\mathcal{C} = \{c_1, c_2, \dots, c_m\}$ be the set of target product categories.
For each category $c_i$, let $\mathcal{P}_i$ be the set of available in-stock products.
A candidate setup is a selection:
$$X = \{p_1, p_2, \dots, p_k\} \quad \text{where } p_i \in \mathcal{P}_i \text{ and at most 1 product per category}$$

1. **Budget Constraint (Hard Constraint)**:
   $$\text{Total Cost } C(X) = \sum_{p \in X} \text{price}(p) \le B_{\max}$$

2. **Category Coverage (Hard Constraint)**:
   Let $\mathcal{E} \subseteq \mathcal{C}$ be the set of essential categories (e.g., Laptops and Mice for a coding setup).
   Every essential category must have exactly one selected product:
   $$\forall c \in \mathcal{E}, \quad |X \cap c| = 1$$

3. **Compatibility Invariants (Hard Constraint)**:
   Let $p_{\text{primary}} \in X$ be the primary computing device.
   Every accessory $a \in X \setminus \{p_{\text{primary}}\}$ must satisfy:
   $$\text{check\_compatibility}(p_{\text{primary}}, a) = \text{True}$$
   and no conflicting hardware specifications (connector mismatch, dimension overflow).

4. **Product Locks (Hard Constraint)**:
   If a user locks product $p^*$, then $p^* \in X$.

---

## 2. Optimization Objectives & Mathematical Definitions

### Product Utility Function
Each product $p$ provides utility $u(p) \in [0, 100]$:
$$u(p) = \min\left(100, 20 \times \text{rating}(p) + \text{spec\_bonus}(p)\right) \times w_{\text{category}}(c(p))$$
Where category importance weight $w_{\text{category}}$:
- **Essential**: $1.0$
- **Preferred**: $0.7$
- **Optional**: $0.4$

### Multi-Objective Formulations

#### Strategy A: Maximum Savings (Cost Minimization)
- **Objective**: Minimize total financial cost $C(X)$ subject to all hard constraints:
  $$\min_{X \in \mathcal{F}} C(X)$$
  *Tie-breaker*: Higher total utility $U(X)$, then lexicographic SKU.
- **Economic Assumption**: Customer seeks the most affordable functional setup satisfying their minimum essential functional requirements.

#### Strategy B: Maximum Suitability (Performance Maximization)
- **Objective**: Maximize cumulative equipment utility $U(X)$ within the budget ceiling:
  $$\max_{X \in \mathcal{F}} U(X) = \sum_{p \in X} u(p)$$
  *Tie-breaker*: Lower cost $C(X)$, then lexicographic SKU.
- **Economic Assumption**: Customer has allocated a fixed budget and wants the highest-rated, best-specified hardware possible.

#### Strategy C: Balanced Value (Pareto Trade-off)
- **Objective**: Regularized multi-objective trade-off balancing utility and budget margin:
  $$\max_{X \in \mathcal{F}} \left[ 0.60 \times \frac{U(X)}{U_{\max}} + 0.40 \times \frac{B_{\max} - C(X)}{B_{\max}} \right]$$
- **Economic Assumption**: Customer wants premium equipment without unnecessarily draining their entire budget cushion.

---

## 3. Algorithm Complexity & Pruning Strategies

### The Combinatorial Explosion
If there are $m$ categories with $|P_i|$ candidates each, the search space size is:
$$|\Omega| = \prod_{i=1}^m (|P_i| + 1)$$
For 5 categories with 8 candidates each:
$$|\Omega| = 9^5 = 59,049 \text{ combinations}$$
Brute-force exhaustive enumeration becomes computationally infeasible as catalogue size grows.

### Bounded Branch-and-Bound Backtracking
CartIQ implements two mathematical pruning bounds:
1. **Cost Pruning (Branch Pruning)**:
   $$\text{Current Cost } C_{\text{curr}} + \sum_{j > i, c_j \in \mathcal{E}} \min_{p \in \mathcal{P}_j}(\text{price}(p)) > B_{\max}$$
   If current cost plus the minimum possible cost of remaining essential categories exceeds budget, the entire subtree is pruned immediately.
2. **Compatibility Pruning**:
   If candidate $p$ is incompatible with the primary device, the entire subtree with $p$ is pruned without descending further.
3. **Safety Bounding**:
   - Node limit: $N_{\max} = 10,000$ states.
   - Timeout: $T_{\max} = 2.0$ seconds.
   - If bounded, `is_truncated = True` is reported. *We never claim global optimality when search is truncated.*

### Time Complexity Comparison
| Metric | Greedy Baseline | Bounded Backtracking |
|---|---|---|
| **Worst-case Time** | $O(\sum_{i=1}^m |P_i|)$ | $O(\prod_{i=1}^m |P_i|)$ (bounded at 10,000 nodes) |
| **Typical Runtime** | $\approx 2 - 7\text{ ms}$ | $\approx 30 - 150\text{ ms}$ |
| **Optimality** | No (locally myopic) | Yes (exact within search bound) |
| **Feasibility Guarantee** | May fail valid budgets | Guaranteed if feasible solution exists |

---

## 4. Benchmark Framework & Real Measured Results

Run command:
```powershell
.venv\Scripts\python.exe manage.py run_benchmark
```

### Actual Measured Benchmark Results Table
```
Scenario Name                          | Alg   | Feasible | Items | Cost (₹)  | Score    | Time (ms)
------------------------------------------------------------------------------------------------
Generous Budget Coding Setup           | BT    | YES      | 6     | 58,600    | 671.0    | 124.98
                                       | GR    | YES      | 6     | 56,400    | 667.0    | 7.07
------------------------------------------------------------------------------------------------
Tight Budget Squeeze (Greedy Failure)  | BT    | YES      | 3     | 52,300    | 265,990  | 2.83
                                       | GR    | NO       | 0     | 52,200    | 0.0      | 2.46
------------------------------------------------------------------------------------------------
Gaming Setup under Max Savings         | BT    | YES      | 2     | 50,800    | 1421740  | 80.14
                                       | GR    | YES      | 6     | 56,400    | 863,624  | 7.09
------------------------------------------------------------------------------------------------
Photography Setup with High Storage    | BT    | YES      | 6     | 56,400    | 562.2    | 79.19
                                       | GR    | YES      | 6     | 56,400    | 562.2    | 7.02
------------------------------------------------------------------------------------------------
Strict Infeasibility Boundary          | BT    | NO       | 0     | 0         | 0.0      | 1.39
                                       | GR    | NO       | 0     | 0         | 0.0      | 1.30
------------------------------------------------------------------------------------------------
```

### Summary Comparison
- **Bounded Backtracking Feasibility Rate**: **4/5 (80.0%)**
- **Greedy Baseline Feasibility Rate**: **3/5 (60.0%)**
- **Backtracking Nodes Explored**: 674 nodes in 288.5 ms total
- **Greedy Nodes Explored**: 43 nodes in 24.9 ms total

### Why Greedy Failed in Scenario 2 (The Subset-Sum Counterexample)
- **Setup**: Laptop L1 (₹50,000) locked. Budget = ₹52,500. Remaining budget = ₹2,500.
  * Essential categories: Laptop, Mouse, Hub.
  * Available Mice: M2 (₹3,000), M3 (₹2,200), M1 (₹800).
  * Available Hub: H1 (₹1,500).
- **Greedy Path**:
  * In category Mice, Greedy evaluates local utility. M3 (₹2,200) fits remaining ₹2,500 and has higher rating than M1. Greedy greedily selects M3!
  * New remaining budget = ₹2,500 - ₹2,200 = ₹300.
  * Moving to essential category Hubs: H1 costs ₹1,500 > ₹300. Greedy cannot add H1.
  * Essential category is unfulfilled! **Greedy reports Infeasible (NO)!**
- **Backtracking Path**:
  * Backtracking evaluates combinations. When it branches on M3, it detects H1 cannot fit and prunes the branch.
  * It backtracks and tests M1 (₹800). Remaining budget = ₹1,700.
  * In Hubs, H1 (₹1,500) fits (₹1,500 $\le$ ₹1,700).
  * Total cost = ₹50,000 + ₹800 + ₹1,500 = **₹52,300 $\le$ ₹52,500**.
  * **Backtracking successfully satisfies all essential constraints and finds a feasible solution!**

---

## 5. Optimization vs. Machine Learning

An industry evaluator or professor may ask: *"Why did you use optimization algorithms rather than Machine Learning?"*

| Dimension | Constraint-Aware Optimization | Machine Learning (e.g. Collaborative Filtering) |
|---|---|---|
| **Hard Constraints** | **Strict Guarantee**: Mathematical bounds prevent budget overflow or incompatible hardware. | **Statistical Approximation**: Cannot guarantee hard budget limits or physical connector matching. |
| **Explainability** | **100% Explainable**: Every decision traces directly to objective functions, weights, and constraints. | **Black Box / Latent**: Generates vector dot-products; cannot articulate why a specific cable was excluded. |
| **Data Requirements** | Requires only product specifications and rules. Works on cold-start items immediately. | Requires thousands of historic user interaction logs (clicks/purchases); suffers from cold-start problem. |
| **Role in CartIQ** | Solves the combinatorial setup synthesis problem. | In V2/future, ML can serve as a soft preference ranker, but optimization/rules always enforce hard gates. |

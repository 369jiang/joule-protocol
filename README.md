# The Joule Protocol (v1.0)
### An Open-Source Thermodynamic Monetary System

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25776969.svg)](https://doi.org/10.5281/zenodo.25776969)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Python 3.9+](https://img.shields.io/badge/Simulator-Python%203.9%2B%20(Zero%20Deps)-blue.svg)](#quickstart-run-all-7-adversarial-stress-tests-in-2-seconds)

**Author:** 369 Jiang *(Independent Researcher)*  
**Date:** January 1, 2027  
**Permanent Archival DOI (CERN Zenodo):** **[`10.5281/zenodo.25776969`](https://doi.org/10.5281/zenodo.25776969)**  
**Archival Working Paper (PDF):** **[Download `The_Joule_Protocol_v1.0.pdf`](./The_Joule_Protocol_v1.0.pdf)**  
**LaTeX Source:** [`The_Joule_Protocol_v1.0.tex`](./The_Joule_Protocol_v1.0.tex)  
**Correspondence:** `writer369jiang@gmail.com`

> **Disclosure Notice:** This working paper and companion reference implementation present an independent, non-commercial, open-source theoretical specification released for adversarial scholarly review. There is no token issuance, mainnet deployment, pre-mine, capital raise, or financial solicitation associated with this repository.

---

## Quickstart: Run All 7 Adversarial Stress Tests in 2 Seconds

Zero external packages required (**Python 3.9+ standard library only**). Clone the repository and execute the live post-quantum thermodynamic stress-test suite:

```bash
git clone https://github.com/369jiang/joule-protocol.git
cd joule-protocol
python3 simulator/run_stress_tests.py
```

### What the Live Simulation Verifies
1. **`TEST 1` — Real Post-Quantum Cryptography (`WOTS+-Merkle` over `SHA-3` + Un-Griefable Commit-Reveal):** Generates real 2,308-byte stateful XMSS-class hash-based post-quantum signatures (zero elliptic-curve / RSA exposure), proves bit-level forgery rejection, blocks one-time key reuse, and defeats both quantum mempool front-running and commit griefing.
2. **`TEST 2` — Circular Storage-Meter Spoofing & Kirchhoff Fraud Slashing (Attack 1):** Bars registered storage assets from primary re-minting, proves irreducible Second-Law loss (`100.00 MJ -> 32.56 MJ` in 5 loops) against disguised battery spoofing, and catches forged smart-meter telemetry via Substation Kirchhoff validation—automatically slashing bond into the Solvency Insurance Reserve $E_{\text{ins}}(t)$ and quarantining the node.
3. **`TEST 3` — Duck Curve Curtailment & Fossil-Fuel Gate (Attack 2 & Sec. 4.2):** Rejects non-clean generators (`coal`), enforces $\alpha_{\text{grid}} = 0.0$ on saturated midday grids (zero minting), and awards $\alpha_{\text{grid}} = 1.0$ when power routes to certified storage or flexible ASI compute.
4. **`TEST 4` — 365-Day Split-Demurrage Solvency, Real-Time Clearing & Hard Unbonding Guards (Eqs. 1–2):** Advances 365 daily ticks verifying exact conservation under $\lambda_{\text{ent}} = \lambda_{\text{phys}} + \lambda_{\text{div}}$ (`M_J = 926.0147 Exers == E_stored = 926.0147 Exers`, zero drift), verifies real-time grid clearing preserves $\Delta M_J = 0$, and confirms unsafe unbonding of $E_{\text{bonded}}(t)$ is strictly rejected.
5. **`TEST 5` — Bilateral No-Arbitrage Price Corridor (Eq. 3):** Shocks market price `-40%` (`$0.060`) and `+60%` (`$0.165`) and demonstrates autonomous convergence back inside `[$0.0985, $0.1046]` per Exer (`1 kWh`) without a central bank.
6. **`TEST 6` — PQ-Authorized Escrow & Shadow-Banking Rehypothecation Block (Sec. 5.2):** Blocks unauthorized third-party escrow grief-locking and mathematically prevents simultaneous collateral double-pledging via strict UTXO single-encumbrance custody.
7. **`TEST 7` — Dual-Channel Circulation & Constitutional Firewall (Sec. 1, 4.1 & 8):** Demonstrates direct `Nature -> Human` rooftop solar minting, voluntary `Human <-> Human` peer transfer, supply-neutral universal solar dividends ($\Delta M_J = 0$), and strict rejection of whale vote-weighting (`1 Verified Human = 1 Vote`, `0` voting power per Exer).

---

## Repository Structure

```text
joule-protocol/
├── The_Joule_Protocol_v1.0.pdf      # Typeset archival working paper (DOI: 10.5281/zenodo.25776969)
├── The_Joule_Protocol_v1.0.tex      # Reproducible LaTeX source
├── simulator/
│   ├── pqc_crypto.py                # Zero-dependency real WOTS+-Merkle SHA-3 post-quantum crypto
│   ├── joule_protocol.py            # Core thermodynamic ledger, Kirchhoff auditor & Swarm firewall
│   └── run_stress_tests.py          # Executable 7-test adversarial verification suite
└── contracts/
    └── JouleProtocol.sol            # Crypto-agile post-quantum reference Solidity contract (testnet/sim only)
```

---

## Abstract

For two centuries, monetary theory has oscillated between two fundamentally opposed doctrines: the **Currency School**, which seeks to constrain money creation through artificial supply restrictions to simulate scarcity and prevent inflation, and the **Banking School**, which insists credit must expand elastically in response to the demands of real economic activity. Yet neither offers a sufficient account of systemic financial instability. Both frameworks underestimate the capacity of **non-bank institutions and shadow banking networks** to create credit independently of conventional monetary aggregates and traditional banking balance sheets. Through bills of exchange, repo chains, collateral rehypothecation, and synthetic financial instruments, financial obligations can proliferate far beyond the apparent boundaries of the regulated perimeter whenever base money is either artificially rigid or privately hoardable with positive risk-free carry. Simultaneously, the prospective emergence of **Artificial Superintelligence (ASI)**, high-efficiency solar conversion, and controlled nuclear fusion disrupts both wage-based income distribution and the pre-industrial premise of energy scarcity, raising the institutional question of whether economic and political sovereignty will consolidate within a compute oligarchy.

This paper proposes **The Joule Protocol**: an open-source, bi-directional thermodynamic monetary architecture anchored directly to **1 Joule of standardized, grid-grade electrical exergy** (with practical SI settlement denominations such as `1 MJ` and `1 Exer = 3.6 MJ = 1 kWh`). Rejecting artificial monetary scarcity without permitting discretionary fiat seigniorage, new units are minted strictly via post-quantum hardware-attested clean energy generation, extinguished upon physical energy redemption, and subject to a continuous split thermodynamic demurrage rate calibrated to physical storage dissipation. By combining **physical endogenous elasticity**, **bilateral energy-arbitrage price bounds**, **post-quantum cryptographic non-rehypothecation**, **ASI compute as a planetary spatial arbitrage equalizer**, and a **constitutional firewall** separating economic allocation from privacy-preserving Swarm Intelligence direct democracy (`1 Verified Human = 1 Vote`), the protocol synthesizes the valid insights of both monetary schools, structurally contains shadow credit, and aligns monetary issuance with the thermodynamic reality of an energy-abundant civilization.

**JEL Classification:** `E42`, `E51`, `G23`, `Q43`, `O33`  
**Keywords:** Monetary Systems; Exergy; Currency School; Banking School; Shadow Banking; Demurrage; Post-Quantum Cryptography; Artificial Superintelligence; Direct Democracy

---

## Core Mathematical Equations

**1. Master Thermodynamic Supply Conservation Law** (in SI seconds $\text{s}$, with $M_J = U + D$ and split demurrage $\lambda_{\text{ent}} = \lambda_{\text{phys}} + \lambda_{\text{div}}$):

$$
M_J(t) = M_J(0) + \int_{0}^{t} \Big[ \alpha_{\text{grid}}(\tau) \eta_{\text{grid}} P_{\text{gen}}(\tau) - P_{\text{burn}}(\tau) - \lambda_{\text{phys}} M_J(\tau) \Big] d\tau
$$

**2. Stock-Flow Physical Solvency Constraint** (including Protocol Solvency Insurance Reserve $E_{\text{ins}}$):

$$
M_J(t) \le E_{\text{stored}}(t) + E_{\text{bonded}}(t) + E_{\text{ins}}(t)
$$

**3. Bilateral No-Arbitrage Price Corridor:**

$$
v_{\text{red}}(1 - \varepsilon) \le p_J \le c_{\text{supply}}^{\text{del}}(1 + \varepsilon)
$$

---

## Open Adversarial Scholarly Review

Physicists, power-grid engineers, macroeconomists, and cryptographers are invited to stress-test every equation, solvency invariant, smart contract rule, and attack vector in **Section 9** of [`The_Joule_Protocol_v1.0.pdf`](./The_Joule_Protocol_v1.0.pdf) and run [`simulator/run_stress_tests.py`](./simulator/run_stress_tests.py).

- **Found a formal flaw, attack vector, or edge case?** Please open a **[GitHub Issue](https://github.com/369jiang/joule-protocol/issues)** with a counter-proof or technical critique.
- **Direct correspondence:** `writer369jiang@gmail.com`

---

## Citation (BibTeX)

```bibtex
@misc{jiang2027joule,
  author       = {Jiang, 369},
  title        = {The Joule Protocol (v1.0): An Open-Source Thermodynamic Monetary System},
  year         = {2027},
  month        = jan,
  howpublished = {Working Paper, CERN Zenodo and GitHub},
  doi          = {10.5281/zenodo.25776969},
  url          = {https://github.com/369jiang/joule-protocol},
  note         = {License: CC-BY 4.0}
}
```

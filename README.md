# The Joule Protocol (v1.0)
### An Open-Source Thermodynamic Monetary System

**Author:** 369 Jiang  
**Date:** January 1, 2027  
**License:** [CC-BY 4.0 International](https://creativecommons.org/licenses/by/4.0/)  
**Correspondence:** `writer369jiang@gmail.com`  
**Archival Paper (PDF):** **[Download `The_Joule_Protocol_v1.0.pdf`](./The_Joule_Protocol_v1.0.pdf)**  
**LaTeX Source:** [`The_Joule_Protocol_v1.0.tex`](./The_Joule_Protocol_v1.0.tex)  
**Permanent DOI (CERN Zenodo):** *(Pending issuance — will be pinned here upon archival)*

> **Disclosure Notice:** This repository hosts an independent, non-commercial, open-source theoretical specification released for open peer critique. There is no token sale, no pre-mine, no ICO, and no financial solicitation associated with this work.

---

## Abstract

For two centuries, monetary theory has oscillated between two fundamentally opposed doctrines: the **Currency School**, which seeks to constrain money creation through artificial supply restrictions to simulate scarcity and prevent inflation, and the **Banking School**, which insists credit must expand elastically in response to the demands of real economic activity. Yet neither offers a sufficient account of systemic financial instability. Both frameworks underestimate the capacity of non-bank institutions and shadow banking networks to create credit independently of conventional monetary aggregates and traditional banking balance sheets. Through bills of exchange, repo chains, collateral rehypothecation, and synthetic financial instruments, financial obligations can proliferate far beyond the apparent boundaries whenever base money is either artificially rigid or privately hoardable with positive risk-free carry. 

Simultaneously, the imminent arrival of **Artificial Superintelligence (ASI)**, high-efficiency solar conversion, and controlled nuclear fusion breaks both wage-based distribution and the pre-industrial premise of energy scarcity, forcing civilization to confront whether economic and political power will consolidate permanently inside a compute oligarchy.

**The Joule Protocol** proposes an open-source, bi-directional thermodynamic monetary architecture anchored directly to **1 Joule of standardized, grid-grade electrical exergy** (with practical SI settlement units such as `1 MJ` or `1 Exer = 3.6 MJ = 1 kWh`).

---

## Master Thermodynamic Supply Equation

At any instant $t$, the total circulating supply of Energy Units $M_J(t)$ (measured in Joules) evolves strictly according to the open-source conservation law:

$$M_J(t) = M_J(0) + \int_{0}^{t} \Big[\,\alpha_{\text{grid}}(\tau)\,\eta_{\text{grid}}\,P_{\text{gen}}(\tau) - P_{\text{burn}}(\tau) - \lambda_{\text{ent}}\,M_J(\tau)\,\Big]\,d\tau$$

---

## Core Architectural Pillars

1. **Deconstructing the Scarcity Fallacy:** Exposes artificial monetary scarcity (hard caps) as an artifact of pre-industrial energy poverty rather than a permanent law of economics, distinguishing *thermodynamic abundance* (`1 Exer = 1 kWh` invariant) from *fiat inflation*.
2. **Bi-Directional Thermodynamic Coupling & Open-Hardware Attestation:** Proof-of-Generation minting ($P_{\text{gen}}$) gated by open-source verifiable silicon (RISC-V / PUF Secure Elements) and substation Kirchhoff cross-validation ($\sum I_k = 0$), paired with Marginal Grid Utility Gating ($\alpha_{\text{grid}} \in [0, 1]$) and Burn-on-Consumption redemption ($P_{\text{burn}}$).
3. **Thermodynamic Demurrage ($\lambda_{\text{ent}}$) & Four-Layer Shadow-Banking Elimination:** Calibrates idle-balance decay ($\approx 2.0\%\text{--}3.0\%$/yr) to physical battery self-discharge while enforcing strict cryptographic single-encumbrance custody (non-rehypothecation) and non-enforceability of unbacked synthetic IOUs.
4. **ASI Compute as Planetary Spatial Equalizer:** Narrows regional electricity price dispersion by relocating flexible silicon compute to stranded clean exergy and exporting uniform intelligence globally over fiber.
5. **The Constitutional Firewall:** Strictly separates economic energy (`0` voting weight) from political sovereignty governed by real-time Swarm Intelligence Direct Democracy (`1 Verified Human = 1 Vote`).

---

## Open Adversarial Peer Review

Physicists, power-grid engineers, macroeconomists, and cryptographers are invited to stress-test every equation, arbitrage bound, and attack vector in **Section 9** of [`The_Joule_Protocol_v1.0.pdf`](./The_Joule_Protocol_v1.0.pdf).

- **Found a flaw or edge case?** Please open a **[GitHub Issue](https://github.com/369jiang/joule-protocol/issues)** with a formal counter-proof or critique.
- **Direct correspondence:** `writer369jiang@gmail.com`

---

## Citation (BibTeX)

```bibtex
@misc{jiang2027joule,
  author       = {Jiang, 369},
  title        = {The Joule Protocol (v1.0): An Open-Source Thermodynamic Monetary System},
  year         = {2027},
  month        = jan,
  howpublished = {Open-Source Theoretical Specification, GitHub},
  url          = {https://github.com/369jiang/joule-protocol},
  note         = {License: CC-BY 4.0}
}
```

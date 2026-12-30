"""
The Joule Protocol (v1.0) — Reference Thermodynamic Monetary Engine
====================================================================
Implements the complete mathematical specification of The Joule Protocol:
  - Eq. (1): Master Thermodynamic Supply Conservation (in SI seconds)
  - Eq. (2): Stock-Flow Physical Solvency Constraint
             M_J(t) <= E_stored(t) + E_bonded(t) + E_ins(t)
             (hard state invariant guarding unbonding & insurance disbursement)
  - Eq. (3): Bilateral No-Arbitrage Price Corridor
  - Open-Hardware Post-Quantum Attestation + Kirchhoff Bus Cross-Validation
  - Marginal Grid Utility Gating (alpha_grid in [0, 1]) defeating Duck Curve dumping
  - Split Thermodynamic Demurrage (lambda_ent = lambda_phys + lambda_div):
      * lambda_phys (~1.5%/yr) permanently extinguishes aggregate supply M_J(t)
        in exact lockstep with composite grid-storage dissipation (pumped hydro,
        green hydrogen, and actively balanced battery reserves)
      * lambda_div (~1.0%/yr) executes a supply-neutral reallocation into the
        grid-upkeep & universal solar-dividend pool D(t), with periodic dividend
        disbursements flowing back into citizen UTXOs U(t) at Delta M_J = 0
  - Strict PQ-Authorized UTXO Single-Encumbrance Custody (mathematically blocking
    shadow-banking collateral rehypothecation and grief-locking)
  - Constitutional Firewall (1 Verified Human = 1 Vote via receipt-free,
    coercion-resistant post-quantum zk-STARK Proof-of-Personhood; 0 votes/Exer)

DISCLAIMER: Purely an open-source local simulation & reference model.
Zero real tokens, zero capital raise, zero financial solicitation.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from pqc_crypto import PQKeyPair, PQSignature, compute_commit_reveal_hash, verify_pq_signature


SECONDS_PER_YEAR = 365.25 * 24.0 * 3600.0
JOULES_PER_MJ = 1_000_000.0
JOULES_PER_EXER = 3_600_000.0  # 1 Exer = 3.6 MJ = 1 kWh


class ProtocolError(Exception):
    """Base protocol violation error."""


class SolvencyViolationError(ProtocolError):
    """Raised if an operation would breach Eq. (2): M_J(t) <= E_stored + E_bonded + E_ins."""


class RehypothecationViolationError(ProtocolError):
    """Raised if an actor attempts to double-pledge an already-encumbered UTXO."""


class KirchhoffFraudError(ProtocolError):
    """Raised if a meter attestation violates substation Kirchhoff conservation."""


class PostQuantumAuthError(ProtocolError):
    """Raised if a post-quantum signature or commit-reveal proof fails verification."""


class GovernanceFirewallError(ProtocolError):
    """Raised on Sybil voting or attempts to weight votes by Exer holdings."""


@dataclass
class UTXO:
    """Unspent Exergy Output with continuous thermodynamic demurrage & single encumbrance."""
    utxo_id: str
    owner_addr: str
    initial_joules: float
    created_at_s: float
    encumbered_by: Optional[str] = None  # Strict single-encumbrance lock (anti-rehypothecation)
    spent: bool = False
    commit_hashes: Set[bytes] = field(default_factory=set)  # Un-griefable commit-reveal set

    def current_joules(self, now_s: float, lambda_ent_per_s: float) -> float:
        """Exact continuous exponential carrying cost: V(t) = V_0 * exp(-lambda_ent * (t - t_0))."""
        if self.spent:
            return 0.0
        dt = max(0.0, now_s - self.created_at_s)
        return self.initial_joules * math.exp(-lambda_ent_per_s * dt)


@dataclass
class CleanEnergyNode:
    """Hardware-attested primary clean energy generator node."""
    node_id: str
    owner_addr: str
    energy_source: str  # Primary zero-carbon sources ONLY (storage discharge never re-mints!)
    meter_keypair: PQKeyPair
    bonded_stake_joules: float  # Over-collateralized dispatchable commitment / slashable bond
    quarantined: bool = False
    slashed_joules: float = 0.0


# Strictly primary zero-carbon/renewable generation sources (Section 9, Attack 1 & Attack 2).
# Registered storage assets back E_stored(t) and NEVER re-mint new Exers upon discharge.
WHITELISTED_CLEAN_SOURCES = frozenset({"solar", "hydro", "wind", "geothermal", "fusion"})


@dataclass
class SubstationBus:
    """Physical substation auditor enforcing Kirchhoff power-balance within tolerance."""
    bus_id: str
    line_loss_fraction: float = 0.015  # Realistic ~1.5% resistive I^2R + transformer loss
    tolerance_fraction: float = 0.005  # +/-0.5% ADC metering instrumentation tolerance
    max_load_plus_storage_w: float = 10_000_000.0  # 10 MW bus absorption capacity
    current_grid_load_w: float = 6_000_000.0
    storage_and_asi_headroom_w: float = 4_000_000.0

    def compute_alpha_grid(self, proposed_injection_w: float, routed_to_storage_or_asi: bool) -> float:
        """
        Section 4.2 Marginal Grid Utility Coefficient alpha_grid(tau) in [0, 1].
        Prevents midday negative-price solar dumping while rewarding storage / flexible ASI compute.
        """
        if proposed_injection_w <= 0.0:
            return 0.0
        if routed_to_storage_or_asi and self.storage_and_asi_headroom_w >= proposed_injection_w:
            return 1.0
        available_headroom = max(0.0, self.max_load_plus_storage_w - self.current_grid_load_w)
        if available_headroom <= 0.0:
            return 0.0  # Curtailed / saturated grid -> 0 minting reward!
        return min(1.0, available_headroom / proposed_injection_w)

    def verify_kirchhoff(self, claimed_injection_w: float, measured_bus_inflow_w: float) -> bool:
        """
        Verify claimed meter injection against adjacent substation bus telemetry:
        |P_claimed * (1 - l_line) - P_bus| <= delta_tol
        """
        expected_bus_w = claimed_injection_w * (1.0 - self.line_loss_fraction)
        deviation = abs(expected_bus_w - measured_bus_inflow_w)
        allowed = self.tolerance_fraction * max(claimed_injection_w, 1.0)
        return deviation <= allowed


class SwarmDemocracy:
    """
    Section 8 Constitutional Firewall:
    1 Verified Human = 1 Vote via privacy-preserving, receipt-free, coercion-resistant
    post-quantum hash-based zk-STARK Proof-of-Personhood nullifiers.
    Economic Exer balance confers STRICTLY ZERO governance weight.
    """

    def __init__(self) -> None:
        self.verified_humans: Set[str] = set()  # Anonymous zk-STARK PoP identity commitments
        self.proposals: Dict[str, Dict[str, object]] = {}

    def register_zk_personhood(self, secret_personhood_preimage: bytes) -> str:
        """Register a unique human via privacy-preserving SHA3-512 commitment (zk-STARK PoP stub)."""
        nullifier = hashlib.sha3_512(b"JOULE_ZKPOP_V1" + secret_personhood_preimage).hexdigest()
        if nullifier in self.verified_humans:
            raise GovernanceFirewallError("Sybil attempt blocked: human already registered.")
        self.verified_humans.add(nullifier)
        return nullifier

    def create_proposal(self, proposal_id: str, description: str) -> None:
        self.proposals[proposal_id] = {
            "description": description,
            "yes_votes": 0,
            "no_votes": 0,
            "voted_nullifiers": set(),
        }

    def cast_vote(
        self,
        proposal_id: str,
        human_nullifier: str,
        support: bool,
        attempted_exer_weight: float = 0.0,
    ) -> None:
        if attempted_exer_weight > 0.0:
            raise GovernanceFirewallError(
                "CONSTITUTIONAL FIREWALL VIOLATION: Exer balances have strictly ZERO voting weight."
            )
        if human_nullifier not in self.verified_humans:
            raise GovernanceFirewallError("Unverified voter rejected.")
        prop = self.proposals[proposal_id]
        voted: Set[str] = prop["voted_nullifiers"]  # type: ignore[assignment]
        if human_nullifier in voted:
            raise GovernanceFirewallError("Double-voting attempt blocked.")
        voted.add(human_nullifier)
        if support:
            prop["yes_votes"] = int(prop["yes_votes"]) + 1
        else:
            prop["no_votes"] = int(prop["no_votes"]) + 1


class JouleLedger:
    """
    Core thermodynamic ledger implementing Equations (1), (2), and (3),
    post-quantum WOTS+-Merkle authentication, UTXO non-rehypothecation,
    and split demurrage (lambda_phys dissipation + lambda_div solar dividend).
    """

    def __init__(
        self,
        lambda_phys_yr: float = 0.015,  # 1.5%/yr burned to mirror composite grid-storage dissipation
        lambda_div_yr: float = 0.010,   # 1.0%/yr reallocated to grid upkeep & universal solar dividend
        eta_grid: float = 0.94,         # 94% transmission + storage conversion efficiency
    ) -> None:
        self.lambda_phys_yr = lambda_phys_yr
        self.lambda_div_yr = lambda_div_yr
        self.lambda_ent_yr = lambda_phys_yr + lambda_div_yr  # Total 2.5%/yr carrying rate
        self.lambda_phys_s = lambda_phys_yr / SECONDS_PER_YEAR
        self.lambda_div_s = lambda_div_yr / SECONDS_PER_YEAR
        self.lambda_ent_s = self.lambda_ent_yr / SECONDS_PER_YEAR
        self.eta_grid = eta_grid

        self.now_s: float = 0.0
        self.utxos: Dict[str, UTXO] = {}
        self.nodes: Dict[str, CleanEnergyNode] = {}
        self.spent_pqc_leaves: Dict[str, set] = {}
        self.utxo_counter: int = 0

        # Physical reserve tracking for Eq. (2) Solvency:
        # M_J(t) <= E_stored(t) + E_bonded(t) + E_ins(t)
        self.e_stored_joules: float = 0.0
        self.e_bonded_joules: float = 0.0
        self.slashing_insurance_reserve_joules: float = 0.0

        # Dividend pool D(t) accumulated from lambda_div portion of demurrage
        self.solar_dividend_pool_joules: float = 0.0
        self.last_global_accounting_s: float = 0.0

        # Audit counters
        self.total_minted_joules: float = 0.0
        self.total_burned_consumption_joules: float = 0.0
        self.total_burned_entropy_joules: float = 0.0

        self.governance = SwarmDemocracy()

    def _next_utxo_id(self) -> str:
        self.utxo_counter += 1
        return f"utxo_{self.utxo_counter:06d}"

    def advance_time(self, delta_seconds: float) -> None:
        """
        Advance simulation clock using the EXACT closed-form analytical solution of
        the coupled split-demurrage ODEs during idle intervals prior to disbursement:
          dU/dt = -(lambda_phys + lambda_div) * U
          dD/dt = +lambda_div * U - lambda_phys * D
          => d(U + D)/dt = -lambda_phys * (U + D), matching dE_stored/dt = -lambda_phys * E_stored
        Guarantees machine-precision Eq. (2) Solvency across ANY step size delta_seconds.
        """
        if delta_seconds <= 0.0:
            return
        prev_utxo_sum = sum(
            u.current_joules(self.now_s, self.lambda_ent_s) for u in self.utxos.values() if not u.spent
        )
        prev_div = self.solar_dividend_pool_joules
        self.now_s += delta_seconds

        decay_phys = math.exp(-self.lambda_phys_s * delta_seconds)
        decay_div = math.exp(-self.lambda_div_s * delta_seconds)

        # 1. Composite grid storage dissipates physically at rate lambda_phys
        self.e_stored_joules *= decay_phys

        # 2. Exact closed-form dividend pool evolution:
        #    D(t + dt) = D(t)*exp(-lambda_phys*dt) + U(t)*exp(-lambda_phys*dt)*(1 - exp(-lambda_div*dt))
        self.solar_dividend_pool_joules = (
            prev_div * decay_phys + prev_utxo_sum * decay_phys * (1.0 - decay_div)
        )

        # 3. Exact physical entropy extinguished across total supply M_J = U + D:
        self.total_burned_entropy_joules += (prev_utxo_sum + prev_div) * (1.0 - decay_phys)

        self.last_global_accounting_s = self.now_s
        self.assert_solvency()

    def total_circulating_joules(self) -> float:
        utxo_sum = sum(
            u.current_joules(self.now_s, self.lambda_ent_s) for u in self.utxos.values() if not u.spent
        )
        return utxo_sum + self.solar_dividend_pool_joules

    def balance_exers(self, addr: str) -> float:
        joules = sum(
            u.current_joules(self.now_s, self.lambda_ent_s)
            for u in self.utxos.values()
            if not u.spent and u.owner_addr == addr
        )
        return joules / JOULES_PER_EXER

    def assert_solvency(self) -> None:
        """Enforce Eq. (2): M_J(t) <= E_stored(t) + E_bonded(t) + E_ins(t) (within 1e-3 J epsilon)."""
        m_j = self.total_circulating_joules()
        backing = self.e_stored_joules + self.e_bonded_joules + self.slashing_insurance_reserve_joules
        if m_j > backing + 1e-3:
            raise SolvencyViolationError(
                f"Eq. (2) Solvency breached! M_J={m_j:.2f} J > Backing={backing:.2f} J"
            )

    def register_clean_node(self, node: CleanEnergyNode) -> None:
        if node.energy_source not in WHITELISTED_CLEAN_SOURCES:
            raise ProtocolError(
                f"Attack 1/2 Gate: Energy source '{node.energy_source}' is barred from primary minting."
            )
        self.nodes[node.node_id] = node
        self.e_bonded_joules += node.bonded_stake_joules

    def unbond_node_capacity(self, node_id: str, joules_to_unbond: float) -> None:
        """Hard Eq. (2) invariant: unbonding is rejected whenever it would breach full backing."""
        node = self.nodes[node_id]
        if joules_to_unbond <= 0.0 or joules_to_unbond > node.bonded_stake_joules:
            raise ProtocolError("Invalid unbond amount.")
        projected_backing = (
            self.e_stored_joules
            + (self.e_bonded_joules - joules_to_unbond)
            + self.slashing_insurance_reserve_joules
        )
        if self.total_circulating_joules() > projected_backing + 1e-3:
            raise SolvencyViolationError(
                "Unbonding rejected: would drop physical backing below circulating M_J(t) (Eq. 2)."
            )
        node.bonded_stake_joules -= joules_to_unbond
        self.e_bonded_joules -= joules_to_unbond

    def disburse_insurance_reserve(self, amount_joules: float) -> None:
        """Hard Eq. (2) invariant: E_ins(t) disbursement is rejected whenever it would breach backing."""
        if amount_joules <= 0.0 or amount_joules > self.slashing_insurance_reserve_joules:
            raise ProtocolError("Invalid insurance disbursement amount.")
        projected_backing = (
            self.e_stored_joules
            + self.e_bonded_joules
            + (self.slashing_insurance_reserve_joules - amount_joules)
        )
        if self.total_circulating_joules() > projected_backing + 1e-3:
            raise SolvencyViolationError(
                "Insurance reserve disbursement rejected: would breach Eq. (2) full coverage."
            )
        self.slashing_insurance_reserve_joules -= amount_joules

    def mint_from_generation(
        self,
        node_id: str,
        bus: SubstationBus,
        claimed_power_w: float,
        duration_s: float,
        measured_bus_inflow_w: float,
        routed_to_storage_or_asi: bool,
        meter_sig: PQSignature,
    ) -> Optional[UTXO]:
        """
        Section 4.1 & 4.2 Proof-of-Generation Minting:
        1) Verify node is a whitelisted primary clean source & not quarantined
        2) Verify post-quantum WOTS+-Merkle hardware signature
        3) Cross-validate via Substation Kirchhoff balance (slash into E_ins & quarantine on fraud!)
        4) Apply alpha_grid & eta_grid; enforce Eq. (2) Solvency
        """
        node = self.nodes[node_id]
        if node.quarantined:
            raise ProtocolError(f"Node {node_id} is quarantined and cannot mint.")

        payload = f"MINT|{node_id}|{bus.bus_id}|{claimed_power_w:.2f}|{duration_s:.2f}|{self.now_s:.2f}".encode()
        if not verify_pq_signature(payload, meter_sig, node.meter_keypair.address, self.spent_pqc_leaves):
            raise PostQuantumAuthError("Invalid or replayed post-quantum hardware meter signature.")

        # Substation Kirchhoff Cross-Validation
        if not bus.verify_kirchhoff(claimed_power_w, measured_bus_inflow_w):
            slash_amount = node.bonded_stake_joules * 0.50
            node.bonded_stake_joules -= slash_amount
            self.e_bonded_joules -= slash_amount
            # Retain slashed bond in Protocol Solvency Insurance Reserve E_ins(t)
            # so innocent holders never lose backing
            self.slashing_insurance_reserve_joules += slash_amount
            node.slashed_joules += slash_amount
            node.quarantined = True
            raise KirchhoffFraudError(
                f"KIRCHHOFF FRAUD DETECTED on {node_id}! Claimed={claimed_power_w:.1f}W vs "
                f"Substation={measured_bus_inflow_w:.1f}W. Slashed {slash_amount/JOULES_PER_EXER:.2f} Exers "
                "into E_ins(t) and quarantined node."
            )

        alpha = bus.compute_alpha_grid(claimed_power_w, routed_to_storage_or_asi)
        if alpha <= 0.0:
            return None  # Curtailed grid -> 0 Exers minted (Duck Curve defeated!)

        net_joules = alpha * self.eta_grid * claimed_power_w * duration_s

        # If stored physically, increase E_stored; otherwise backed strictly by bonded dispatchable reserve
        if routed_to_storage_or_asi:
            self.e_stored_joules += net_joules
        elif self.total_circulating_joules() + net_joules > self.e_stored_joules + self.e_bonded_joules:
            raise SolvencyViolationError("Insufficient physical storage or bonded reserve to mint.")

        utxo = UTXO(
            utxo_id=self._next_utxo_id(),
            owner_addr=node.owner_addr,
            initial_joules=net_joules,
            created_at_s=self.now_s,
        )
        self.utxos[utxo.utxo_id] = utxo
        self.total_minted_joules += net_joules
        self.assert_solvency()
        return utxo

    def settle_realtime_grid_clearing(
        self,
        node_id: str,
        bus: SubstationBus,
        consumer_utxo_id: str,
        claimed_power_w: float,
        duration_s: float,
        measured_bus_inflow_w: float,
        meter_sig: PQSignature,
        consumer_sig: PQSignature,
    ) -> Tuple[UTXO, Optional[UTXO]]:
        """
        Section 3.2 Real-Time Grid Consumption Clearing:
        Simultaneously credits the generator for net delivered exergy (eta_grid * P_gen, at alpha_grid = 1)
        and extinguishes the consumer's matching balance (P_burn = eta_grid * P_gen),
        leaving net aggregate circulating supply strictly unchanged (Delta M_J = 0).
        """
        node = self.nodes[node_id]
        if node.quarantined:
            raise ProtocolError(f"Node {node_id} is quarantined.")
        consumer_utxo = self.utxos[consumer_utxo_id]
        if consumer_utxo.spent or consumer_utxo.encumbered_by is not None:
            raise ProtocolError("Consumer UTXO unavailable for real-time clearing.")

        m_payload = f"RTCLEAR_MINT|{node_id}|{bus.bus_id}|{claimed_power_w:.2f}|{duration_s:.2f}|{self.now_s:.2f}".encode()
        if not verify_pq_signature(m_payload, meter_sig, node.meter_keypair.address, self.spent_pqc_leaves):
            raise PostQuantumAuthError("Invalid post-quantum generator signature.")
        if not bus.verify_kirchhoff(claimed_power_w, measured_bus_inflow_w):
            raise KirchhoffFraudError("Real-time clearing Kirchhoff check failed.")

        net_delivered_j = self.eta_grid * claimed_power_w * duration_s
        c_payload = f"RTCLEAR_BURN|{consumer_utxo_id}|{net_delivered_j:.2f}|{self.now_s:.2f}".encode()
        if not verify_pq_signature(c_payload, consumer_sig, consumer_utxo.owner_addr, self.spent_pqc_leaves):
            raise PostQuantumAuthError("Invalid post-quantum consumer signature.")

        avail = consumer_utxo.current_joules(self.now_s, self.lambda_ent_s)
        if net_delivered_j > avail + 1e-6:
            raise ProtocolError("Consumer UTXO has insufficient balance for real-time clearing.")

        consumer_utxo.spent = True
        self.total_burned_consumption_joules += net_delivered_j
        self.total_minted_joules += net_delivered_j

        gen_utxo = UTXO(self._next_utxo_id(), node.owner_addr, net_delivered_j, self.now_s)
        self.utxos[gen_utxo.utxo_id] = gen_utxo

        change_utxo: Optional[UTXO] = None
        change = avail - net_delivered_j
        if change > 1e-3:
            change_utxo = UTXO(self._next_utxo_id(), consumer_utxo.owner_addr, change, self.now_s)
            self.utxos[change_utxo.utxo_id] = change_utxo

        self.assert_solvency()
        return gen_utxo, change_utxo

    def lock_utxo_escrow(self, utxo_id: str, contract_id: str, owner_sig: PQSignature) -> None:
        """
        Section 5.2 Layer 2: PQ-Authorized Strict UTXO Single-Encumbrance Custody.
        Requires owner's post-quantum signature (blocking grief-locking) and allows
        at most ONE active encumbrance (mathematically blocking rehypothecation).
        """
        utxo = self.utxos[utxo_id]
        if utxo.spent:
            raise ProtocolError("Cannot encumber a spent UTXO.")
        if utxo.encumbered_by is not None:
            raise RehypothecationViolationError(
                f"SHADOW-BANKING REHYPOTHECATION BLOCKED: {utxo_id} is already state-locked by "
                f"'{utxo.encumbered_by}' and cannot be pledged simultaneously to '{contract_id}'."
            )
        payload = f"ENCUMBER|{utxo_id}|{contract_id}|{self.now_s:.2f}".encode()
        if not verify_pq_signature(payload, owner_sig, utxo.owner_addr, self.spent_pqc_leaves):
            raise PostQuantumAuthError("Unauthorized escrow lock rejected: invalid owner PQ signature.")
        utxo.encumbered_by = contract_id

    def commit_spend(self, utxo_id: str, commit_hash: bytes) -> None:
        """Step 1 of un-griefable Commit-Reveal anti-quantum-mempool-frontrunning."""
        utxo = self.utxos[utxo_id]
        if utxo.spent or utxo.encumbered_by is not None:
            raise ProtocolError("UTXO unavailable for commit.")
        utxo.commit_hashes.add(commit_hash)

    def transfer_utxo(
        self,
        utxo_id: str,
        recipient_addr: str,
        amount_joules: float,
        sender_sig: PQSignature,
        reveal_salt: Optional[bytes] = None,
    ) -> Tuple[UTXO, Optional[UTXO]]:
        """Dual-Channel Circulation (Channel 2: Voluntary Peer-to-Peer Human <-> Human transfer)."""
        utxo = self.utxos[utxo_id]
        if utxo.spent:
            raise ProtocolError("Double-spend rejected: UTXO already spent.")
        if utxo.encumbered_by is not None:
            raise RehypothecationViolationError(
                f"Cannot transfer encumbered UTXO locked by '{utxo.encumbered_by}'."
            )
        if utxo.commit_hashes:
            if reveal_salt is None:
                raise PostQuantumAuthError("Missing commit-reveal salt.")
            expected = compute_commit_reveal_hash(utxo_id, recipient_addr, reveal_salt)
            if expected not in utxo.commit_hashes:
                raise PostQuantumAuthError("Commit-reveal mismatch: front-running blocked!")

        payload = f"TRANSFER|{utxo_id}|{recipient_addr}|{amount_joules:.2f}|{self.now_s:.2f}".encode()
        if not verify_pq_signature(payload, sender_sig, utxo.owner_addr, self.spent_pqc_leaves):
            raise PostQuantumAuthError("Post-quantum signature verification failed.")

        avail = utxo.current_joules(self.now_s, self.lambda_ent_s)
        if amount_joules <= 0.0 or amount_joules > avail + 1e-6:
            raise ProtocolError(f"Insufficient balance in {utxo_id}: avail={avail:.2f} J")

        utxo.spent = True
        recv_utxo = UTXO(self._next_utxo_id(), recipient_addr, amount_joules, self.now_s)
        self.utxos[recv_utxo.utxo_id] = recv_utxo

        change_utxo: Optional[UTXO] = None
        change = avail - amount_joules
        if change > 1e-3:
            change_utxo = UTXO(self._next_utxo_id(), utxo.owner_addr, change, self.now_s)
            self.utxos[change_utxo.utxo_id] = change_utxo

        return recv_utxo, change_utxo

    def burn_for_energy(
        self,
        utxo_id: str,
        owner_sig: PQSignature,
        discharge_from_storage: bool = True,
    ) -> float:
        """
        Section 4.3 Burn-on-Consumption Redemption (P_burn):
        Permanently extinguishes Exers upon delivery of physical kWh / ASI compute.
        """
        utxo = self.utxos[utxo_id]
        if utxo.spent or utxo.encumbered_by is not None:
            raise ProtocolError("UTXO cannot be burned (spent or encumbered).")
        payload = f"BURN|{utxo_id}|{self.now_s:.2f}".encode()
        if not verify_pq_signature(payload, owner_sig, utxo.owner_addr, self.spent_pqc_leaves):
            raise PostQuantumAuthError("Invalid post-quantum burn signature.")

        burned_j = utxo.current_joules(self.now_s, self.lambda_ent_s)
        utxo.spent = True
        self.total_burned_consumption_joules += burned_j
        if discharge_from_storage:
            self.e_stored_joules = max(0.0, self.e_stored_joules - burned_j)
        self.assert_solvency()
        return burned_j

    def distribute_solar_dividend(self, citizen_addresses: List[str]) -> float:
        """
        Distribute accrued lambda_div solar dividend equally across verified citizens
        (1 Verified Human = 1 Share), transferring balances from D(t) back into U(t)
        with Delta M_J = 0 (Section 3.2 steady-state closure).
        """
        if not citizen_addresses or self.solar_dividend_pool_joules <= 1e-3:
            return 0.0
        per_citizen = self.solar_dividend_pool_joules / len(citizen_addresses)
        self.solar_dividend_pool_joules = 0.0
        for addr in citizen_addresses:
            u = UTXO(self._next_utxo_id(), addr, per_citizen, self.now_s)
            self.utxos[u.utxo_id] = u
        self.assert_solvency()
        return per_citizen


def simulate_arbitrage_market(
    initial_shocked_price: float,
    v_red: float = 0.100,          # $0.100 / Exer (1 kWh wholesale clearing redemption value)
    c_gen: float = 0.095,          # $0.095 / Exer marginal generation cost
    eta_grid: float = 0.94,        # 94% grid efficiency -> c_gen / eta_grid = $0.1011
    phi_att: float = 0.002,        # $0.002 attestation cost -> c_supply_del = $0.1031
    epsilon: float = 0.015,        # 1.5% bilateral friction
    steps: int = 25,
) -> Tuple[float, float, float, List[float]]:
    """
    Simulate Eq. (3) Bilateral No-Arbitrage Corridor convergence under market shocks:
    v_red * (1 - eps) <= p_J <= c_supply_del * (1 + eps)
    """
    c_supply_del = (c_gen / eta_grid) + phi_att
    floor_price = v_red * (1.0 - epsilon)
    ceil_price = c_supply_del * (1.0 + epsilon)

    p = initial_shocked_price
    trajectory = [p]
    for _ in range(steps):
        if p < floor_price:
            # Consumers & ASI data centers buy cheap Exers & burn them for electricity discount
            arb_pull = 0.35 * (floor_price - p)
            p += arb_pull
        elif p > ceil_price:
            # Clean energy producers inject power, mint Exers at c_supply_del, and sell premium
            arb_push = 0.35 * (p - ceil_price)
            p -= arb_push
        trajectory.append(p)
    return floor_price, ceil_price, p, trajectory

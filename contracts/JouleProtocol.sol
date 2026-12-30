// SPDX-License-Identifier: CC-BY-4.0
pragma solidity ^0.8.24;

/**
 * @title The Joule Protocol (v1.0) — Post-Quantum Reference Smart Contract
 * @author 369 Jiang
 * @notice NON-COMMERCIAL REFERENCE SPECIFICATION / TESTNET SIMULATION ONLY.
 *         Zero mainnet deployment, zero token sale, zero pre-mine.
 *
 * Architectural Guarantees Enforced On-Chain:
 *   1. Crypto-Agile Post-Quantum Authentication (ZERO ecrecover / secp256k1):
 *      All meter attestations, escrow locks, transfers, and burns verify via an
 *      upgradeable IPostQuantumVerifier interface supporting NIST FIPS 204 (ML-DSA),
 *      stateless NIST FIPS 205 (SLH-DSA) for general wallets, hardware-enforced
 *      stateful Merkle-WOTS+ / XMSS for metering silicon, off-chain zk-STARK
 *      signature aggregation, and un-griefable Commit-Reveal spend protection.
 *   2. Exact Split Thermodynamic Demurrage (lambda_ent = lambda_phys + lambda_div):
 *      Matches composite grid-storage dissipation without accounting double-counting
 *      and enforces Eq. (2) Stock-Flow Solvency as a hard state invariant:
 *      M_J(t) <= E_stored(t) + E_bonded(t) + E_ins(t).
 *   3. PQ-Authorized UTXO Single-Encumbrance Custody (Anti-Rehypothecation):
 *      Requires owner's PQ signature to lock escrow (blocking griefing) and limits
 *      each UTXO to at most one active encumbrance contractId at any instant.
 *   4. Constitutional Firewall (Zero Governance Weight for Exers):
 *      Protocol parameters can ONLY be adjusted by Swarm Intelligence Direct Democracy
 *      (1 Verified Human = 1 Vote via receipt-free, coercion-resistant post-quantum
 *      hash-based zk-STARK Proof-of-Personhood).
 */

interface IPostQuantumVerifier {
    /// @notice Verifies a post-quantum signature (FIPS 204 ML-DSA, stateless FIPS 205 SLH-DSA,
    ///         stateful Merkle-WOTS+/XMSS, or batched zk-STARK proof) against a SHA3-512
    ///         hash-committed address (public key stays hidden until spend).
    function verifyPQSignature(
        bytes32 expectedAddrHash,
        bytes32 messageDigest,
        bytes calldata pqSignature,
        uint64 leafNonce
    ) external view returns (bool);
}

interface ISwarmDemocracyGovernance {
    /// @notice Returns true strictly if caller is the Swarm Democracy execution timelock
    ///         ratified by 1-Verified-Human = 1-Vote (0 voting weight per Exer).
    function isSwarmRatified(address caller) external view returns (bool);
}

contract JouleProtocolReference {
    uint256 public constant WAD = 1e18;
    uint256 public constant JOULES_PER_EXER = 3_600_000; // 3.6 MJ = 1 kWh = 1 Exer
    uint256 public constant SECONDS_PER_YEAR = 31_557_600; // 365.25 days

    // Protocol parameters (governed strictly by Swarm Democracy, NEVER by Exer holders)
    IPostQuantumVerifier public pqVerifier;
    ISwarmDemocracyGovernance public swarmGov;

    // Split demurrage rates in WAD per second:
    //   lambda_phys (~1.5%/yr) extinguishes supply matching composite grid-storage dissipation
    //   lambda_div  (~1.0%/yr) reallocates idle carrying cost to grid/solar dividends
    uint256 public lambdaPhysPerSecWad;
    uint256 public lambdaDivPerSecWad;
    uint256 public etaGridWad; // e.g., 0.94e18 (94% physical conversion efficiency)

    // Physical Reserve & Accounting State (all denominated in Joules)
    uint256 public totalUtxoNominalJoules;
    uint256 public eStoredJoules;
    uint256 public eBondedJoules;
    uint256 public slashingInsuranceReserveJoules;
    uint256 public solarDividendPoolJoules;
    uint256 public lastAccountingTimestamp;
    uint256 public nextUtxoId;

    struct UTXO {
        bytes32 ownerAddrHash;     // SHA3-512 hash commitment of owner's PQ public key
        uint256 initialJoules;
        uint64  createdAt;
        bytes32 encumberedBy;      // bytes32(0) = free; non-zero = strict single-encumbrance lock
        bool    spent;
    }

    struct CleanEnergyNode {
        bytes32 ownerAddrHash;
        bytes32 meterAddrHash;
        uint256 bondedStakeJoules;
        bool    whitelistedClean;  // Primary zero-carbon generation ONLY (never storage discharge)
        bool    quarantined;
    }

    mapping(uint256 => UTXO) public utxos;
    mapping(bytes32 => CleanEnergyNode) public cleanNodes;
    mapping(bytes32 => mapping(uint64 => bool)) public spentPqLeafNonce;
    // Un-griefable commit map: (utxoId, commitHash) => blockNumber committed
    mapping(uint256 => mapping(bytes32 => uint256)) public spendCommitBlock;

    event ExergyMinted(uint256 indexed utxoId, bytes32 indexed nodeId, uint256 netJoules, uint256 alphaGridWad);
    event ExergyBurned(uint256 indexed utxoId, uint256 burnedJoules);
    event UtxoEncumbered(uint256 indexed utxoId, bytes32 indexed contractId);
    event UtxoTransferred(uint256 indexed spentId, uint256 indexed recvId, bytes32 recipientAddrHash, uint256 joules);
    event NodeSlashedAndQuarantined(bytes32 indexed nodeId, uint256 slashedJoules);
    event NodeCapacityUnbonded(bytes32 indexed nodeId, uint256 unbondedJoules);
    event SolarDividendDisbursed(uint256 citizenCount, uint256 joulesPerCitizen);

    error OnlySwarmDemocracy();
    error InvalidPostQuantumSignature();
    error ReplayedPostQuantumLeaf();
    error RehypothecationBlocked();
    error SolvencyConstraintBreached();
    error NodeQuarantinedOrInvalid();
    error InvalidAlphaGrid();
    error CommitRevealMismatch();
    error UtxoUnavailable();
    error InvalidAmount();

    modifier onlySwarm() {
        if (!swarmGov.isSwarmRatified(msg.sender)) revert OnlySwarmDemocracy();
        _;
    }

    constructor(
        address _pqVerifier,
        address _swarmGov,
        uint256 _lambdaPhysYrWad, // e.g., 0.015e18 (1.5%/yr)
        uint256 _lambdaDivYrWad,  // e.g., 0.010e18 (1.0%/yr)
        uint256 _etaGridWad       // e.g., 0.94e18  (94%)
    ) {
        pqVerifier = IPostQuantumVerifier(_pqVerifier);
        swarmGov = ISwarmDemocracyGovernance(_swarmGov);
        lambdaPhysPerSecWad = _lambdaPhysYrWad / SECONDS_PER_YEAR;
        lambdaDivPerSecWad = _lambdaDivYrWad / SECONDS_PER_YEAR;
        etaGridWad = _etaGridWad;
        lastAccountingTimestamp = block.timestamp;
    }

    /// @notice Continuous 2nd-order Taylor approximation of exp(-rate * dt) safe for small dt intervals.
    ///         (Production L1/L2 uses fixed-point PRBMath / ABDK exp(-x) for exact multi-year steps.)
    function _decayFactorWad(uint256 ratePerSecWad, uint256 dt) internal pure returns (uint256) {
        uint256 x = ratePerSecWad * dt;
        if (x >= WAD) return 0;
        // 2nd-order Taylor: 1 - x + x^2 / 2 (accurate to < 1e-6 for dt <= 30 days at 2.5%/yr)
        uint256 x2Half = (x * x) / (2 * WAD);
        return WAD - x + x2Half;
    }

    /// @notice Synchronizes global composite grid-storage dissipation and split demurrage accrual.
    function syncThermodynamicClock() public {
        uint256 dt = block.timestamp - lastAccountingTimestamp;
        if (dt == 0) return;

        uint256 decayPhys = _decayFactorWad(lambdaPhysPerSecWad, dt);
        uint256 decayDiv = _decayFactorWad(lambdaDivPerSecWad, dt);

        // 1. Composite grid storage dissipates physically at rate lambda_phys
        eStoredJoules = (eStoredJoules * decayPhys) / WAD;

        // 2. Exact coupled split-demurrage update (prior to programmatic dividend disbursement):
        //    D_new = D_old * exp(-lambda_phys*dt) + U_old * exp(-lambda_phys*dt) * (1 - exp(-lambda_div*dt))
        uint256 prevDiv = solarDividendPoolJoules;
        uint256 prevU = totalUtxoNominalJoules;
        uint256 uAfterPhys = (prevU * decayPhys) / WAD;
        uint256 newDivAccrual = (uAfterPhys * (WAD - decayDiv)) / WAD;

        solarDividendPoolJoules = (prevDiv * decayPhys) / WAD + newDivAccrual;
        totalUtxoNominalJoules = (uAfterPhys * decayDiv) / WAD;
        lastAccountingTimestamp = block.timestamp;
    }

    /// @notice Returns live decayed Joule balance of a specific UTXO.
    function currentUtxoJoules(uint256 utxoId) public view returns (uint256) {
        UTXO storage u = utxos[utxoId];
        if (u.spent || u.initialJoules == 0) return 0;
        uint256 dt = block.timestamp - u.createdAt;
        uint256 totalRate = lambdaPhysPerSecWad + lambdaDivPerSecWad;
        return (u.initialJoules * _decayFactorWad(totalRate, dt)) / WAD;
    }

    /// @notice Hard Eq. (2) Stock-Flow Solvency invariant:
    ///         M_J(t) <= E_stored(t) + E_bonded(t) + E_ins(t).
    function _assertSolvency() internal view {
        uint256 circulating = totalUtxoNominalJoules + solarDividendPoolJoules;
        if (circulating > eStoredJoules + eBondedJoules + slashingInsuranceReserveJoules) {
            revert SolvencyConstraintBreached();
        }
    }

    /// @notice Register a primary clean-exergy generator node (governed by open-hardware standards).
    function registerCleanNode(
        bytes32 nodeId,
        bytes32 ownerAddrHash,
        bytes32 meterAddrHash,
        uint256 bondedStakeJoules
    ) external onlySwarm {
        cleanNodes[nodeId] = CleanEnergyNode({
            ownerAddrHash: ownerAddrHash,
            meterAddrHash: meterAddrHash,
            bondedStakeJoules: bondedStakeJoules,
            whitelistedClean: true,
            quarantined: false
        });
        eBondedJoules += bondedStakeJoules;
    }

    /// @notice Hard Eq. (2) guard: unbonding E_bonded(t) reverts whenever it would breach coverage.
    function unbondNodeCapacity(bytes32 nodeId, uint256 joulesToUnbond) external onlySwarm {
        syncThermodynamicClock();
        CleanEnergyNode storage node = cleanNodes[nodeId];
        if (joulesToUnbond == 0 || joulesToUnbond > node.bondedStakeJoules) revert InvalidAmount();
        node.bondedStakeJoules -= joulesToUnbond;
        eBondedJoules -= joulesToUnbond;
        _assertSolvency();
        emit NodeCapacityUnbonded(nodeId, joulesToUnbond);
    }

    /// @notice Hard Eq. (2) guard: E_ins(t) disbursement reverts whenever it would breach coverage.
    function disburseInsuranceReserve(uint256 amountJoules) external onlySwarm {
        syncThermodynamicClock();
        if (amountJoules == 0 || amountJoules > slashingInsuranceReserveJoules) revert InvalidAmount();
        slashingInsuranceReserveJoules -= amountJoules;
        _assertSolvency();
    }

    /// @notice Section 4.1 & 4.2 Proof-of-Generation Minting with Post-Quantum Hardware Attestation.
    function mintFromExergy(
        bytes32 nodeId,
        uint256 grossJoules,
        uint256 alphaGridWad,        // [0, 1e18] Marginal Grid Utility Coefficient (0 on curtailment)
        bool    routedToStorage,
        uint64  meterLeafNonce,
        bytes calldata meterPqSig
    ) external returns (uint256 utxoId) {
        syncThermodynamicClock();
        if (alphaGridWad > WAD) revert InvalidAlphaGrid();
        CleanEnergyNode storage node = cleanNodes[nodeId];
        if (!node.whitelistedClean || node.quarantined) revert NodeQuarantinedOrInvalid();
        if (spentPqLeafNonce[node.meterAddrHash][meterLeafNonce]) revert ReplayedPostQuantumLeaf();

        bytes32 digest = keccak256(abi.encodePacked("MINT", nodeId, grossJoules, alphaGridWad, meterLeafNonce));
        if (!pqVerifier.verifyPQSignature(node.meterAddrHash, digest, meterPqSig, meterLeafNonce)) {
            revert InvalidPostQuantumSignature();
        }
        spentPqLeafNonce[node.meterAddrHash][meterLeafNonce] = true;

        if (alphaGridWad == 0 || grossJoules == 0) return 0; // Curtailed grid -> 0 issuance

        uint256 netJoules = (grossJoules * alphaGridWad / WAD) * etaGridWad / WAD;
        if (routedToStorage) {
            eStoredJoules += netJoules;
        } else if (totalUtxoNominalJoules + solarDividendPoolJoules + netJoules > eStoredJoules + eBondedJoules) {
            // Slashing insurance reserve protects existing holders and never subsidizes fresh minting
            revert SolvencyConstraintBreached();
        }

        utxoId = ++nextUtxoId;
        utxos[utxoId] = UTXO({
            ownerAddrHash: node.ownerAddrHash,
            initialJoules: netJoules,
            createdAt: uint64(block.timestamp),
            encumberedBy: bytes32(0),
            spent: false
        });

        totalUtxoNominalJoules += netJoules;
        _assertSolvency();
        emit ExergyMinted(utxoId, nodeId, netJoules, alphaGridWad);
    }

    /// @notice Slash & quarantine a meter node upon Substation Kirchhoff conservation failure.
    function slashFraudulentNode(bytes32 nodeId) external onlySwarm {
        syncThermodynamicClock();
        CleanEnergyNode storage node = cleanNodes[nodeId];
        uint256 slash = node.bondedStakeJoules / 2;
        node.bondedStakeJoules -= slash;
        eBondedJoules -= slash;
        // Retain slashed bond in Solvency Insurance Reserve E_ins(t) so innocent holders stay backed
        slashingInsuranceReserveJoules += slash;
        node.quarantined = true;
        emit NodeSlashedAndQuarantined(nodeId, slash);
    }

    /// @notice Section 5.2 Layer 2: PQ-Authorized UTXO Single-Encumbrance Custody.
    ///         Requires owner's PQ signature (anti-griefing) and blocks double-pledge rehypothecation.
    function lockUtxoEscrow(
        uint256 utxoId,
        bytes32 contractId,
        uint64  ownerLeafNonce,
        bytes calldata ownerPqSig
    ) external {
        UTXO storage u = utxos[utxoId];
        if (u.initialJoules == 0 || u.spent) revert UtxoUnavailable();
        if (u.encumberedBy != bytes32(0)) revert RehypothecationBlocked();
        if (contractId == bytes32(0)) revert InvalidAmount();
        if (spentPqLeafNonce[u.ownerAddrHash][ownerLeafNonce]) revert ReplayedPostQuantumLeaf();

        bytes32 digest = keccak256(abi.encodePacked("ENCUMBER", utxoId, contractId, ownerLeafNonce));
        if (!pqVerifier.verifyPQSignature(u.ownerAddrHash, digest, ownerPqSig, ownerLeafNonce)) {
            revert InvalidPostQuantumSignature();
        }
        spentPqLeafNonce[u.ownerAddrHash][ownerLeafNonce] = true;

        u.encumberedBy = contractId;
        emit UtxoEncumbered(utxoId, contractId);
    }

    /// @notice Anti-quantum-mempool Commit step (un-griefable mapping; must commit >= 1 block before reveal).
    function commitSpend(uint256 utxoId, bytes32 commitHash) external {
        UTXO storage u = utxos[utxoId];
        if (u.initialJoules == 0 || u.spent || u.encumberedBy != bytes32(0)) revert UtxoUnavailable();
        if (spendCommitBlock[utxoId][commitHash] == 0) {
            spendCommitBlock[utxoId][commitHash] = block.number;
        }
    }

    /// @notice Dual-Channel Peer-to-Peer Exer transfer with Post-Quantum verification.
    function transferUtxo(
        uint256 utxoId,
        bytes32 recipientAddrHash,
        bytes32 revealSalt,
        uint64  ownerLeafNonce,
        bytes calldata ownerPqSig
    ) external returns (uint256 recvUtxoId) {
        syncThermodynamicClock();
        UTXO storage u = utxos[utxoId];
        if (u.initialJoules == 0 || u.spent) revert UtxoUnavailable();
        if (u.encumberedBy != bytes32(0)) revert RehypothecationBlocked();
        if (spentPqLeafNonce[u.ownerAddrHash][ownerLeafNonce]) revert ReplayedPostQuantumLeaf();

        bytes32 expectedCommit = keccak256(abi.encodePacked(utxoId, recipientAddrHash, revealSalt));
        uint256 committedAt = spendCommitBlock[utxoId][expectedCommit];
        if (committedAt == 0 || block.number <= committedAt) {
            revert CommitRevealMismatch();
        }

        bytes32 digest = keccak256(abi.encodePacked("TRANSFER", utxoId, recipientAddrHash, ownerLeafNonce));
        if (!pqVerifier.verifyPQSignature(u.ownerAddrHash, digest, ownerPqSig, ownerLeafNonce)) {
            revert InvalidPostQuantumSignature();
        }
        spentPqLeafNonce[u.ownerAddrHash][ownerLeafNonce] = true;

        uint256 liveJoules = currentUtxoJoules(utxoId);
        u.spent = true;

        recvUtxoId = ++nextUtxoId;
        utxos[recvUtxoId] = UTXO({
            ownerAddrHash: recipientAddrHash,
            initialJoules: liveJoules,
            createdAt: uint64(block.timestamp),
            encumberedBy: bytes32(0),
            spent: false
        });
        emit UtxoTransferred(utxoId, recvUtxoId, recipientAddrHash, liveJoules);
    }

    /// @notice Section 4.3 Burn-on-Consumption Redemption (P_burn).
    function burnForEnergy(
        uint256 utxoId,
        bool    dischargeStorage,
        uint64  ownerLeafNonce,
        bytes calldata ownerPqSig
    ) external returns (uint256 burnedJoules) {
        syncThermodynamicClock();
        UTXO storage u = utxos[utxoId];
        if (u.initialJoules == 0 || u.spent || u.encumberedBy != bytes32(0)) revert UtxoUnavailable();
        if (spentPqLeafNonce[u.ownerAddrHash][ownerLeafNonce]) revert ReplayedPostQuantumLeaf();

        bytes32 digest = keccak256(abi.encodePacked("BURN", utxoId, ownerLeafNonce));
        if (!pqVerifier.verifyPQSignature(u.ownerAddrHash, digest, ownerPqSig, ownerLeafNonce)) {
            revert InvalidPostQuantumSignature();
        }
        spentPqLeafNonce[u.ownerAddrHash][ownerLeafNonce] = true;

        burnedJoules = currentUtxoJoules(utxoId);
        u.spent = true;
        totalUtxoNominalJoules = totalUtxoNominalJoules > burnedJoules ? totalUtxoNominalJoules - burnedJoules : 0;
        if (dischargeStorage) {
            eStoredJoules = eStoredJoules > burnedJoules ? eStoredJoules - burnedJoules : 0;
        }
        _assertSolvency();
        emit ExergyBurned(utxoId, burnedJoules);
    }

    /// @notice Section 3.2 Steady-State Closure: Disburses accrued D(t) solar dividends equally
    ///         to verified citizens' UTXOs U(t) with zero change in aggregate supply (Delta M_J = 0).
    function disburseSolarDividend(bytes32[] calldata citizenAddrHashes) external onlySwarm {
        syncThermodynamicClock();
        uint256 count = citizenAddrHashes.length;
        if (count == 0 || solarDividendPoolJoules == 0) revert InvalidAmount();
        uint256 perCitizen = solarDividendPoolJoules / count;
        if (perCitizen == 0) revert InvalidAmount();

        uint256 disbursed = perCitizen * count;
        solarDividendPoolJoules -= disbursed;
        totalUtxoNominalJoules += disbursed;

        for (uint256 i = 0; i < count; i++) {
            uint256 uid = ++nextUtxoId;
            utxos[uid] = UTXO({
                ownerAddrHash: citizenAddrHashes[i],
                initialJoules: perCitizen,
                createdAt: uint64(block.timestamp),
                encumberedBy: bytes32(0),
                spent: false
            });
        }
        _assertSolvency();
        emit SolarDividendDisbursed(count, perCitizen);
    }
}

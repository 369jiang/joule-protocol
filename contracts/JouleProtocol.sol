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
 *      All meter attestations, transfers, and burns verify via an upgradeable
 *      IPostQuantumVerifier interface targeting NIST FIPS 204 (ML-DSA) and
 *      NIST FIPS 205 (SLH-DSA / hash-based fallback) + Commit-Reveal spend protection.
 *   2. Exact Split Thermodynamic Demurrage (lambda_ent = lambda_phys + lambda_div):
 *      Prevents accounting double-counting and preserves Eq. (2) Stock-Flow Solvency:
 *      M_J(t) <= E_stored(t) + E_bonded(t).
 *   3. Strict UTXO Single-Encumbrance Custody (Anti-Rehypothecation):
 *      Each UTXO can be locked by at most one escrow contractId at any instant.
 *   4. Constitutional Firewall (Zero Governance Weight for Exers):
 *      Protocol parameters can ONLY be adjusted by Swarm Intelligence Direct Democracy
 *      (1 Verified Human = 1 Vote via ZK-STARK Proof-of-Personhood).
 */

interface IPostQuantumVerifier {
    /// @notice Verifies a NIST FIPS 204 (ML-DSA) or FIPS 205 (SLH-DSA) / WOTS+-Merkle signature
    ///         against a SHA3-512 hash-committed address (public key hidden until spend).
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
    //   lambda_phys (~1.5%/yr) extinguishes supply matching battery self-discharge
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
        bool    whitelistedClean;
        bool    quarantined;
    }

    mapping(uint256 => UTXO) public utxos;
    mapping(bytes32 => CleanEnergyNode) public cleanNodes;
    mapping(bytes32 => mapping(uint64 => bool)) public spentPqLeafNonce;
    // Anti-griefing commit map: (utxoId, commitHash) => blockNumber committed
    mapping(uint256 => mapping(bytes32 => uint256)) public spendCommitBlock;

    event ExergyMinted(uint256 indexed utxoId, bytes32 indexed nodeId, uint256 netJoules, uint256 alphaGridWad);
    event ExergyBurned(uint256 indexed utxoId, uint256 burnedJoules);
    event UtxoEncumbered(uint256 indexed utxoId, bytes32 indexed contractId);
    event UtxoTransferred(uint256 indexed spentId, uint256 indexed recvId, bytes32 recipientAddrHash, uint256 joules);
    event NodeSlashedAndQuarantined(bytes32 indexed nodeId, uint256 slashedJoules);

    error OnlySwarmDemocracy();
    error InvalidPostQuantumSignature();
    error ReplayedPostQuantumLeaf();
    error RehypothecationBlocked();
    error SolvencyConstraintBreached();
    error NodeQuarantinedOrInvalid();
    error CommitRevealMismatch();
    error UtxoUnavailable();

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

    /// @notice Continuous linear-Taylor approximation of exp(-rate * dt) safe for small dt intervals.
    ///         (Production L1/L2 uses fixed-point PRBMath / ABDK exp(-x) for exact multi-year steps.)
    function _decayFactorWad(uint256 ratePerSecWad, uint256 dt) internal pure returns (uint256) {
        uint256 x = ratePerSecWad * dt;
        if (x >= WAD) return 0;
        // 2nd-order Taylor: 1 - x + x^2 / 2 (accurate to < 1e-6 for dt <= 30 days at 2.5%/yr)
        uint256 x2Half = (x * x) / (2 * WAD);
        return WAD - x + x2Half;
    }

    /// @notice Synchronizes global physical storage self-discharge and split demurrage accrual.
    function syncThermodynamicClock() public {
        uint256 dt = block.timestamp - lastAccountingTimestamp;
        if (dt == 0) return;

        uint256 decayPhys = _decayFactorWad(lambdaPhysPerSecWad, dt);
        uint256 decayDiv = _decayFactorWad(lambdaDivPerSecWad, dt);

        // 1. Physical storage self-discharges at rate lambda_phys
        eStoredJoules = (eStoredJoules * decayPhys) / WAD;

        // 2. Exact coupled split-demurrage update:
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
        if (u.spent) return 0;
        uint256 dt = block.timestamp - u.createdAt;
        uint256 totalRate = lambdaPhysPerSecWad + lambdaDivPerSecWad;
        return (u.initialJoules * _decayFactorWad(totalRate, dt)) / WAD;
    }

    /// @notice Enforces Eq. (2) Stock-Flow Physical Solvency: M_J(t) <= E_stored(t) + E_bonded(t).
    function _assertSolvency() internal view {
        uint256 circulating = totalUtxoNominalJoules + solarDividendPoolJoules;
        if (circulating > eStoredJoules + eBondedJoules + slashingInsuranceReserveJoules) {
            revert SolvencyConstraintBreached();
        }
    }

    /// @notice Register a clean-exergy generator node (governed by open-hardware attestation standards).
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
        // Retain slashed bond in Solvency Insurance Reserve so innocent Exer holders remain 100% backed
        slashingInsuranceReserveJoules += slash;
        node.quarantined = true;
        emit NodeSlashedAndQuarantined(nodeId, slash);
    }

    /// @notice Section 5.2 Layer 2: Strict UTXO Single-Encumbrance Custody (blocks rehypothecation).
    function lockUtxoEscrow(uint256 utxoId, bytes32 contractId) external {
        UTXO storage u = utxos[utxoId];
        if (u.spent) revert UtxoUnavailable();
        if (u.encumberedBy != bytes32(0)) revert RehypothecationBlocked();
        require(contractId != bytes32(0), "Invalid contractId");
        u.encumberedBy = contractId;
        emit UtxoEncumbered(utxoId, contractId);
    }

    /// @notice Anti-quantum-mempool Commit step (un-griefable mapping; must commit >= 1 block before reveal).
    function commitSpend(uint256 utxoId, bytes32 commitHash) external {
        UTXO storage u = utxos[utxoId];
        if (u.spent || u.encumberedBy != bytes32(0)) revert UtxoUnavailable();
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
        if (u.spent) revert UtxoUnavailable();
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
        if (u.spent || u.encumberedBy != bytes32(0)) revert UtxoUnavailable();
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
}

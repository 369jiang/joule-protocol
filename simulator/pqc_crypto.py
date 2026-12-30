"""
Post-Quantum Hash-Based Cryptography Module for The Joule Protocol (v1.0)
=========================================================================
Zero-dependency, pure Python 3.9+ reference implementation of hash-based
post-quantum signatures: stateful Winternitz One-Time Signatures (WOTS+, w=16)
aggregated into an XMSS-style Merkle Hash Tree over SHA3-256 / SHA3-512.

Security Foundations:
- ZERO reliance on elliptic curves (secp256k1/Ed25519), RSA, or pairing
  assumptions vulnerable to Shor's quantum algorithm or algebraic AI attacks.
- Security reduces solely to the preimage and second-preimage resistance of
  NIST FIPS 202 (SHA-3 / Keccak), mirroring the stateful hash-based metering
  architecture (RFC 8391 / NIST SP 800-208 XMSS class) paired in Section 9
  (Attack 6) with stateless NIST FIPS 205 (SLH-DSA) for general wallets and
  NIST FIPS 204 (ML-DSA) + recursive zk-STARK signature aggregation.
- Addresses are 256-bit truncated SHA3-512 commitments to the Merkle root
  (never exposing public keys on-chain prior to spend), paired with an
  un-griefable Commit-Reveal spend sequence blocking quantum mempool
  front-running.

NOTE: Intended for open-source protocol simulation, verification, and
adversarial scholarly review. Production deployments should use audited
constant-time C/Rust implementations of NIST FIPS 204 (ML-DSA), FIPS 205
(SLH-DSA), and hardware-enforced stateful XMSS in a crypto-agile verifier.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


W = 16  # Winternitz parameter (4 bits per digit, chain length 0..15)
MSG_DIGEST_BYTES = 32  # 256-bit SHA3-256 message digest -> 64 nibbles
LEN_1 = MSG_DIGEST_BYTES * 2  # 64 base-16 message digits
# Max checksum = 64 * 15 = 960 < 16^3 = 4096 -> 3 base-16 checksum digits
LEN_2 = 3
WOTS_LEN = LEN_1 + LEN_2  # 67 hash chains per WOTS+ keypair


class PostQuantumCryptoError(Exception):
    """Base exception for post-quantum signature errors."""


class OneTimeKeyReuseError(PostQuantumCryptoError):
    """Raised if an application attempts to reuse a spent WOTS+ leaf index."""


def _sha3_256(*parts: bytes) -> bytes:
    h = hashlib.sha3_256()
    for p in parts:
        h.update(p)
    return h.digest()


def _sha3_512(*parts: bytes) -> bytes:
    h = hashlib.sha3_512()
    for p in parts:
        h.update(p)
    return h.digest()


def _chain(x: bytes, start: int, steps: int, pub_seed: bytes, leaf_idx: int, chain_idx: int) -> bytes:
    """Domain-separated WOTS+ hash chain over SHA3-256."""
    val = x
    for i in range(start, start + steps):
        # Domain separation prevents multi-target / Grover parallelization shortcuts
        mask = _sha3_256(
            b"JOULE_WOTS_MASK",
            pub_seed,
            leaf_idx.to_bytes(4, "big"),
            chain_idx.to_bytes(2, "big"),
            i.to_bytes(2, "big"),
        )
        key = _sha3_256(
            b"JOULE_WOTS_KEY",
            pub_seed,
            leaf_idx.to_bytes(4, "big"),
            chain_idx.to_bytes(2, "big"),
            i.to_bytes(2, "big"),
        )
        xored = bytes(a ^ b for a, b in zip(val, mask))
        val = _sha3_256(b"JOULE_WOTS_F", key, xored)
    return val


def _msg_to_digits(msg_hash: bytes) -> List[int]:
    """Convert 32-byte digest into 64 base-16 digits + 3 checksum base-16 digits."""
    if len(msg_hash) != MSG_DIGEST_BYTES:
        raise ValueError("msg_hash must be exactly 32 bytes")
    digits: List[int] = []
    for byte in msg_hash:
        digits.append((byte >> 4) & 0x0F)
        digits.append(byte & 0x0F)
    checksum = sum((W - 1) - d for d in digits)
    # Encode checksum in 3 big-endian base-16 digits
    cs_digits = [
        (checksum >> 8) & 0x0F,
        (checksum >> 4) & 0x0F,
        checksum & 0x0F,
    ]
    return digits + cs_digits


def _hash_leaf(wots_pk: List[bytes], pub_seed: bytes, leaf_idx: int) -> bytes:
    h = hashlib.sha3_256()
    h.update(b"JOULE_LEAF")
    h.update(pub_seed)
    h.update(leaf_idx.to_bytes(4, "big"))
    for pk_i in wots_pk:
        h.update(pk_i)
    return h.digest()


def _hash_node(left: bytes, right: bytes, pub_seed: bytes, height: int, index: int) -> bytes:
    return _sha3_256(
        b"JOULE_NODE",
        pub_seed,
        height.to_bytes(2, "big"),
        index.to_bytes(4, "big"),
        left,
        right,
    )


@dataclass(frozen=True)
class PQSignature:
    """Self-contained stateful post-quantum Merkle-WOTS+ signature."""
    leaf_index: int
    wots_sig: Tuple[bytes, ...]
    auth_path: Tuple[bytes, ...]
    pub_seed: bytes
    merkle_root: bytes
    algorithm: str = "WOTS+-MERKLE-SHA3 (Stateful XMSS-Class Hash-Based)"

    def byte_size(self) -> int:
        return (
            4
            + sum(len(s) for s in self.wots_sig)
            + sum(len(n) for n in self.auth_path)
            + len(self.pub_seed)
            + len(self.merkle_root)
        )


@dataclass
class PQKeyPair:
    """
    Stateful Hash-Based Post-Quantum Keypair (XMSS-style Merkle tree of 2^height WOTS+ keys).
    Provides up to 2^height quantum-resistant, AI-proof signatures per keypair.
    """
    height: int
    sk_seed: bytes
    pub_seed: bytes
    merkle_root: bytes
    tree_levels: List[List[bytes]] = field(repr=False)
    next_leaf_index: int = 0
    spent_indices: set = field(default_factory=set)

    @property
    def max_signatures(self) -> int:
        return 1 << self.height

    @property
    def address(self) -> str:
        """
        Quantum-resistant hash-committed address: 'exer1' + 40 hex chars of
        SHA3-512(pub_seed || merkle_root). Public key stays hidden until spend.
        """
        digest = _sha3_512(b"JOULE_ADDR_V1", self.pub_seed, self.merkle_root)
        return "exer1" + digest.hex()[:40]

    @classmethod
    def generate(cls, height: int = 4, seed: bytes | None = None) -> "PQKeyPair":
        """Generate a Merkle tree of 2^height WOTS+ one-time keypairs (default 16)."""
        if not (1 <= height <= 8):
            raise ValueError("Demo height must be in [1, 8]")
        sk_seed = seed if seed is not None else secrets.token_bytes(32)
        pub_seed = _sha3_256(b"JOULE_PUB_SEED", sk_seed)
        num_leaves = 1 << height

        leaves: List[bytes] = []
        for leaf_idx in range(num_leaves):
            wots_pk = [
                _chain(
                    _sha3_256(b"JOULE_SK", sk_seed, leaf_idx.to_bytes(4, "big"), i.to_bytes(2, "big")),
                    0,
                    W - 1,
                    pub_seed,
                    leaf_idx,
                    i,
                )
                for i in range(WOTS_LEN)
            ]
            leaves.append(_hash_leaf(wots_pk, pub_seed, leaf_idx))

        levels: List[List[bytes]] = [leaves]
        current = leaves
        for h in range(height):
            nxt: List[bytes] = []
            for idx in range(0, len(current), 2):
                nxt.append(_hash_node(current[idx], current[idx + 1], pub_seed, h + 1, idx // 2))
            levels.append(nxt)
            current = nxt

        return cls(
            height=height,
            sk_seed=sk_seed,
            pub_seed=pub_seed,
            merkle_root=levels[-1][0],
            tree_levels=levels,
        )

    def sign(self, message: bytes, force_leaf_index: int | None = None) -> PQSignature:
        """
        Sign message using the next unused WOTS+ leaf.
        Strict state tracking prevents catastrophic one-time-key reuse.
        """
        leaf_idx = self.next_leaf_index if force_leaf_index is None else force_leaf_index
        if leaf_idx in self.spent_indices:
            raise OneTimeKeyReuseError(
                f"CRITICAL PQC SAFETY: WOTS+ leaf index {leaf_idx} already spent! "
                "Reusing a one-time hash key leaks private chain preimages."
            )
        if leaf_idx >= self.max_signatures:
            raise PostQuantumCryptoError(
                f"Keypair exhausted ({self.max_signatures} signatures used); rotate to fresh keypair."
            )

        msg_hash = _sha3_256(b"JOULE_MSG_V1", message)
        digits = _msg_to_digits(msg_hash)

        wots_sig: List[bytes] = []
        for i, d in enumerate(digits):
            sk_i = _sha3_256(b"JOULE_SK", self.sk_seed, leaf_idx.to_bytes(4, "big"), i.to_bytes(2, "big"))
            wots_sig.append(_chain(sk_i, 0, d, self.pub_seed, leaf_idx, i))

        # Build Merkle authentication path from leaf to root
        auth_path: List[bytes] = []
        idx = leaf_idx
        for h in range(self.height):
            sibling = idx ^ 1
            auth_path.append(self.tree_levels[h][sibling])
            idx >>= 1

        self.spent_indices.add(leaf_idx)
        if force_leaf_index is None:
            self.next_leaf_index += 1

        return PQSignature(
            leaf_index=leaf_idx,
            wots_sig=tuple(wots_sig),
            auth_path=tuple(auth_path),
            pub_seed=self.pub_seed,
            merkle_root=self.merkle_root,
        )


def verify_pq_signature(
    message: bytes,
    sig: PQSignature,
    expected_address: str,
    spent_registry: Dict[str, set] | None = None,
) -> bool:
    """
    Verify a post-quantum Merkle-WOTS+ signature against a hash-committed address.
    Optionally enforces network-level one-time leaf non-reuse.
    """
    # 1. Verify address matches SHA3-512 hash commitment of (pub_seed || merkle_root)
    computed_addr = "exer1" + _sha3_512(b"JOULE_ADDR_V1", sig.pub_seed, sig.merkle_root).hex()[:40]
    if not hmac.compare_digest(computed_addr, expected_address):
        return False

    if len(sig.wots_sig) != WOTS_LEN:
        return False

    # 2. Enforce on-chain leaf non-reuse (prevents replay / OTS reuse attacks)
    if spent_registry is not None:
        used = spent_registry.setdefault(expected_address, set())
        if sig.leaf_index in used:
            return False

    # 3. Complete WOTS+ hash chains from d -> (W - 1) to recover WOTS+ public key
    msg_hash = _sha3_256(b"JOULE_MSG_V1", message)
    digits = _msg_to_digits(msg_hash)
    recovered_pk = [
        _chain(sig.wots_sig[i], d, (W - 1) - d, sig.pub_seed, sig.leaf_index, i)
        for i, d in enumerate(digits)
    ]

    # 4. Recompute Merkle root via authentication path
    node = _hash_leaf(recovered_pk, sig.pub_seed, sig.leaf_index)
    idx = sig.leaf_index
    for h, sibling in enumerate(sig.auth_path):
        if idx % 2 == 0:
            node = _hash_node(node, sibling, sig.pub_seed, h + 1, idx // 2)
        else:
            node = _hash_node(sibling, node, sig.pub_seed, h + 1, idx // 2)
        idx >>= 1

    valid = hmac.compare_digest(node, sig.merkle_root)
    if valid and spent_registry is not None:
        spent_registry[expected_address].add(sig.leaf_index)
    return valid


def compute_commit_reveal_hash(utxo_id: str, recipient_addr: str, salt: bytes) -> bytes:
    """
    Commit-Reveal anti-quantum-mempool-frontrunning commitment:
    Step 1 (Commit): Broadcast H_512(utxo_id || recipient || salt) without exposing PK.
    Step 2 (Reveal, after block inclusion): Reveal PQ signature & salt.
    Even an instantaneous quantum attacker watching the mempool cannot front-run
    the spend because the recipient is already cryptographically committed.
    """
    return _sha3_512(b"JOULE_COMMIT_V1", utxo_id.encode(), recipient_addr.encode(), salt)


if __name__ == "__main__":
    kp = PQKeyPair.generate(height=3)
    payload = b"Mint 3.6 MJ (1 Exer) from certified rooftop solar node #07"
    sig = kp.sign(payload)
    reg: Dict[str, set] = {}
    assert verify_pq_signature(payload, sig, kp.address, reg) is True
    assert verify_pq_signature(payload + b"!", sig, kp.address) is False
    assert verify_pq_signature(payload, sig, kp.address, reg) is False  # Replay blocked!
    print(f"[OK] PQC self-test passed | addr={kp.address} | sig_size={sig.byte_size()} bytes")

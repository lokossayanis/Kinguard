"""Crypto wallet extraction: BTC (base58 + bech32/bech32m), EVM (EIP-55), TRON (USDT-TRC20).

Canonical value: ``<chain>:<address>`` with the address in its case-insensitive form when
the chain allows it (bech32 and EVM are lowercased, base58 is case-sensitive).
"""

from __future__ import annotations

import hashlib
import re

from Crypto.Hash import keccak

from app.entities.models import Entity, EntityKind, Tag

_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_B58_INDEX = {c: i for i, c in enumerate(_B58_ALPHABET)}
_BECH32_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def b58check_decode(address: str) -> bytes | None:
    """Payload (version byte included) if the base58check checksum is valid."""
    n = 0
    for c in address:
        if c not in _B58_INDEX:
            return None
        n = n * 58 + _B58_INDEX[c]
    pad = len(address) - len(address.lstrip("1"))
    raw = b"\x00" * pad + (n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b"")
    if len(raw) < 5:
        return None
    payload, checksum = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4] != checksum:
        return None
    return payload


def _bech32_polymod(values: list[int]) -> int:
    gen = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    chk = 1
    for v in values:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def bech32_valid(address: str) -> bool:
    if address.lower() != address and address.upper() != address:
        return False  # mixed case is invalid in bech32
    address = address.lower()
    hrp, sep, data = address.rpartition("1")
    if not sep or hrp != "bc" or len(data) < 6 or any(c not in _BECH32_CHARSET for c in data):
        return False
    values = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    values += [_BECH32_CHARSET.index(c) for c in data]
    witness_version = _BECH32_CHARSET.index(data[0])
    const = 1 if witness_version == 0 else 0x2BC830A3  # bech32 for v0, bech32m for v1+
    return _bech32_polymod(values) == const


def eip55_checksum(address_hex: str) -> str:
    """EIP-55 mixed-case form of a 40-hex-char address (without 0x)."""
    lower = address_hex.lower()
    digest = keccak.new(digest_bits=256, data=lower.encode()).hexdigest()
    return "".join(c.upper() if int(digest[i], 16) >= 8 else c for i, c in enumerate(lower))


# --- detection -------------------------------------------------------------------------

_BTC_B58 = re.compile(r"(?<![\w])[13][1-9A-HJ-NP-Za-km-z]{25,34}(?![\w])")
_BTC_BECH32 = re.compile(r"(?<![\w])(?:bc1|BC1)[02-9ac-hj-np-zAC-HJ-NP-Z]{6,87}(?![\w])")
_TRON = re.compile(r"(?<![\w])T[1-9A-HJ-NP-Za-km-z]{33}(?![\w])")
# EVM addresses are sometimes split with spaces or dashes to dodge filters.
_EVM = re.compile(r"(?<![\w])0x[0-9a-fA-F]{2,}(?:[ \-][0-9a-fA-F]{2,})*")


def _evm_candidates(text: str) -> list[tuple[str, str, tuple[int, int]]]:
    out = []
    for m in _EVM.finditer(text):
        pieces = re.split(r"[ \-]", m.group(0)[2:])
        hex_part, consumed = "", 2
        for i, piece in enumerate(pieces):
            if len(hex_part) + len(piece) > 40:
                break
            hex_part += piece
            consumed += len(piece) + (1 if i else 0)
            if len(hex_part) == 40:
                break
        if len(hex_part) != 40:
            continue
        end = m.start() + consumed
        if end < len(text) and re.match(r"\w", text[end]):
            continue  # 0x followed by more than 40 hex chars: not an address
        out.append((text[m.start() : end], hex_part, (m.start(), end)))
    return out


def find_wallets(text: str) -> list[tuple[Entity, tuple[int, int]]]:
    found: list[tuple[Entity, tuple[int, int]]] = []

    for m in _BTC_B58.finditer(text):
        payload = b58check_decode(m.group(0))
        if payload is not None and len(payload) == 21 and payload[0] in (0x00, 0x05):
            entity = Entity(
                EntityKind.WALLET, f"btc:{m.group(0)}", m.group(0), frozenset({Tag.BTC})
            )
            found.append((entity, m.span()))

    for m in _BTC_BECH32.finditer(text):
        if bech32_valid(m.group(0)):
            value = f"btc:{m.group(0).lower()}"
            found.append(
                (Entity(EntityKind.WALLET, value, m.group(0), frozenset({Tag.BTC})), m.span())
            )

    for m in _TRON.finditer(text):
        payload = b58check_decode(m.group(0))
        if payload is not None and len(payload) == 21 and payload[0] == 0x41:
            entity = Entity(
                EntityKind.WALLET, f"tron:{m.group(0)}", m.group(0), frozenset({Tag.TRON})
            )
            found.append((entity, m.span()))

    for raw, hex_part, span in _evm_candidates(text):
        tags = {Tag.EVM}
        is_mixed = hex_part.lower() != hex_part and hex_part.upper() != hex_part
        if is_mixed and eip55_checksum(hex_part) != hex_part:
            tags.add(Tag.BAD_CHECKSUM)  # typo or tampered address: keep it, flag it
        if raw != f"0x{hex_part}":
            tags.add(Tag.OBFUSCATED)
        details = {"checksummed": f"0x{eip55_checksum(hex_part)}"}
        entity = Entity(
            EntityKind.WALLET, f"evm:0x{hex_part.lower()}", raw, frozenset(tags), details
        )
        found.append((entity, span))

    return found

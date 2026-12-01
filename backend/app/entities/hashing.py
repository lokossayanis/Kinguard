"""Salted hashes of normalized entities. Only these hashes are stored."""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Iterable

from app.entities.models import Entity, EntityKind, HashedEntity

MIN_SECRET_BYTES = 32


def entity_hash(kind: EntityKind | str, value: str, secret: bytes) -> str:
    """HMAC-SHA256 of ``kind`` + normalized ``value``.

    The kind is part of the input so a phone and a sender id that happen to share
    the same string never collide.
    """
    if len(secret) < MIN_SECRET_BYTES:
        raise ValueError(f"entity hash secret must be at least {MIN_SECRET_BYTES} bytes")
    message = f"{kind}\x1f{value}".encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def hash_entities(entities: Iterable[Entity], secret: bytes) -> dict[Entity, str]:
    return {e: entity_hash(e.kind, e.value, secret) for e in entities}


def to_hashed(entities: Iterable[Entity], secret: bytes) -> list[HashedEntity]:
    return [HashedEntity(e.kind, entity_hash(e.kind, e.value, secret), e.tags) for e in entities]

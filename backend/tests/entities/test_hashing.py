import pytest

from app.entities.hashing import entity_hash

SECRET = b"k" * 32


def test_deterministic_and_keyed():
    assert entity_hash("phone", "+2290197000001", SECRET) == entity_hash(
        "phone", "+2290197000001", SECRET
    )
    assert entity_hash("phone", "+2290197000001", SECRET) != entity_hash(
        "phone", "+2290197000001", b"z" * 32
    )


def test_kind_is_part_of_the_hash():
    assert entity_hash("phone", "x", SECRET) != entity_hash("sender", "x", SECRET)


def test_short_secret_is_refused():
    with pytest.raises(ValueError):
        entity_hash("phone", "x", b"short")

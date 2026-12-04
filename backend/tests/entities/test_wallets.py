from app.entities.models import Tag
from app.entities.wallets import bech32_valid, eip55_checksum, find_wallets

EVM = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"  # EIP-55 test vector
TRON = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
BTC_LEGACY = "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"
BTC_BECH32 = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"


def values(text):
    return [e.value for e, _ in find_wallets(text)]


def test_eip55():
    assert "0x" + eip55_checksum(EVM[2:]) == EVM


def test_evm_written_two_ways_same_value():
    assert values(EVM) == values(EVM.lower()) == values(EVM.upper().replace("0X", "0x"))


def test_evm_split_with_spaces_or_dashes():
    split = f"{EVM[:12]} {EVM[12:26]}-{EVM[26:]}"
    hits = find_wallets(f"envoie sur {split} merci")
    assert [e.value for e, _ in hits] == [f"evm:{EVM.lower()}"]
    assert Tag.OBFUSCATED in hits[0][0].tags


def test_evm_bad_checksum_is_flagged():
    tampered = EVM[:-1] + "D"  # last char case flipped
    hits = find_wallets(tampered)
    assert Tag.BAD_CHECKSUM in hits[0][0].tags


def test_evm_too_long_is_ignored():
    assert values(EVM + "ab") == []


def test_tron():
    assert values(f"USDT TRC20: {TRON}") == [f"tron:{TRON}"]
    assert values(TRON[:-1] + "u") == []  # checksum fails


def test_btc():
    assert values(BTC_LEGACY) == [f"btc:{BTC_LEGACY}"]
    assert values(BTC_LEGACY[:-1] + "b") == []
    assert values(BTC_BECH32) == values(BTC_BECH32.upper()) == [f"btc:{BTC_BECH32}"]
    assert not bech32_valid(BTC_BECH32[:-1] + "x")
    assert not bech32_valid("bc1qAr0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq")  # mixed case

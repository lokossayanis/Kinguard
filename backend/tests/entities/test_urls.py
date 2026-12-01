import pytest

from app.entities.models import Tag
from app.entities.urls import find_urls, normalize_url, refang, registrable_domain


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://Promo-Likes.TEST/join", "promo-likes.test/join"),
        ("http://promo-likes.test/join", "promo-likes.test/join"),
        ("promo-likes.test/join", "promo-likes.test/join"),
        ("https://promo-likes.test", "promo-likes.test/"),
        ("https://promo-likes.test:443/a#frag", "promo-likes.test/a"),
        ("http://promo-likes.test:8080/a", "promo-likes.test:8080/a"),
        ("https://x.test/a?utm_source=sms&fbclid=abc&b=2&a=1", "x.test/a?a=1&b=2"),
    ],
)
def test_normalize_url(raw, expected):
    assert normalize_url(raw)[0] == expected


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("pay.momo-bonus.co.uk", "momo-bonus.co.uk"),
        ("a.b.gains.test", "gains.test"),
        (
            "scam-page.github.io",
            "scam-page.github.io",
        ),  # private suffix: not linked to all of github.io
        ("www.example.com", "example.com"),
        ("192.0.2.1", "192.0.2.1"),
    ],
)
def test_registrable_domain(host, expected):
    assert registrable_domain(host) == expected


@pytest.mark.parametrize(
    "obfuscated",
    [
        "hxxps://gains-rapides[.]test/promo",
        "https[:]//gains-rapides[.]test/promo",
        "gains-rapides(dot)test/promo",
        "gains-rapides[point]test/promo",
        "gains-rapides .test/promo",
        "gains-rapides . test/promo",
    ],
)
def test_refang_variants_give_the_same_url(obfuscated):
    hits = find_urls(refang(obfuscated), original=obfuscated)
    url = next(e for e, _ in hits if e.kind == "url")
    assert url.value == "gains-rapides.test/promo"
    assert Tag.OBFUSCATED in url.tags


def test_sentence_end_is_not_a_domain():
    text = "C'est fini. Moi aussi je pars. Merci.Bonne nuit"
    assert find_urls(refang(text), original=text) == []


def test_email_is_not_a_url():
    assert find_urls("ecris a support@gains.test") == []


def test_trailing_punctuation_and_parentheses():
    hits = find_urls("Va sur (https://gains.test/a), vite!")
    assert hits[0][0].value == "gains.test/a"


def test_punycode_host():
    canonical, domain, tags, details = normalize_url("https://mtn-mоmo.test/login")  # Cyrillic 'о'
    assert canonical.startswith("xn--")
    assert Tag.IDN in tags
    assert details["host_unicode"] == "mtn-mоmo.test"


def test_userinfo_trick_uses_the_real_host():
    canonical, domain, tags, _ = normalize_url("http://banque.test@evil.test/login")
    assert domain == "evil.test"
    assert Tag.USERINFO in tags
    assert "banque" not in canonical


def test_shortener_and_messaging_tags():
    assert Tag.SHORTENER in normalize_url("https://bit.ly/abc")[2]
    assert Tag.MESSAGING_INVITE in normalize_url("https://t.me/coach_gains")[2]
    assert Tag.MESSAGING_INVITE in normalize_url("chat.whatsapp.com/AbCdEf")[2]

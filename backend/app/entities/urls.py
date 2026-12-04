"""URL and domain extraction.

Canonical URL value: ``host[:port]/path[?query]`` without the scheme, so the same link
written ``https://x.test/a``, ``http://x.test/a`` or ``x.test/a`` links to the same case.
The domain entity is the registrable domain (eTLD+1, Public Suffix List).
"""

from __future__ import annotations

import ipaddress
import re
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit

import idna
import tldextract

from app.entities.models import Entity, EntityKind, Tag

# Reserved TLDs (RFC 2606 / 6761). Our scenarios use .test and .example.
RESERVED_TLDS = frozenset({"test", "example", "invalid", "localhost", "local"})

SHORTENERS = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "cutt.ly",
        "t.co",
        "is.gd",
        "shorturl.at",
        "rb.gy",
        "tiny.cc",
        "ow.ly",
        "goo.gl",
        "rebrand.ly",
        "s.id",
        "v.gd",
        "lnkd.in",
    }
)
MESSAGING_HOSTS = frozenset(
    {"wa.me", "t.me", "chat.whatsapp.com", "telegram.me", "api.whatsapp.com"}
)

TRACKING_PARAMS = frozenset(
    {
        "fbclid",
        "gclid",
        "dclid",
        "gbraid",
        "wbraid",
        "msclkid",
        "igshid",
        "yclid",
        "mc_cid",
        "mc_eid",
        "_hsenc",
        "_hsmi",
        "si",
        "ref_src",
        "ttclid",
        "twclid",
    }
)

# --- refanging -------------------------------------------------------------------------

_DOT_TOKENS = re.compile(r"\s*[\[\(\{<]\s*(?:\.|dot|point)\s*[\]\)\}>]\s*", re.IGNORECASE)
_COLON_TOKENS = re.compile(r"\[\s*:\s*\]")
_HXXP = re.compile(r"\bh(?:xx|\*\*|tt)p(s?)(?=\s*(?:\[:\]|:)//)", re.IGNORECASE)
# "bonus .test" or "bonus . com": a space before the dot never happens in normal prose.
_SPACE_BEFORE_DOT = re.compile(r"(?<=[\w-])\s+\.\s*(?=([a-z]{2,24})\b)", re.IGNORECASE)
# "bonus. com" also looks like the end of a sentence, so only accept frequent scam TLDs,
# written in lowercase and not followed by another word.
_SPACE_AFTER_DOT = re.compile(r"(?<=[\w-])\.\s+(?=([a-z]{2,24})(?:/|\s*$|\s+[^a-zA-Z]))")
_SPACED_TLDS = frozenset(
    {
        "com",
        "net",
        "org",
        "info",
        "xyz",
        "top",
        "online",
        "site",
        "shop",
        "vip",
        "bj",
        "ci",
        "sn",
        "tg",
        "ng",
        "gh",
        "ke",
        "cm",
        "test",
        "example",
    }
)


def refang(text: str) -> str:
    """Undo common obfuscations: hxxp, [.], (dot), [point], spaces around a dot before a TLD."""
    text = _HXXP.sub(lambda m: f"http{m.group(1)}", text)
    text = _COLON_TOKENS.sub(":", text)
    text = _DOT_TOKENS.sub(".", text)
    text = _SPACE_BEFORE_DOT.sub(
        lambda m: "." if _is_suffix(m.group(1).lower()) else m.group(0), text
    )
    return _SPACE_AFTER_DOT.sub(lambda m: "." if m.group(1) in _SPACED_TLDS else m.group(0), text)


# --- detection -------------------------------------------------------------------------

_LABEL = r"[^\W_](?:[\w-]{0,61}[^\W_])?"
_URL = re.compile(
    rf"""
    (?<![@\w.-])
    (?:
        (?:https?://)[^\s<>"'`]+
      | (?:www\.)[^\s<>"'`]+
      | (?:{_LABEL}\.)+[^\W\d_]{{2,24}}(?::\d{{2,5}})?(?:/[^\s<>"'`]*)?
    )
    """,
    re.VERBOSE | re.IGNORECASE,
)
_TRAILING = ".,;:!?'\"»…"
_PAIRS = {")": "(", "]": "[", "}": "{"}


def _trim(candidate: str) -> str:
    while candidate:
        last = candidate[-1]
        if (
            last in _TRAILING
            or last in _PAIRS
            and candidate.count(last) > candidate.count(_PAIRS[last])
        ):
            candidate = candidate[:-1]
        else:
            break
    return candidate


@lru_cache(maxsize=1)
def _extractor() -> tldextract.TLDExtract:
    # Offline: use the PSL snapshot bundled with tldextract, never fetch at runtime.
    # Private suffixes (github.io, ngrok...) are included so two scam pages on the same
    # free host do not get linked together.
    return tldextract.TLDExtract(
        suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True
    )


@lru_cache(maxsize=4096)
def _is_suffix(tld: str) -> bool:
    return tld in RESERVED_TLDS or _extractor()(f"x.{tld}").suffix == tld


def registrable_domain(host: str) -> str:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return host
    except ValueError:
        pass
    labels = host.split(".")
    if labels[-1] in RESERVED_TLDS:
        return ".".join(labels[-2:])
    ext = _extractor()(host)
    if not ext.suffix:
        return host
    return f"{ext.domain}.{ext.suffix}" if ext.domain else ext.suffix


def _to_ascii_host(host: str) -> str:
    host = host.lower().rstrip(".")
    try:
        return idna.encode(host, uts46=True).decode("ascii")
    except idna.IDNAError:
        return host


def _to_unicode_host(host: str) -> str:
    try:
        return idna.decode(host)
    except idna.IDNAError:
        return host


def normalize_url(raw: str) -> tuple[str, str, set[str], dict[str, str]] | None:
    """Return ``(canonical_url, registrable_domain, tags, details)`` or None if not a URL."""
    url = raw if re.match(r"(?i)https?://", raw) else f"http://{raw}"
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    if not parts.hostname:
        return None

    tags: set[str] = set()
    host = _to_ascii_host(parts.hostname)
    try:
        ipaddress.ip_address(host.strip("[]"))
        tags.add(Tag.IP_HOST)
    except ValueError:
        if not _is_suffix(host.rsplit(".", 1)[-1]):
            return None
    if "xn--" in host:
        tags.add(Tag.IDN)
    if parts.username is not None:
        tags.add(Tag.USERINFO)

    scheme = parts.scheme.lower()
    default_port = {"http": 80, "https": 443}.get(scheme)
    netloc = host if port in (None, default_port) else f"{host}:{port}"

    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS
    ]
    canonical = netloc + (parts.path or "/")
    if query:
        canonical += "?" + urlencode(sorted(query))

    domain = registrable_domain(host)
    if domain in SHORTENERS or host in SHORTENERS:
        tags.add(Tag.SHORTENER)
    if host in MESSAGING_HOSTS:
        tags.add(Tag.MESSAGING_INVITE)

    details = {"scheme": scheme, "host": host}
    if Tag.IDN in tags:
        details["host_unicode"] = _to_unicode_host(host)
    return canonical, domain, tags, details


def find_urls(text: str, original: str | None = None) -> list[tuple[Entity, tuple[int, int]]]:
    """Find URLs in already refanged ``text``.

    ``original`` is the text before refanging; a URL that does not appear verbatim in it
    was obfuscated.
    """
    found: list[tuple[Entity, tuple[int, int]]] = []
    for m in _URL.finditer(text):
        raw = _trim(m.group(0))
        normalized = normalize_url(raw)
        if normalized is None:
            continue
        canonical, domain, tags, details = normalized
        if original is not None and raw not in original:
            tags.add(Tag.OBFUSCATED)
        span = (m.start(), m.start() + len(raw))
        frozen = frozenset(tags)
        found.append((Entity(EntityKind.URL, canonical, raw, frozen, details), span))
        domain_tags = frozen & {
            Tag.OBFUSCATED,
            Tag.IDN,
            Tag.IP_HOST,
            Tag.SHORTENER,
            Tag.MESSAGING_INVITE,
        }
        found.append((Entity(EntityKind.DOMAIN, domain, raw, domain_tags), span))
    return found

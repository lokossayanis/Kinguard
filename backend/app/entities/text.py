"""Text cleaning shared by every extractor."""

from __future__ import annotations

import re
import unicodedata

_ZERO_WIDTH = re.compile("[​‌‍⁠﻿­]")


def clean(text: str) -> str:
    """NFKC (fullwidth digits, non-breaking spaces...) and drop zero-width characters."""
    return _ZERO_WIDTH.sub("", unicodedata.normalize("NFKC", text))


def fold(text: str) -> str:
    """Lowercase without accents, for keyword matching."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def mask(text: str, spans: list[tuple[int, int]]) -> str:
    """Replace spans with spaces, keeping offsets stable."""
    chars = list(text)
    for start, end in spans:
        chars[start:end] = " " * (end - start)
    return "".join(chars)

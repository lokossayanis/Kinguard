"""Phone numbers in E.164, for the relative who receives alerts."""

from __future__ import annotations

import re

import phonenumbers
from phonenumbers import PhoneNumberFormat


def parse_phone(raw: str, default_region: str) -> str | None:
    """The number in E.164, or None if it is not a valid number."""
    digits = re.sub(r"[^\d+]", "", raw)
    try:
        number = phonenumbers.parse(digits, default_region)
    except phonenumbers.NumberParseException:
        return None
    if phonenumbers.is_valid_number(number):
        return phonenumbers.format_number(number, PhoneNumberFormat.E164)
    # Benin moved to 10 digits on 30 Nov 2024 by prefixing "01"; old numbers still circulate.
    national = str(number.national_number)
    if number.country_code == 229 and len(national) == 8:
        migrated = phonenumbers.parse(f"+22901{national}")
        if phonenumbers.is_valid_number(migrated):
            return phonenumbers.format_number(migrated, PhoneNumberFormat.E164)
    return None

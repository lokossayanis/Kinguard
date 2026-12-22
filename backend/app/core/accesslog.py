"""Access log without personal data (#73).

uvicorn logs ``<client address> - "<method> <path with query> HTTP/1.1" <status>``. Two parts
must not reach the host's log storage: the sender's address, and the token of a shared link,
which opens an incident for 72 h to whoever reads it.
"""

from __future__ import annotations

import logging
import re

_SHARE_TOKEN = re.compile(r"(/share/)[^/?\s]+")


def redact(path: str) -> str:
    return _SHARE_TOKEN.sub(r"\1…", path)


class PrivateAccessLog(logging.Filter):
    """Rewrites uvicorn's access records: (address, method, path, http version, status)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            _, method, path, version, status = record.args
            record.args = ("-", method, redact(str(path)), version, status)
        return True


def install_private_access_log() -> None:
    logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, PrivateAccessLog) for f in logger.filters):
        logger.addFilter(PrivateAccessLog())

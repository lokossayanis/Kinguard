"""Send SMS (#75): one interface, a real gateway and a fake for tests and the demo replay.

The real one is SMS Gateway for Android (SMSGate) in Cloud mode: our backend calls
api.sms-gate.app, which relays to the Android phone holding the SIM (docs/sms-provider.md).
Another provider can be added later behind the same ``SmsSender`` interface.
"""

from __future__ import annotations

import base64
import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol

logger = logging.getLogger("kinguard.sms")

# An SMS is 160 GSM characters (70 with accents or emoji); longer ones are split and cost
# more, so alerts stay short. The gateway splits anything longer on its own.
MAX_TEXT = 459  # 3 segments


class SmsError(Exception):
    """The provider refused the message or could not be reached."""


class SmsSender(Protocol):
    name: str

    def send(self, to: str, text: str) -> str:
        """Queue an SMS to an E.164 number; returns the provider's message id."""
        ...


@dataclass
class SentSms:
    to: str
    text: str


@dataclass
class FakeSender:
    """Keeps messages in memory instead of sending them."""

    name: str = "fake"
    outbox: list[SentSms] = field(default_factory=list)

    def send(self, to: str, text: str) -> str:
        _check(to, text)
        self.outbox.append(SentSms(to, text))
        return f"fake-{len(self.outbox)}"


@dataclass
class SmsGateSender:
    base_url: str
    username: str
    password: str = field(repr=False)
    sim_number: int | None = None  # SIM slot of the dedicated SIM; None = phone default
    timeout_s: float = 10.0
    name: str = "smsgate"

    def send(self, to: str, text: str) -> str:
        _check(to, text)
        body: dict = {"textMessage": {"text": text}, "phoneNumbers": [to]}
        if self.sim_number is not None:
            body["simNumber"] = self.sim_number
        credentials = base64.b64encode(f"{self.username}:{self.password}".encode()).decode()
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/messages",
            data=json.dumps(body).encode(),
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": f"Basic {credentials}"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                status, raw = response.status, response.read()
        except urllib.error.HTTPError as exc:
            # The number and the text stay out of the logs: they are personal data.
            logger.warning("smsgate refused a message: HTTP %s", exc.code)
            raise SmsError(f"smsgate answered {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            logger.warning("smsgate unreachable: %s", exc)
            raise SmsError("smsgate unreachable") from exc
        if status not in (200, 201, 202):
            raise SmsError(f"smsgate answered {status}")
        try:
            return str(json.loads(raw)["id"])
        except (ValueError, KeyError, TypeError) as exc:
            raise SmsError("smsgate answered without a message id") from exc


def _check(to: str, text: str) -> None:
    if not to.startswith("+") or not to[1:].isdigit():
        raise ValueError("phone number must be E.164")
    if not text or len(text) > MAX_TEXT:
        raise ValueError(f"SMS text must be 1 to {MAX_TEXT} characters")

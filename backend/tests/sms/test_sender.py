"""Sending SMS: the fake keeps them, the SMSGate client speaks the gateway's API."""

from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.sms.sender import MAX_TEXT, FakeSender, SmsError, SmsGateSender
from app.state import open_sms
from tests.api.conftest import make_settings

TO = "+2290197000001"


def test_the_fake_keeps_what_it_sends():
    sms = FakeSender()
    assert sms.send(TO, "Alerte KinGuard") == "fake-1"
    assert [(m.to, m.text) for m in sms.outbox] == [(TO, "Alerte KinGuard")]


@pytest.mark.parametrize(
    ("to", "text"),
    [("0197000001", "hi"), ("+229 01 97", "hi"), (TO, ""), (TO, "x" * (MAX_TEXT + 1))],
)
def test_bad_numbers_and_texts_are_refused(to, text):
    with pytest.raises(ValueError):
        FakeSender().send(to, text)


class Gateway:
    """A local stand-in for api.sms-gate.app that records requests."""

    def __init__(self, status: int = 202, body: bytes = b'{"id": "msg-1", "state": "Pending"}'):
        self.requests: list[dict] = []
        gateway = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802 (http.server naming)
                length = int(self.headers["Content-Length"])
                gateway.requests.append(
                    {"path": self.path, "auth": self.headers["Authorization"],
                     "json": json.loads(self.rfile.read(length))}
                )  # fmt: skip
                self.send_response(status)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/3rdparty/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def gateway():
    gw = Gateway()
    yield gw
    gw.close()


def test_smsgate_posts_the_message_with_basic_auth(gateway):
    sms = SmsGateSender(gateway.url, "user", "pass", sim_number=2)
    assert sms.send(TO, "Alerte KinGuard") == "msg-1"
    [req] = gateway.requests
    assert req["path"] == "/3rdparty/v1/messages"
    assert req["auth"] == "Basic " + base64.b64encode(b"user:pass").decode()
    assert req["json"] == {
        "textMessage": {"text": "Alerte KinGuard"},
        "phoneNumbers": [TO],
        "simNumber": 2,
    }


def test_smsgate_errors_become_sms_errors():
    gw = Gateway(status=401, body=b'{"message": "unauthorized"}')
    try:
        with pytest.raises(SmsError):
            SmsGateSender(gw.url, "user", "wrong").send(TO, "hi")
    finally:
        gw.close()
    with pytest.raises(SmsError):
        SmsGateSender("http://127.0.0.1:9/3rdparty/v1", "u", "p", timeout_s=1).send(TO, "hi")


def test_the_password_is_not_in_the_repr():
    assert "s3cret" not in repr(SmsGateSender("https://x", "user", "s3cret"))


def test_settings_pick_the_sender():
    assert open_sms(make_settings()).name == "fake"
    sms = open_sms(make_settings(
        sms_provider="smsgate", smsgate_username="u", smsgate_password="p",
        smsgate_signing_key="k", smsgate_sim_number=2,
    ))  # fmt: skip
    assert isinstance(sms, SmsGateSender) and sms.sim_number == 2


def test_smsgate_without_credentials_does_not_start():
    with pytest.raises(ValueError, match="SMSGATE"):
        make_settings(sms_provider="smsgate", smsgate_username="u")

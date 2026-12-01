#!/usr/bin/env python3
"""Test-only stand-in for the KinGuard backend, implementing docs/api/android-api.md.

It lets the Android app be tested end to end before the real ingestion API (#36) exists,
and serves as a fallback for the Friday demo. It is NOT the backend: no database, no
analysis, everything is kept in memory and printed to the console.

Usage (Python 3.10+, standard library only):

    python3 android/tools/mock_backend.py                # listens on 0.0.0.0:8000
    python3 android/tools/mock_backend.py --port 8080

Pairing codes: a fresh 6-digit code is printed at start and after each pairing.
Emulator: server address http://10.0.2.2:8000. Real phone on the same Wi-Fi: http://<laptop IP>:8000.
"""

from __future__ import annotations

import argparse
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CHANNELS = {"whatsapp_notification", "telegram_notification", "messenger_notification", "sms", "manual_share"}
CODE_TTL_S = 600
MAX_TEXT = 4000

lock = threading.Lock()
codes: dict[str, float] = {}  # code -> expiry
devices: dict[str, dict] = {}  # token -> device
items: dict[tuple[str, str], dict] = {}  # (device_id, idempotency key) -> response


def new_code() -> str:
    code = f"{secrets.randbelow(1_000_000):06d}"
    codes[code] = time.time() + CODE_TTL_S
    print(f"\n  >>> Pairing code: {code}  (valid {CODE_TTL_S // 60} min, single use)\n", flush=True)
    return code


class Handler(BaseHTTPRequestHandler):
    server_version = "KinGuardMock/0.1"

    # --- helpers -------------------------------------------------------
    def _send(self, status: int, body: dict | None = None) -> None:
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _error(self, status: int, code: str, message: str) -> None:
        self._send(status, {"error": {"code": code, "message": message}})

    def _json(self) -> dict | None:
        length = int(self.headers.get("Content-Length") or 0)
        if length > 64_000:
            return None
        try:
            value = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return None
        return value if isinstance(value, dict) else None

    def _device(self) -> dict | None:
        auth = self.headers.get("Authorization", "")
        token = auth.removeprefix("Bearer ").strip() if auth.startswith("Bearer ") else ""
        with lock:
            return devices.get(token)

    def log_message(self, fmt: str, *args) -> None:  # quieter default logging
        print(f"{self.address_string()} {fmt % args}", flush=True)

    # --- routes --------------------------------------------------------
    def do_GET(self) -> None:
        if self.path == "/health":
            return self._send(200, {"status": "ok", "mock": True})
        self._error(404, "not_found", self.path)

    def do_POST(self) -> None:
        if self.path == "/pair":
            return self._pair()
        if self.path == "/items":
            return self._item()
        self._error(404, "not_found", self.path)

    def do_PUT(self) -> None:
        if self.path != "/devices/me/settings":
            return self._error(404, "not_found", self.path)
        device = self._device()
        if device is None:
            return self._error(401, "unauthorized", "unknown device token")
        body = self._json()
        if body is None:
            return self._error(422, "invalid_payload", "JSON object expected")
        device["settings"] = body
        print(f"[settings] {device['device_id']}: {json.dumps(body, ensure_ascii=False)}", flush=True)
        self._send(200, {"ok": True})

    def do_DELETE(self) -> None:
        if self.path != "/devices/me":
            return self._error(404, "not_found", self.path)
        device = self._device()
        if device is None:
            return self._error(401, "unauthorized", "unknown device token")
        with lock:
            devices.pop(device["token"], None)
        print(f"[unpair] {device['device_id']}", flush=True)
        self._send(204)

    def _pair(self) -> None:
        body = self._json() or {}
        code = str(body.get("code", ""))
        with lock:
            expiry = codes.pop(code, None)
            if expiry is None or expiry < time.time():
                return self._error(400, "invalid_code", "unknown, expired or used code")
            device_id = "dev_" + secrets.token_hex(4)
            token = "kgd_" + secrets.token_urlsafe(32)
            devices[token] = {"device_id": device_id, "token": token, "device": body.get("device"), "settings": None}
            new_code()
        print(f"[pair] {device_id}: {json.dumps(body.get('device'), ensure_ascii=False)}", flush=True)
        self._send(201, {"device_id": device_id, "device_token": token, "account_name": "Test account"})

    def _item(self) -> None:
        device = self._device()
        if device is None:
            return self._error(401, "unauthorized", "unknown device token")
        key = self.headers.get("Idempotency-Key", "")
        body = self._json()
        if body is None or not key:
            return self._error(422, "invalid_payload", "JSON object and Idempotency-Key expected")
        with lock:
            previous = items.get((device["device_id"], key))
        if previous is not None:
            return self._send(202, {**previous, "duplicate": True})
        if body.get("channel") not in CHANNELS or not isinstance(body.get("text"), str) or not body["text"].strip():
            return self._error(422, "invalid_payload", "channel or text missing")
        if len(body["text"]) > MAX_TEXT:
            return self._error(413, "too_long", "text over 4000 characters")
        response = {"item_id": "itm_" + secrets.token_hex(6), "duplicate": False}
        with lock:
            items[(device["device_id"], key)] = response
        sender = body.get("sender") or {}
        who = sender.get("name") or sender.get("number") or "?"
        group = (body.get("conversation") or {}).get("title")
        where = f"{body['channel']}" + (f" / {group}" if group else "")
        print(f"[item] {device['device_id']} {body.get('occurred_at')} {where} <{who}> {body['text']!r}", flush=True)
        self._send(202, response)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"KinGuard mock backend on http://{args.host}:{args.port} (test only, data kept in memory)", flush=True)
    with lock:
        new_code()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

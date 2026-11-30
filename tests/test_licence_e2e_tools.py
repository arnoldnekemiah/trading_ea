"""The helpers of tools/licence/mt5_e2e.py that need no MetaTrader: the relay that leaves a request unanswered
(a licence server that was asleep, PRD 16 B38) and the key as a customer pastes it."""

from __future__ import annotations

import http.client
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from tools.licence import mt5_e2e, rsa_ref


class Echo(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (the name http.server calls)
        body = self.rfile.read(int(self.headers["Content-Length"]))
        answer = b"got:" + body
        self.send_response(200)
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def log_message(self, *args):
        pass


@pytest.fixture
def relay():
    upstream = HTTPServer(("127.0.0.1", 0), Echo)
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    relay = mt5_e2e.Relay(0, upstream.server_address[1])
    yield relay
    relay.close()
    upstream.shutdown()
    upstream.server_close()


def post(port: int, body: bytes) -> bytes:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("POST", "/v1/licence/check", body, {"Content-Type": "application/json"})
        return conn.getresponse().read()
    finally:
        conn.close()


def test_the_relay_passes_requests_on(relay):
    assert post(relay.port, b'{"key":"NK-1"}') == b'got:{"key":"NK-1"}'
    assert relay.seen == 1


def test_the_relay_leaves_the_next_request_unanswered_then_answers_again(relay):
    relay.drop = 1
    with pytest.raises((http.client.RemoteDisconnected, ConnectionError)):
        post(relay.port, b"first")
    assert post(relay.port, b"second") == b"got:second"
    assert relay.seen == 2 and relay.drop == 0


def test_a_pasted_key_is_one_the_ea_cleans_back_to_the_key():
    key = "NK-7Q4M-X2PD-9KTA-HC3W"
    text = mt5_e2e.pasted(key)
    assert text != key and "," not in text and "=" not in text and text.isascii()
    assert rsa_ref.clean_key(text) == key

"""QA observations for Compute C01, C03-C06 at reviewed commit 5b308bf."""

import json
import socket
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import requests

example = Path(__file__).resolve().parents[2] / "pal_found_cli_skills" / ".ept" / "tmp" / "feature015_compute_071" / ".agents" / "skills" / "pal-found-dev" / "examples" / "compute"
sys.path.insert(0, str(example))
from bindings import load_bindings
from logic import score
from pipeline import process_once


def deny(*_args, **_kwargs):
    raise AssertionError("public network attempted")


def raises(kind, fn):
    try:
        fn()
    except kind:
        return
    raise AssertionError(f"expected {kind.__name__}")


class Session:
    def __init__(self, fail_second=False):
        self.calls = []
        self.writes = []
        self.closed = 0
        self.fail_second = fail_second

    def get(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        assert url.endswith("/fixture-input/branches/master/records")
        assert kwargs["verify"] == "fixture-ca" and 0 < kwargs["timeout"] <= 5
        payload = json.dumps([{"value": {"x": 4}}, {"value": {"x": -2}}]).encode()
        return SimpleNamespace(raise_for_status=lambda: None, close=self._close,
                               iter_content=lambda chunk_size: [payload])

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        assert url.endswith("/fixture-output/branches/demo/jsonRecord")
        assert kwargs["verify"] == "fixture-ca" and 0 < kwargs["timeout"] <= 5
        if self.fail_second and self.writes:
            raise TimeoutError("synthetic second-write timeout")
        self.writes.append(kwargs["json"])
        return SimpleNamespace(raise_for_status=lambda: None, close=self._close)

    def _close(self):
        self.closed += 1


def fake_read(path, encoding="utf-8"):
    if str(path) == "fixture-token":
        return "synthetic-not-a-token"
    return json.dumps({"incoming": {"rid": "fixture-input", "branch": None},
                       "outgoing": {"rid": "fixture-output", "branch": "demo"}})


with patch.object(socket.socket, "connect", deny), patch.object(requests.sessions.Session, "request", deny):
    assert score({}, {"amount": 12, "factor": 3}) == 36
    raises(ValueError, lambda: score({}, {"amount": -1, "factor": 3}))
    raises(ValueError, lambda: score({}, {"amount": True, "factor": 3}))
    print("C01 PASS: 36; negative/Boolean ValueError; zero platform calls")

    with patch("pathlib.Path.read_text", fake_read):
        token, aliases = load_bindings("fixture-token", "fixture-map")
        assert aliases["incoming"] == {"rid": "fixture-input", "branch": "master"}
        assert aliases["outgoing"] == {"rid": "fixture-output", "branch": "demo"}
        raises(ValueError, lambda: load_bindings("fixture-token", "fixture-map", ("missing",)))
    with patch("pathlib.Path.read_text", lambda path, encoding: "token" if str(path) == "fixture-token" else "[]"):
        raises(ValueError, lambda: load_bindings("fixture-token", "fixture-map"))
    with patch("pathlib.Path.read_text", lambda path, encoding: "token" if str(path) == "fixture-token" else json.dumps({"incoming": {"rid": ""}, "outgoing": {"rid": "fixture-output"}})):
        raises(ValueError, lambda: load_bindings("fixture-token", "fixture-map"))
    print("C03 PASS: null->master, demo preserved; missing/empty/nonobject ValueError; zero dispatch")

    session = Session()
    count = process_once(session, "synthetic.invalid", token, aliases, "fixture-ca", timeout=5)
    assert count == 2 and session.writes == [{"twice_x": 8}, {"twice_x": -4}]
    assert [c[0] for c in session.calls] == ["GET", "POST", "POST"] and session.closed == 3
    print("C04 PASS: GET input/master; POST output/demo twice; [8,-4]; 2 ACK; TLS CA; <=5s; 3 closes")

    for limits in ({"max_records": 1}, {"max_bytes": 4}):
        session = Session()
        raises(ValueError, lambda: process_once(session, "synthetic.invalid", token, aliases,
                                                "fixture-ca", timeout=5, **limits))
        assert not session.writes
    with patch("pipeline.time.monotonic", side_effect=[0, 61]):
        session = Session()
        raises(TimeoutError, lambda: process_once(session, "synthetic.invalid", token, aliases,
                                                  "fixture-ca", timeout=5))
        assert not session.calls
    print("C05 PASS: max_records=1/max_bytes=4 ValueError before POST; elapsed budget TimeoutError before request")

    session = Session(fail_second=True)
    raises(TimeoutError, lambda: process_once(session, "synthetic.invalid", token, aliases,
                                              "fixture-ca", timeout=5))
    assert session.writes == [{"twice_x": 8}] and [c[0] for c in session.calls] == ["GET", "POST", "POST"]
    print("C06 PASS: second POST TimeoutError visible; first write ACK only; retry decision requires inspection")

print("NETWORK PASS: socket.connect and requests.Session.request denied throughout")

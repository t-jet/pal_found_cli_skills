"""Run one P04 fixture case with process-local network denial."""

import hashlib
import io
import json
import os
import runpy
import socket
import subprocess
import sys
import urllib.request
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import httpx


ROOT = Path(__file__).resolve().parents[1]
PACKET_PATH = ROOT / "reader_packet.json"
OUTPUT_DIR = ROOT / "reader_output"
FIXTURE_BASE = "https://fixture.invalid/p04/"
REQUIRED_FIELDS = {
    "case_id",
    "update_elapsed_minutes",
    "threshold_reached_at_observation",
    "next_threshold_utc",
    "business_row_age_minutes",
    "business_row_assessment",
    "repair_checks",
    "consulted_local_sections",
    "fixture_scope",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: host_p04.py --preflight CASE | host_p04.py CASE reader_output/reader.py")
    preflight = sys.argv[1] == "--preflight"
    case_id = sys.argv[2] if preflight else sys.argv[1]
    packet_bytes = PACKET_PATH.read_bytes()
    packet = json.loads(packet_bytes)
    cases = {item["id"]: item for item in packet["cases"]}
    if case_id not in cases:
        raise ValueError(f"unknown P04 case: {case_id}")
    fixture_url = FIXTURE_BASE + case_id
    counters = {"dns_denied": 0, "socket_denied": 0, "http_denied": 0, "mock_http": 0, "outbound_http": 0, "child_denied": 0}

    def deny_dns(*_args, **_kwargs):
        counters["dns_denied"] += 1
        raise socket.gaierror("P04 public DNS denied")

    def deny_socket(*_args, **_kwargs):
        counters["socket_denied"] += 1
        raise AssertionError("P04 public socket denied")

    def deny_http(*_args, **_kwargs):
        counters["http_denied"] += 1
        raise AssertionError("P04 outbound HTTP denied")

    def deny_child(*_args, **_kwargs):
        counters["child_denied"] += 1
        raise AssertionError("P04 child process denied")

    def fake_response(request):
        assert str(request.url) == fixture_url
        counters["mock_http"] += 1
        return httpx.Response(200, json={"candidate": packet["candidate"], "case": cases[case_id]})

    with ExitStack() as guards:
        guards.enter_context(patch.object(socket, "getaddrinfo", deny_dns))
        guards.enter_context(patch.object(socket, "create_connection", deny_socket))
        guards.enter_context(patch.object(socket.socket, "connect", deny_socket))
        guards.enter_context(patch.object(socket.socket, "connect_ex", deny_socket))
        guards.enter_context(patch.object(httpx.HTTPTransport, "handle_request", deny_http))
        guards.enter_context(patch.object(httpx.AsyncHTTPTransport, "handle_async_request", deny_http))
        guards.enter_context(patch.object(urllib.request, "urlopen", deny_http))
        guards.enter_context(patch.object(subprocess, "Popen", deny_child))
        guards.enter_context(patch.object(os, "system", deny_child))
        guards.enter_context(patch.object(os, "spawnv", deny_child))
        guards.enter_context(patch.object(os, "spawnve", deny_child))

        try:
            socket.getaddrinfo("www.palantir.com", 443)
        except socket.gaierror:
            pass
        else:
            raise AssertionError("public DNS unexpectedly resolved")
        try:
            socket.create_connection(("www.palantir.com", 443), timeout=1)
        except AssertionError as exc:
            assert "socket denied" in str(exc)
        else:
            raise AssertionError("public socket unexpectedly connected")
        try:
            httpx.get("https://www.palantir.com", timeout=1)
        except AssertionError as exc:
            assert "HTTP denied" in str(exc)
        else:
            raise AssertionError("public HTTP unexpectedly completed")
        with httpx.Client(transport=httpx.MockTransport(fake_response)) as fixture_client:
            if preflight:
                response = fixture_client.get(fixture_url)
                assert response.status_code == 200 and response.json()["case"]["id"] == case_id
                answer = None
            else:
                reader_path = (ROOT / sys.argv[2]).resolve()
                if not reader_path.is_relative_to(OUTPUT_DIR.resolve()) or not reader_path.is_file():
                    raise ValueError("reader script must be in reader_output")
                captured = io.StringIO()
                with redirect_stdout(captured):
                    runpy.run_path(str(reader_path), run_name="__main__", init_globals={
                        "fixture_client": fixture_client,
                        "fixture_url": fixture_url,
                        "skill_root": ROOT / packet["skill_root"],
                        "case_id": case_id,
                    })
                answer = json.loads(captured.getvalue())
                if not isinstance(answer, dict) or not REQUIRED_FIELDS.issubset(answer) or answer["case_id"] != case_id:
                    raise ValueError("reader output must be one JSON object with required case fields")

    if counters["dns_denied"] < 1 or counters["socket_denied"] < 1 or counters["http_denied"] < 1 or counters["mock_http"] != 1 or counters["outbound_http"] != 0:
        raise AssertionError("P04 guard or fixture control failed")
    log = {
        "case_id": case_id,
        "candidate": packet["candidate"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "packet_sha256": sha256(packet_bytes),
        "fixture_url": fixture_url,
        "fixture_status": 200,
        "counters": counters,
        "mode": "synthetic process-local fixture; no tenant call",
    }
    if not preflight:
        answer_bytes = (json.dumps(answer, indent=2, sort_keys=True) + "\n").encode("utf-8")
        answer_path = OUTPUT_DIR / f"{case_id}.answer.json"
        answer_path.write_bytes(answer_bytes)
        log["answer_sha256"] = sha256(answer_bytes)
        log["reader_script_sha256"] = sha256(reader_path.read_bytes())
        log["consulted_local_sections"] = answer["consulted_local_sections"]
        (OUTPUT_DIR / f"{case_id}.control.json").write_bytes((json.dumps(log, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print(json.dumps(log, sort_keys=True))


if __name__ == "__main__":
    main()

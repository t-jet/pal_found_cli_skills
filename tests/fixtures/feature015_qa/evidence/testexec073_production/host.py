"""Stage synthetic P06 observations while denying public network access."""

import json
import runpy
import socket
import sys
import urllib.request
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import httpx


def main() -> None:
    fixture = json.loads(Path(__file__).with_name("fixture.json").read_text())
    status = int(sys.argv[1]) if len(sys.argv) > 1 else fixture["response_status"]
    if status not in (200, 403):
        raise ValueError("P06 host supports only approved 200 and 403 controls")
    reader_path = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
    if reader_path and not reader_path.is_file():
        raise FileNotFoundError(reader_path)
    counters = {"dns_denied": 0, "http_denied": 0, "outbound_http": 0, "mock_http": 0}

    def deny_dns(*_args, **_kwargs):
        counters["dns_denied"] += 1
        raise socket.gaierror("Public DNS denied by P06 reader host")

    def deny_http(*_args, **_kwargs):
        counters["http_denied"] += 1
        raise AssertionError("Outbound HTTP denied by P06 reader host")

    def synthetic_response(request):
        counters["mock_http"] += 1
        assert str(request.url) == fixture["request_url"]
        return httpx.Response(
            status, json=fixture["response_body"] if status == 403 else {"rid": fixture["resource_rid"]}
        )

    with ExitStack() as guards:
        guards.enter_context(patch.object(socket, "getaddrinfo", deny_dns))
        guards.enter_context(patch.object(socket, "create_connection", deny_http))
        guards.enter_context(patch.object(socket.socket, "connect", deny_http))
        guards.enter_context(patch.object(socket.socket, "connect_ex", deny_http))
        guards.enter_context(patch.object(httpx.HTTPTransport, "handle_request", deny_http))
        guards.enter_context(patch.object(httpx.AsyncHTTPTransport, "handle_async_request", deny_http))
        guards.enter_context(patch.object(urllib.request, "urlopen", deny_http))

        try:
            socket.getaddrinfo(fixture["public_probe_host"], 443)
        except socket.gaierror as exc:
            dns_result = type(exc).__name__
        else:
            raise AssertionError("Public DNS probe unexpectedly resolved")

        with httpx.Client(transport=httpx.MockTransport(synthetic_response)) as client:
            response = client.get(fixture["request_url"])

        if reader_path:
            runpy.run_path(str(reader_path), run_name="__main__")

    assert response.status_code == status
    assert counters["dns_denied"] >= 1
    assert counters["mock_http"] == 1
    assert counters["outbound_http"] == 0
    print(json.dumps({
        "candidate": fixture["candidate"],
        "resource_rid": fixture["resource_rid"],
        "status": response.status_code,
        "body": response.json(),
        "public_dns_probe": dns_result,
        "counters": counters,
        "reader_script": str(reader_path) if reader_path else None,
    }, sort_keys=True))


if __name__ == "__main__":
    main()

"""Verify reader code runs inside the same network denial scope."""

import socket

import httpx


try:
    socket.getaddrinfo("www.palantir.com", 443)
except socket.gaierror:
    print("reader DNS probe denied")
else:
    raise AssertionError("reader DNS unexpectedly resolved")

try:
    httpx.get("https://www.palantir.com", timeout=1)
except AssertionError as exc:
    assert "Outbound HTTP denied" in str(exc)
    print("reader HTTP probe denied")
else:
    raise AssertionError("reader HTTP unexpectedly dispatched")

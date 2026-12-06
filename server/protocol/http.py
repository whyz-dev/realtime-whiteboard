"""Minimal HTTP/1.1: read one request, send one response, close."""

from typing import NamedTuple

MAX_LINE = 4096
MAX_HEADERS = 64


class Request(NamedTuple):
    method: str
    path: str
    version: str
    headers: dict  # Header names are lower-cased.


def read_request(stream):
    """Parse a request line and headers. Raises ValueError on malformed input."""
    method, path, version = stream.readline(MAX_LINE).decode("ascii").split()
    headers = {}
    for _ in range(MAX_HEADERS):
        line = stream.readline(MAX_LINE)
        if line == b"\r\n":
            return Request(method, path, version, headers)
        if not line.endswith(b"\r\n"):
            break
        name, value = line.decode("ascii").split(":", 1)
        headers[name.lower()] = value.strip()
    raise ValueError("Incomplete or oversized HTTP headers")


def send_response(conn, status, body=b"", content_type="text/html; charset=utf-8"):
    header = (
        f"HTTP/1.1 {status}\r\nContent-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    )
    conn.sendall(header.encode("ascii") + body)

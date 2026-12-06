"""Loopback-only collaborative whiteboard starter (Python standard library)."""

# Team: TODO add names. Planned split: server/networking and browser/canvas.
import argparse
import base64
import hashlib
import json
import re
import socket
import struct
from contextlib import suppress
from pathlib import Path
from threading import Lock, Thread

DEFAULT_PORT = 8080
WS_GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_MESSAGE = 4096
CLIENT_DIR = Path(__file__).resolve().parents[1] / "client"
# Only these fixed paths are served, so no request can reach other files.
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}

clients = set()
# Serialize broadcasts and control replies so frames cannot interleave on a socket.
clients_lock = Lock()


def read_request(stream):
    method, path, version = stream.readline(4096).decode("ascii").split()
    headers = {}
    for _ in range(64):
        line = stream.readline(4096)
        if line == b"\r\n":
            return method, path, version, headers
        if not line.endswith(b"\r\n"):
            break
        name, value = line.decode("ascii").split(":", 1)
        headers[name.lower()] = value.strip()
    raise ValueError("Incomplete or oversized HTTP headers")


def http_reply(conn, status, body=b"", content_type="text/html; charset=utf-8"):
    header = (
        f"HTTP/1.1 {status}\r\nContent-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    )
    conn.sendall(header.encode("ascii") + body)


def upgrade(conn, headers):
    key = headers.get("sec-websocket-key", "").encode("ascii")
    connection_tokens = headers.get("connection", "").lower().split(",")
    if (
        headers.get("upgrade", "").lower() != "websocket"
        or "upgrade" not in {token.strip() for token in connection_tokens}
        or headers.get("sec-websocket-version") != "13"
        or len(base64.b64decode(key, validate=True)) != 16
    ):
        raise ValueError("Invalid WebSocket handshake")
    # RFC 6455: hash the encoded client key followed by the fixed GUID.
    accept = base64.b64encode(hashlib.sha1(key + WS_GUID).digest())
    conn.sendall(
        b"HTTP/1.1 101 Switching Protocols\r\n"
        b"Upgrade: websocket\r\nConnection: Upgrade\r\n"
        b"Sec-WebSocket-Accept: " + accept + b"\r\n\r\n"
    )


def read_exact(stream, size):
    # TCP is a byte stream, not a sequence of WebSocket frames.
    data = stream.read(size)
    if len(data) != size:
        raise EOFError
    return data


def receive_frame(stream):
    first, second = read_exact(stream, 2)
    opcode = first & 0x0f
    if (first & 0xf0) != 0x80 or not (second & 0x80):
        raise ValueError("Expected a final, masked frame with no extensions")
    if opcode not in (1, 8, 9, 10):
        raise ValueError("Only text and control frames are supported")
    size = second & 0x7f
    if opcode >= 8 and size > 125:
        raise ValueError("Control frame is too large")
    if size == 127:
        raise ValueError("64-bit frame lengths are outside the starter's limit")
    if size == 126:
        size = struct.unpack("!H", read_exact(stream, 2))[0]
        if size < 126:
            raise ValueError("Non-minimal frame length")
    if size > MAX_MESSAGE:
        raise ValueError("Frame is too large")
    mask = read_exact(stream, 4)
    payload = read_exact(stream, size)
    return opcode, bytes(value ^ mask[i % 4] for i, value in enumerate(payload))


def make_frame(opcode, payload):
    # Servers send unmasked frames. Our messages are small enough for 16-bit lengths.
    size = len(payload)
    length = bytes([size]) if size < 126 else b"\x7e" + struct.pack("!H", size)
    return bytes([0x80 | opcode]) + length + payload


def parse_draw(payload):
    try:
        event = json.loads(payload)
    except (ValueError, RecursionError):
        return None
    if not isinstance(event, dict) or event.get("type") != "draw":
        return None
    fields = {"x1": 1280, "x2": 1280, "y1": 720, "y2": 720, "width": 33}
    draw = {"type": "draw"}
    for field, limit in fields.items():
        value = event.get(field)
        if type(value) is not int or not (0 <= value < limit):
            return None
        draw[field] = value
    color = event.get("color")
    if (
        draw["width"] == 0
        or not isinstance(color, str)
        or not re.fullmatch(r"#[0-9a-fA-F]{6}", color)
    ):
        return None
    draw["color"] = color
    return draw


def broadcast(event):
    frame = make_frame(1, json.dumps(event, separators=(",", ":")).encode("utf-8"))
    with clients_lock:
        for peer in tuple(clients):
            try:
                peer.sendall(frame)  # Echo to the sender as well.
            except OSError:
                clients.discard(peer)
                with suppress(OSError):
                    peer.shutdown(socket.SHUT_RDWR)


def serve_whiteboard(conn, stream):
    with clients_lock:
        clients.add(conn)
    try:
        while True:
            opcode, payload = receive_frame(stream)
            if opcode == 8:  # Close handshake: stop receiving broadcasts before replying.
                with clients_lock:
                    clients.discard(conn)
                    conn.sendall(make_frame(8, payload))
                return
            if opcode == 9:
                with clients_lock:
                    conn.sendall(make_frame(10, payload))
            if opcode == 1:
                event = parse_draw(payload.decode("utf-8"))
                if event is not None:
                    broadcast(event)
    except (EOFError, OSError):
        pass
    except ValueError:
        with clients_lock:
            clients.discard(conn)
            with suppress(OSError):
                conn.sendall(make_frame(8, struct.pack("!H", 1002)))
    finally:
        with clients_lock:
            clients.discard(conn)


def handle_connection(conn, port):
    # Reuse one buffered reader so bytes read ahead during HTTP aren't lost on upgrade.
    with conn, conn.makefile("rb") as stream, suppress(OSError):
        conn.settimeout(5)
        try:
            method, path, version, headers = read_request(stream)
            host = headers.get("host", "")
            local_hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
            if method != "GET" or version != "HTTP/1.1" or host not in local_hosts:
                raise ValueError("Expected a local HTTP/1.1 GET")
            if path in STATIC_FILES:
                name, content_type = STATIC_FILES[path]
                body = (CLIENT_DIR / name).read_bytes()
                http_reply(conn, "200 OK", body, content_type)
                return
            if path != "/ws":
                http_reply(conn, "404 Not Found")
                return
            if "origin" in headers and headers["origin"] != f"http://{host}":
                http_reply(conn, "403 Forbidden")
                return
            upgrade(conn, headers)
        except ValueError:
            http_reply(conn, "400 Bad Request")
            return
        conn.settimeout(None)
        serve_whiteboard(conn, stream)


def main():
    parser = argparse.ArgumentParser(description="Run the local whiteboard server.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    port = parser.parse_args().port
    if not 1 <= port <= 65535:
        parser.error("--port must be between 1 and 65535")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        try:
            listener.bind(("127.0.0.1", port))
            listener.listen()
        except OSError as error:
            parser.exit(1, f"Cannot listen on port {port}: {error}. Try --port 8765.\n")
        listener.settimeout(0.5)  # Let Ctrl+C interrupt the accept loop on Windows.
        print(f"Whiteboard: http://localhost:{port}", flush=True)
        try:
            while True:
                try:
                    conn, _ = listener.accept()
                except socket.timeout:
                    continue
                Thread(target=handle_connection, args=(conn, port), daemon=True).start()
        except KeyboardInterrupt:
            print("\nStopped whiteboard server.")


if __name__ == "__main__":
    main()

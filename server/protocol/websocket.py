"""Server side of RFC 6455 WebSocket: handshake, framing and control frames.

Supports unfragmented text frames plus close/ping/pong, up to MAX_MESSAGE bytes.
"""

import base64
import hashlib
import socket
import struct
from contextlib import suppress
from threading import Lock

GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_MESSAGE = 4096

OP_TEXT = 0x1
OP_CLOSE = 0x8
OP_PING = 0x9
OP_PONG = 0xA

CLOSE_PROTOCOL_ERROR = 1002


def accept_handshake(conn, headers):
    """Validate an upgrade request and send 101. Raises ValueError if invalid."""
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
    accept = base64.b64encode(hashlib.sha1(key + GUID).digest())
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


def read_frame(stream):
    """Read one client frame and return (opcode, unmasked payload)."""
    header = read_exact(stream, 2)
    first, second = header
    opcode = first & 0x0F
    if (first & 0xF0) != 0x80 or not (second & 0x80):
        raise ValueError("Expected a final, masked frame with no extensions")
    if opcode not in (OP_TEXT, OP_CLOSE, OP_PING, OP_PONG):
        raise ValueError("Only text and control frames are supported")
    size = second & 0x7F
    if opcode >= OP_CLOSE and size > 125:
        raise ValueError("Control frame is too large")
    if size == 127:
        raise ValueError("64-bit frame lengths are outside the server's limit")
    if size == 126:
        extended_length = read_exact(stream, 2)
        header += extended_length
        size = struct.unpack("!H", extended_length)[0]
        if size < 126:
            raise ValueError("Non-minimal frame length")
    if size > MAX_MESSAGE:
        raise ValueError("Frame is too large")
    mask = read_exact(stream, 4)
    masked_payload = read_exact(stream, size)
    payload = bytes(value ^ mask[i % 4] for i, value in enumerate(masked_payload))
    _print_frame("read", header, payload, mask)
    return opcode, payload


def encode_frame(opcode, payload):
    # Servers send unmasked frames. Our messages are small enough for 16-bit lengths.
    size = len(payload)
    length = bytes([size]) if size < 126 else b"\x7e" + struct.pack("!H", size)
    header = bytes([0x80 | opcode]) + length
    _print_frame("encoded", header, payload)
    return header + payload


# just for debugging and demo
def _print_frame(direction, header, payload, mask=b""):
    first, second = header[:2]
    opcode = first & 0x0F
    names = {OP_TEXT: "text", OP_CLOSE: "close", OP_PING: "ping", OP_PONG: "pong"}
    flags = f"FIN={first >> 7}, RSV={(first >> 4) & 7:03b}"
    rows = [
        ("Field", "Hex", "Interpretation"),
        ("Header byte 1", f"{first:02x}", f"{flags}, opcode={opcode} ({names.get(opcode, 'unknown')})"),
        ("Header byte 2", f"{second:02x}", f"MASK={second >> 7}, length field={second & 0x7F}"),
    ]
    if len(header) > 2:
        rows.append(("Extended length", header[2:].hex(" "), f"{len(payload)} payload bytes"))
    if mask:
        rows.append(("Masking key", mask.hex(" "), "XOR key for the payload"))

    description = f"{len(payload)} bytes"
    if opcode == OP_TEXT:
        text = payload.decode("utf-8", errors="replace")
        description += f", UTF-8: {text[:60]!r}" + ("..." if len(text) > 60 else "")
    elif opcode == OP_CLOSE and len(payload) >= 2:
        description += f", close code {int.from_bytes(payload[:2], 'big')}"
    rows.append(("Payload", "-", description))

    table = "\n".join(f"{field:<15} | {hex_bytes:<11} | {meaning}" for field, hex_bytes, meaning in rows)
    print(f"\nWS {direction}:\n{table}\n", flush=True)


class WebSocket:
    """One upgraded connection. Safe to send from several threads at once."""

    def __init__(self, conn, stream):
        self._conn = conn
        self._stream = stream  # The same buffered reader used for the HTTP request.
        # A room broadcast and this connection's Pong reply can come from different threads.
        self._send_lock = Lock()
        self._closed = False

    def receive_text(self):
        """Return the next text message, or None once the peer closes.

        Answers pings and the close handshake itself. Raises ValueError on a
        protocol violation and EOFError/OSError if the connection drops.
        """
        while True:
            opcode, payload = read_frame(self._stream)
            if opcode == OP_TEXT:
                return payload.decode("utf-8")
            if opcode == OP_PING:
                self._send(OP_PONG, payload)
            elif opcode == OP_CLOSE:
                self._send(OP_CLOSE, payload, closing=True)
                return None

    def send_text(self, text):
        """Send a text message. Does nothing once the close handshake started."""
        self._send(OP_TEXT, text.encode("utf-8"))

    def close(self, code):
        with suppress(OSError):
            self._send(OP_CLOSE, struct.pack("!H", code), closing=True)

    def abort(self):
        """Drop the connection, which also ends a blocked receive_text."""
        with suppress(OSError):
            self._conn.shutdown(socket.SHUT_RDWR)

    def _send(self, opcode, payload, closing=False):
        with self._send_lock:
            if self._closed:  # No frames may follow a close frame.
                return
            self._closed = closing
            self._conn.sendall(encode_frame(opcode, payload))

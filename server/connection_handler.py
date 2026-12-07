"""Handle connections and pass WebSocket events to the room manager."""

from contextlib import suppress
from pathlib import Path

from messages import StrokeUpload, encode_message, iter_outgoing_messages, parse_message
from protocol import http, websocket

CLIENT_DIR = Path(__file__).resolve().parents[1] / "client"
# Only these fixed paths are served, so no request can reach other files.
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/connection.js": ("connection.js", "text/javascript; charset=utf-8"),
    "/room.js": ("room.js", "text/javascript; charset=utf-8"),
    "/stroke.js": ("stroke.js", "text/javascript; charset=utf-8"),
}
WEBSOCKET_PATH = "/ws"
REQUEST_TIMEOUT = 5  # Seconds to receive the HTTP request.


class WebSocketClient:
    """Adapts a WebSocket to the client interface the room manager expects."""

    def __init__(self, ws):
        self._ws = ws

    def send(self, event):
        for message in iter_outgoing_messages(event):
            # encode message to json
            self._ws.send_text(encode_message(message))

    def disconnect(self):
        self._ws.abort()


class ConnectionHandler:
    def __init__(self, room_manager, port):
        self._room_manager = room_manager
        self._origins_by_host = {
            f"localhost:{port}": f"http://localhost:{port}",
            f"127.0.0.1:{port}": f"http://127.0.0.1:{port}",
            "test.cacti9.com": "https://test.cacti9.com",  # HTTPS terminates at Caddy.
        }

    def handle_connection(self, conn):
        """Serve one accepted TCP connection until it closes."""
        # Reuse one buffered reader so bytes read ahead during HTTP aren't lost on upgrade.
        with conn, conn.makefile("rb") as stream, suppress(OSError):
            conn.settimeout(REQUEST_TIMEOUT)
            try:
                request = http.read_request(stream)
                if not self._handle_http_and_pass_on_upgrade(conn, request):
                    return
            except ValueError:
                http.send_response(conn, "400 Bad Request")
                return
            conn.settimeout(None)
            self._run_session(websocket.WebSocket(conn, stream))

    def _handle_http_and_pass_on_upgrade(self, conn, request):
        """Answer a plain HTTP request, or accept the upgrade and return True."""
        print(f"{request.method} {request.path} {request.version}\n", flush=True)
        host = request.headers.get("host", "")
        expected_origin = self._origins_by_host.get(host)
        if (
            request.method != "GET"
            or request.version != "HTTP/1.1"
            or expected_origin is None
        ):
            raise ValueError("Expected an HTTP/1.1 GET for a configured host")
        if request.path in STATIC_FILES:
            name, content_type = STATIC_FILES[request.path]
            body = (CLIENT_DIR / name).read_bytes()
            http.send_response(conn, "200 OK", body, content_type)
            return False
        if request.path != WEBSOCKET_PATH:
            http.send_response(conn, "404 Not Found")
            return False
        origin = request.headers.get("origin")
        if origin is not None and origin != expected_origin:
            http.send_response(conn, "403 Forbidden")
            return False
        websocket.accept_handshake(conn, request.headers)
        return True

    def _run_session(self, ws):
        client = WebSocketClient(ws)
        stroke_upload = StrokeUpload()
        self._room_manager.connect(client)
        try:
            while (text := ws.receive_text()) is not None:
                event = stroke_upload.consume_event(parse_message(text))
                if event is not None:
                    self._room_manager.handle(client, event)
        except (EOFError, OSError):
            pass
        except ValueError:
            ws.close(websocket.CLOSE_PROTOCOL_ERROR)
        finally:
            self._room_manager.leave(client)

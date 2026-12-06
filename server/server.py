"""Collaborative whiteboard server (Python standard library only).

Entry point: parses options, listens on loopback, and hands each connection
to the controller on its own thread.

Layout:
  protocol/http.py, protocol/websocket.py  transport protocols (RFC level)
  messages.py                               app messages from docs/PROTOCOL.md
  whiteboard.py                             business logic
  controller.py                             routing; connects the layers above
"""

# Team: TODO add names. Planned split: server/networking and browser/canvas.
import argparse
import os
import socket
from threading import Thread

from controller import Controller
from whiteboard import Whiteboard

DEFAULT_PORT = 8080


def parse_args():
    parser = argparse.ArgumentParser(description="Run the local whiteboard server.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    return parser, args


def main():
    parser, args = parse_args()
    controller = Controller(Whiteboard(), args.port)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        if os.name != "nt":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind(("127.0.0.1", args.port))
            listener.listen()
        except OSError as error:
            parser.exit(1, f"Cannot listen on port {args.port}: {error}. Try --port 8765.\n")
        listener.settimeout(0.5)  # Let Ctrl+C interrupt the accept loop on Windows.
        print(f"Whiteboard: http://localhost:{args.port}", flush=True)
        try:
            while True:
                try:
                    conn, _ = listener.accept()
                except socket.timeout:
                    continue
                Thread(target=controller.handle_connection, args=(conn,), daemon=True).start()
        except KeyboardInterrupt:
            print("\nStopped whiteboard server.")


if __name__ == "__main__":
    main()

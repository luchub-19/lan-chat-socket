"""Length-aware TCP framing helpers.

TCP is a byte stream with no message boundaries, so every message is sent as a
header line ('\\n'-terminated) followed by a payload whose exact size the header
announces. See protocol.py for the headers themselves.
"""

import socket

try:
    from . import config
except ImportError:
    import config


class ConnectionClosed(Exception):
    """Raised when the peer closes a connection during a read."""


def send_frame(sock: socket.socket, header: str, payload: bytes = b"") -> None:
    """Send one header line followed by exactly `payload` bytes."""
    if "\n" in header:
        raise ValueError("header must not contain a newline")
    sock.sendall(header.encode() + b"\n" + payload)


def recv_line(sock: socket.socket) -> str:
    """Read one UTF-8 header line, excluding its trailing newline.

    Reads one byte at a time on purpose: the payload follows the header on the
    same socket, and a larger recv() could swallow payload bytes that
    recv_exact() / the file receiver must see.
    """
    data = bytearray()
    while True:
        chunk = sock.recv(1)
        if chunk == b"":
            raise ConnectionClosed("connection closed while reading header")
        if chunk == b"\n":
            return bytes(data).decode(errors="replace").rstrip("\r")
        data.extend(chunk)
        if len(data) > config.HEADER_MAX:
            raise ValueError(f"header too long (> {config.HEADER_MAX} bytes)")


def recv_exact(sock: socket.socket, n: int) -> bytes:
    """Read exactly n bytes, looping until the requested length is received."""
    if n < 0:
        raise ValueError("n must not be negative")
    data = bytearray()
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if chunk == b"":
            raise ConnectionClosed(
                f"connection closed while receiving {len(data)}/{n} bytes"
            )
        data.extend(chunk)
    return bytes(data)

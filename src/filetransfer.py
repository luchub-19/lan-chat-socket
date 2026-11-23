"""One-way TCP file transfer.

Each transfer uses its own short-lived connection (not the chat connection):

    sender                                  receiver (chat._receiver)
    ------                                  -------------------------
    HI|me|port|file ──────────────────────► purpose == "file"
    FILE|<size>|<name> ───────────────────► receive_file()
    <size> raw bytes, in CHUNK_SIZE pieces ► downloads/<name>.part -> <name>

The receiver writes to "<name>.part" and renames it only when every byte has
arrived, so a half-received file never looks complete.
"""

import os
import socket
import threading

try:
    from . import config, framing, protocol, state
    from .UI import ui
except ImportError:
    import config
    import framing
    import protocol
    import state
    from UI import ui


# ------------------------------------------------------------------ Sending ----
def send_file(peer_key, path: str) -> None:
    """Start sending `path` to `peer_key` in a background thread."""
    if not os.path.isfile(path):
        ui.error(f"File not found: {path}")
        return
    with state.lock:
        name, port = state.me["name"], state.me["port"]
    threading.Thread(
        target=_send_worker,
        args=(peer_key, path, name, port),
        daemon=True,
        name="file-sender",
    ).start()


def _send_worker(peer_key, path: str, name: str, port: int) -> None:
    filename = protocol.safe_filename(os.path.basename(path))
    try:
        size = os.path.getsize(path)
        with socket.create_connection(peer_key, timeout=config.CONNECT_TIMEOUT) as sock:
            framing.send_frame(sock, protocol.hi(name, port, "file"))
            framing.send_frame(sock, protocol.file_header(size, filename))
            sent = 0
            with open(path, "rb") as source:
                while chunk := source.read(config.CHUNK_SIZE):
                    sock.sendall(chunk)
                    sent += len(chunk)
                    ui.progress(filename, sent, size)
        ui.notice(f"Sent {filename}")
    except (OSError, ValueError) as exc:
        ui.error(f"File send failed: {exc}")


# ----------------------------------------------------------------- Receiving ----
def _unique_destination(filename: str) -> str:
    """downloads/<name>, or "<stem> (1)<ext>", "(2)", ... if it already exists."""
    os.makedirs(config.DOWNLOADS_DIR, exist_ok=True)
    base = protocol.safe_filename(filename)
    stem, suffix = os.path.splitext(base)
    candidate = os.path.join(config.DOWNLOADS_DIR, base)
    index = 1
    while os.path.exists(candidate) or os.path.exists(candidate + ".part"):
        candidate = os.path.join(config.DOWNLOADS_DIR, f"{stem} ({index}){suffix}")
        index += 1
    return candidate


def receive_file(sock: socket.socket, header: str, sender_name: str) -> None:
    """Receive the file announced by `header` ('FILE|<size>|<name>') from `sock`."""
    part = None
    try:
        size, filename = protocol.parse_file_header(header)
        destination = _unique_destination(filename)
        part = destination + ".part"
        shown_name = os.path.basename(destination)
        received = 0
        with open(part, "wb") as target:
            while received < size:
                chunk = sock.recv(min(config.CHUNK_SIZE, size - received))
                if not chunk:
                    raise framing.ConnectionClosed("file connection closed early")
                target.write(chunk)
                received += len(chunk)
                ui.progress(shown_name, received, size)
        os.replace(part, destination)
        ui.notice(f"Received {shown_name} from {sender_name}")
    except (OSError, ValueError, framing.ConnectionClosed) as exc:
        if part is not None:
            try:
                os.remove(part)
            except OSError:
                pass
        ui.error(f"File receive failed: {exc}")

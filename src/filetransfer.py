"""Small one-way TCP file transfer implementation."""

import os
import socket
import threading

try:
    from . import config, framing, state
    from .UI import ui
except ImportError:
    import config
    import framing
    import state
    from UI import ui


def _safe_destination(filename: str) -> str:
    os.makedirs(config.DOWNLOADS_DIR, exist_ok=True)
    base = os.path.basename(filename).replace("|", "_").strip() or "download"
    stem, suffix = os.path.splitext(base)
    candidate = os.path.join(config.DOWNLOADS_DIR, base)
    index = 1
    while os.path.exists(candidate) or os.path.exists(candidate + ".part"):
        candidate = os.path.join(config.DOWNLOADS_DIR, f"{stem} ({index}){suffix}")
        index += 1
    return candidate


def send_file(peer_key, path: str) -> None:
    if not os.path.isfile(path):
        ui.error(f"File not found: {path}")
        return
    with state.lock:
        name = state.me["name"]
        port = state.me["port"]
    threading.Thread(
        target=_send_worker,
        args=(peer_key, path, name, port),
        daemon=True,
        name="file-sender",
    ).start()


def _send_worker(peer_key, path: str, name: str, port: int) -> None:
    try:
        size = os.path.getsize(path)
        with socket.create_connection(peer_key, timeout=config.CONNECT_TIMEOUT) as sock:
            framing.send_frame(sock, f"HI|{name}|{port}|file")
            filename = os.path.basename(path).replace("|", "_")
            framing.send_frame(sock, f"FILE|{size}|{filename}")
            sent = 0
            with open(path, "rb") as source:
                while chunk := source.read(config.CHUNK_SIZE):
                    sock.sendall(chunk)
                    sent += len(chunk)
                    ui.progress(filename, sent, size)
        ui.notice(f"Sent {filename}")
    except (OSError, ValueError) as exc:
        ui.error(f"File send failed: {exc}")


def receive_file(sock: socket.socket, header: str, sender_name: str) -> None:
    try:
        kind, size_text, filename = header.split("|", 2)
        if kind != "FILE":
            raise ValueError("invalid file header")
        size = int(size_text)
        destination = _safe_destination(filename)
        part = destination + ".part"
        received = 0
        with open(part, "wb") as target:
            while received < size:
                chunk = sock.recv(min(config.CHUNK_SIZE, size - received))
                if not chunk:
                    raise framing.ConnectionClosed("file connection closed early")
                target.write(chunk)
                received += len(chunk)
                ui.progress(os.path.basename(destination), received, size)
        os.replace(part, destination)
        ui.notice(f"Received {os.path.basename(destination)} from {sender_name}")
    except (OSError, ValueError, framing.ConnectionClosed) as exc:
        try:
            if "part" in locals() and os.path.exists(part):
                os.remove(part)
        except OSError:
            pass
        ui.error(f"File receive failed: {exc}")

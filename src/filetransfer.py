"""One-way TCP file transfer.

Each transfer uses its own short-lived connection (not the chat connection):

    sender                                  receiver (chat._receiver)
    ------                                  -------------------------
    HI|me|port|file ──────────────────────► purpose == "file"
    FILE|<size>|<name> ───────────────────► receive_file()
    <size> raw bytes, in CHUNK_SIZE pieces ► downloads/<name>.part -> <name>

    Receiver writes to "<name>.part" and renames it only when every byte has
    arrived, so a half-received file never looks complete.

UI chỉ "trang trí" thêm, không đổi đường truyền:
* `ui.progress()` nhận thêm tên/khóa peer để thanh tiến độ gọn ở đáy khung
  biết dòng nào của ai, và để nút `[▼ (+N)]` liệt kê được cả phiên.
* Thư mục nhận lấy từ Settings (`downloads_dir`, tùy chọn tạo thư mục con theo
  tên peer); `downloads/` cũ vẫn là mặc định nên hành vi không đổi.
"""

import os
import socket
import threading

try:
    from . import config, framing, protocol, settings, state, storage
    from .UI import ui
except ImportError:
    import config
    import framing
    import protocol
    import settings
    import state
    import storage
    from UI import ui


# ------------------------------------------------------------- Đường dẫn ----
def _peer_display(key) -> str:
    """Tên hiển thị của peer nhận/gửi (state.peers trước, lịch sử sau)."""
    with state.lock:
        name = state.peers.get(key, {}).get("name") or state.connections.get(key, {}).get("name")
    return name or storage.known_name(storage.key_for(key)) or (f"{key[0]}:{key[1]}" if key else "peer")


def downloads_root():
    """Thư mục nhận file theo Settings; luôn resolve thành đường dẫn tuyệt đối."""
    root = settings.downloads_dir()
    os.makedirs(root, exist_ok=True)
    return root


def peer_directory(peer_name: str):
    """`<downloads>/<Tên peer>/` khi bật "tạo thư mục theo tên peer"."""
    root = downloads_root()
    if not settings.get("per_peer_dirs"):
        return root
    folder = root / storage.safe_dirname(peer_name or "peer")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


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
    peer_name = _peer_display(peer_key)
    transfer_id = f"out-{os.getpid()}-{abs(hash((peer_key, path, filename))) % 10**8}"
    try:
        size = os.path.getsize(path)
        storage.transfer_upsert(
            id=transfer_id, file=filename, path=str(path), direction="out",
            peer=f"{peer_key[0]}:{peer_key[1]}", peer_name=peer_name,
            size=size, done=0, status="sending",
        )
        with socket.create_connection(peer_key, timeout=config.CONNECT_TIMEOUT) as sock:
            framing.send_frame(sock, protocol.hi(name, port, "file"))
            framing.send_frame(sock, protocol.file_header(size, filename))
            sent = 0
            with open(path, "rb") as source:
                while chunk := source.read(config.CHUNK_SIZE):
                    sock.sendall(chunk)
                    sent += len(chunk)
                    ui.progress(
                        filename, sent, size,
                        peer=peer_key, peer_name=peer_name, direction="out",
                        transfer_id=transfer_id,
                    )
        ui.notice(f"Sent {filename}")
        storage.transfer_upsert(id=transfer_id, done=size, status="sent")
    except (OSError, ValueError) as exc:
        ui.error(f"File send failed: {exc}")
        storage.transfer_upsert(id=transfer_id, status="failed")


# ----------------------------------------------------------------- Receiving ----
def _unique_destination(filename: str, folder=None) -> str:
    """<folder>/<name>, or "<stem> (1)<ext>", "(2)", ... if it already exists."""
    target_dir = folder if folder is not None else downloads_root()
    os.makedirs(target_dir, exist_ok=True)
    base = protocol.safe_filename(filename)
    stem, suffix = os.path.splitext(base)
    candidate = os.path.join(str(target_dir), base)
    index = 1
    while os.path.exists(candidate) or os.path.exists(candidate + ".part"):
        candidate = os.path.join(str(target_dir), f"{stem} ({index}){suffix}")
        index += 1
    return candidate


def _sender_key(sock: socket.socket, sender_name: str):
    """Ghép kết nối file với peer key của người gửi (để gắn tiến độ đúng chỗ)."""
    try:
        ip = sock.getpeername()[0]
    except OSError:
        return None
    with state.lock:
        for key, info in state.peers.items():
            if key[0] == ip and info.get("name") == sender_name:
                return key
        for key, entry in state.connections.items():
            if key[0] == ip and entry.get("name") == sender_name:
                return key
    return None


def receive_file(sock: socket.socket, header: str, sender_name: str) -> None:
    """Receive the file announced by `header` ('FILE|<size>|<name>') from `sock`."""
    part = None
    transfer_id = None
    try:
        size, filename = protocol.parse_file_header(header)
        peer_key = _sender_key(sock, sender_name)
        folder = peer_directory(sender_name)
        destination = _unique_destination(filename, folder)
        part = destination + ".part"
        shown_name = os.path.basename(destination)
        received = 0
        transfer_id = f"in-{os.getpid()}-{abs(hash((destination, size, sender_name))) % 10**8}"
        storage.transfer_upsert(
            id=transfer_id, file=shown_name, path=destination, direction="in",
            peer=f"{peer_key[0]}:{peer_key[1]}" if peer_key else "",
            peer_name=sender_name, size=size, done=0, status="receiving",
        )
        with open(part, "wb") as target:
            while received < size:
                chunk = sock.recv(min(config.CHUNK_SIZE, size - received))
                if not chunk:
                    raise framing.ConnectionClosed("file connection closed early")
                target.write(chunk)
                received += len(chunk)
                ui.progress(
                    shown_name, received, size,
                    peer=peer_key, peer_name=sender_name, direction="in",
                    transfer_id=transfer_id,
                )
        os.replace(part, destination)
        ui.notice(f"Received {shown_name} from {sender_name}")
        storage.transfer_upsert(id=transfer_id, done=size, status="received", path=destination)
        ui.file_received(sender_name, shown_name, destination, peer_key)
    except (OSError, ValueError, framing.ConnectionClosed) as exc:
        if part is not None:
            try:
                os.remove(part)
            except OSError:
                pass
        if transfer_id is not None:
            storage.transfer_upsert(id=transfer_id, status="failed")
        ui.error(f"File receive failed: {exc}")

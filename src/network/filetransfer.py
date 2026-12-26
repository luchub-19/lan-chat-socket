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

from core import config, framing, protocol
from persistence import settings, storage


class FileTransferService:
    def __init__(self, state, view=None) -> None:
        self.state = state
        self.view = view

    # ------------------------------------------------------------- Đường dẫn ----
    def _peer_display(self, key) -> str:
        """Tên hiển thị của peer nhận/gửi (self.state.peers trước, lịch sử sau)."""
        with self.state.lock:
            name = self.state.peers.get(key, {}).get("name") or self.state.connections.get(key, {}).get("name")
        return name or storage.known_name(storage.key_for(key)) or (f"{key[0]}:{key[1]}" if key else "peer")

    @staticmethod
    def downloads_root():
        """Thư mục nhận file theo Settings; luôn resolve thành đường dẫn tuyệt đối."""
        root = settings.downloads_dir()
        os.makedirs(root, exist_ok=True)
        return root

    def peer_directory(self, peer_name: str):
        """`<downloads>/<Tên peer>/` khi bật "tạo thư mục theo tên peer"."""
        root = self.downloads_root()
        if not settings.get("per_peer_dirs"):
            return root
        folder = root / storage.safe_dirname(peer_name or "peer")
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    # ------------------------------------------------------------------ Sending ----
    def send_file(self, peer_key, path: str) -> None:
        """Start sending `path` to `peer_key` in a background thread."""
        if not os.path.isfile(path):
            self.view.error(f"File not found: {path}")
            return
        with self.state.lock:
            name, port = self.state.me["name"], self.state.me["port"]
        threading.Thread(
            target=self._send_worker,
            args=(peer_key, path, name, port),
            daemon=True,
            name="file-sender",
        ).start()

    def _send_worker(self, peer_key, path: str, name: str, port: int) -> None:
        filename = protocol.safe_filename(os.path.basename(path))
        peer_name = self._peer_display(peer_key)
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
                        self.view.progress(
                            filename, sent, size,
                            peer=peer_key, peer_name=peer_name, direction="out",
                            transfer_id=transfer_id,
                        )
            self.view.notice(f"Sent {filename}")
            storage.transfer_upsert(id=transfer_id, done=size, status="sent")
        except (OSError, ValueError) as exc:
            self.view.error(f"File send failed: {exc}")
            storage.transfer_upsert(id=transfer_id, status="failed")

    # ----------------------------------------------------------------- Receiving ----
    def _unique_destination(self, filename: str, folder=None) -> str:
        """<folder>/<name>, or "<stem> (1)<ext>", "(2)", ... if it already exists."""
        target_dir = folder if folder is not None else self.downloads_root()
        os.makedirs(target_dir, exist_ok=True)
        base = protocol.safe_filename(filename)
        stem, suffix = os.path.splitext(base)
        candidate = os.path.join(str(target_dir), base)
        index = 1
        while os.path.exists(candidate) or os.path.exists(candidate + ".part"):
            candidate = os.path.join(str(target_dir), f"{stem} ({index}){suffix}")
            index += 1
        return candidate

    def _sender_key(self, sock: socket.socket, sender_name: str) -> tuple | None:
        """Ghép kết nối file với peer key của người gửi (để gắn tiến độ đúng chỗ)."""
        try:
            ip = sock.getpeername()[0]
        except OSError:
            return None
        with self.state.lock:
            for key, info in self.state.peers.items():
                if key[0] == ip and info.get("name") == sender_name:
                    return key
            for key, entry in self.state.connections.items():
                if key[0] == ip and entry.get("name") == sender_name:
                    return key
        return None

    def receive_file(self, sock: socket.socket, header: str, sender_name: str) -> None:
        """Receive the file announced by `header` ('FILE|<size>|<name>') from `sock`."""
        part = None
        transfer_id = None
        try:
            size, filename = protocol.parse_file_header(header)
            peer_key = self._sender_key(sock, sender_name)
            folder = self.peer_directory(sender_name)
            destination = self._unique_destination(filename, folder)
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
                    self.view.progress(
                        shown_name, received, size,
                        peer=peer_key, peer_name=sender_name, direction="in",
                        transfer_id=transfer_id,
                    )
            os.replace(part, destination)
            self.view.notice(f"Received {shown_name} from {sender_name}")
            storage.transfer_upsert(id=transfer_id, done=size, status="received", path=destination)
            self.view.file_received(sender_name, shown_name, destination, peer_key)
        except (OSError, ValueError, framing.ConnectionClosed) as exc:
            if part is not None:
                try:
                    os.remove(part)
                except OSError:
                    pass
            if transfer_id is not None:
                storage.transfer_upsert(id=transfer_id, status="failed")
            self.view.error(f"File receive failed: {exc}")

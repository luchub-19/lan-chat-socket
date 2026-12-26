"""TCP chat: accepting connections, the handshake, and the message loop.

Both sides end up in `_message_loop` after exchanging a handshake:

    initiator (open_chat)                  acceptor (_receiver)
    ---------------------                  --------------------
    connect ─────────────────────────────► accept, start a thread
    send  HI|me|port|chat ───────────────► parse HI
    parse HI  ◄─────────────────────────── send HI|me|port|chat
    register, _message_loop                register, _message_loop

Open chats live in `state.connections[peer_key] = {"sock", "name"}`.
Whoever removes an entry (`_remove`) is also the one who closes its socket.
File transfers reach the same listening port but use their own short-lived
connection (`HI|...|file`), which is handed to filetransfer.receive_file.

Multi-Peer (UI): `send_message()` gửi cùng một câu cho mọi peer đang được
tick chọn — vẫn là N frame `MSG` độc lập trên N kết nối 1-1, không có
group/room nào ở tầng giao thức.
"""

import socket
import threading

from core import config, framing, protocol


class ChatService:
    def __init__(self, state, files, view=None) -> None:
        self.state = state
        self.files = files
        self.view = view
        self._acceptor: socket.socket | None = None

    @staticmethod
    def _close(sock: socket.socket) -> None:
        try:
            sock.close()
        except OSError:
            pass

    # ------------------------------------------------------ Connection registry ----
    def _register(self, key, sock: socket.socket, name: str) -> None:
        """Record a connection; a previous one for the same peer is closed."""
        with self.state.lock:
            old = self.state.connections.get(key)
            self.state.connections[key] = {"sock": sock, "name": name}
        if old is not None and old["sock"] is not sock:
            self._close(old["sock"])

    def _remove(self, key, sock: socket.socket | None = None) -> None:
        """Forget and close the connection for `key`.

        If `sock` is given and the registered socket is a different (newer) one,
        do nothing: this is a stale thread cleaning up after itself.
        """
        with self.state.lock:
            entry = self.state.connections.get(key)
            if entry is None or (sock is not None and entry["sock"] is not sock):
                return
            del self.state.connections[key]
            if self.state.current == key:
                self.state.current = None
            # Mất kết nối thì không còn trong danh sách người nhận Multi-Peer.
            self.state.multi.discard(key)
        self._close(entry["sock"])

    # --------------------------------------------------------------- Receiving ----
    def _deliver(self, key, name: str, text: str) -> None:
        """Show a message now if its chat is open, otherwise queue it as unread."""
        with self.state.lock:
            visible = self.state.current == key
            if not visible:
                self.state.history.setdefault(key, []).append(f"[{name}] {text}")
                self.state.unread[key] = self.state.unread.get(key, 0) + 1
                unread = self.state.unread[key]
        if visible:
            self.view.chat_line(name, text, key=key)
        else:
            # `key=`: UI cần biết gói tin này của peer nào để đặt bong bóng, toast
            # và badge đúng chỗ (trước đây UI đoán theo self.state.current).
            self.view.message_received(key, name, text, unread)

    def _message_loop(self, sock: socket.socket, key, name: str) -> None:
        """Read MSG/BYE frames from an already-handshaked connection."""
        try:
            while not self.state.shutdown.is_set():
                header = framing.recv_line(sock)
                if header == protocol.BYE:
                    # Bên kia chủ động đóng (/leave hoặc /quit): báo cho người dùng
                    # (đề mục 5.3), self._remove() bên dưới đưa về màn hình chính.
                    if not self.state.shutdown.is_set():
                        self.view.notice(f"{name} left the chat")
                    break
                length = protocol.parse_msg_length(header)
                self._deliver(key, name, framing.recv_exact(sock, length).decode())
        except (OSError, ValueError, framing.ConnectionClosed) as exc:
            # UnicodeError is a ValueError, so bad UTF-8 ends up here too.
            if not self.state.shutdown.is_set():
                self.view.warn(f"{name} disconnected: {exc}")
        finally:
            self._remove(key, sock)

    def _receiver(self, sock: socket.socket, address) -> None:
        """Acceptor side: read the initiator's HI, then chat or receive a file."""
        key = None
        try:
            name, port, purpose = protocol.parse_hi(framing.recv_line(sock))
            key = (address[0], port)
            if purpose == "file":
                self.files.receive_file(sock, framing.recv_line(sock), name)
                return

            with self.state.lock:
                my_name, my_port = self.state.me["name"], self.state.me["port"]
            framing.send_frame(sock, protocol.hi(my_name, my_port, "chat"))
            self._register(key, sock, name)
            self._message_loop(sock, key, name)
        except (OSError, ValueError, framing.ConnectionClosed) as exc:
            if not self.state.shutdown.is_set():
                self.view.warn(f"{address[0]} disconnected: {exc}")
        finally:
            if key is not None:
                self._remove(key, sock)
            self._close(sock)  # no-op if _remove already closed it

    def _accept_loop(self, server: socket.socket) -> None:
        while not self.state.shutdown.is_set():
            try:
                connection, address = server.accept()
            except OSError:  # server socket closed by self.close_all()
                break
            threading.Thread(
                target=self._receiver, args=(connection, address), daemon=True, name="tcp-receiver"
            ).start()

    def start_acceptor(self, port: int) -> None:
        """Listen on `port`; raises OSError (with a readable message) if it is taken."""
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            server.bind((config.HOST, port))
            server.listen(8)
        except OSError as exc:
            server.close()
            raise OSError(f"Cannot listen on TCP port {port}: {exc}") from exc
        self._acceptor = server
        threading.Thread(target=self._accept_loop, args=(server,), daemon=True, name="tcp-acceptor").start()
        self.view.notice(f"Listening on TCP port {port}")

    # ----------------------------------------------------------------- Sending ----
    def open_chat(self, peer_key) -> None:
        """Make `peer_key` the current chat, connecting first if needed."""
        with self.state.lock:
            already_open = peer_key in self.state.connections
            if already_open:
                self.state.current = peer_key
            my_name, my_port = self.state.me["name"], self.state.me["port"]
            peer_name = self.state.peers.get(peer_key, {}).get("name", str(peer_key))
        if already_open:
            # Không gọi self.view.show_history ở đây: nơi gọi (/chat, chọn trong sidebar)
            # tự gọi sau open_chat; gọi hai lần làm chế độ plain in lặp tin.
            return

        sock = None
        try:
            sock = socket.create_connection(peer_key, timeout=config.CONNECT_TIMEOUT)
            framing.send_frame(sock, protocol.hi(my_name, my_port, "chat"))
            # The timeout still applies here, so a silent peer cannot hang us.
            peer_name, _, purpose = protocol.parse_hi(framing.recv_line(sock))
            if purpose != "chat":
                raise ValueError("peer answered with a non-chat handshake")
            sock.settimeout(None)  # chat is idle most of the time: block without limit
        except (OSError, ValueError, framing.ConnectionClosed) as exc:
            if sock is not None:
                self._close(sock)
            self.view.error(f"Cannot chat with {peer_name} ({peer_key[0]}:{peer_key[1]}): {exc}")
            return

        self._register(peer_key, sock, peer_name)
        with self.state.lock:
            self.state.current = peer_key
        threading.Thread(
            target=self._message_loop, args=(sock, peer_key, peer_name), daemon=True, name="tcp-receiver"
        ).start()
        self.view.notice(f"Chatting with {peer_name}")

    def _send_to(self, key, text: str, *, echo: bool) -> bool:
        """Gửi `text` tới đúng một peer (không đổi `self.state.current`)."""
        with self.state.lock:
            entry = self.state.connections.get(key)
            my_name = self.state.me["name"]
        if entry is None:
            self.view.warn(f"Message failed: chưa có kết nối chat với {key[0]}:{key[1]}")
            return False
        payload = text.encode()
        try:
            framing.send_frame(entry["sock"], protocol.msg_header(len(payload)), payload)
        except OSError as exc:
            self.view.warn(f"Message failed: {exc}")
            self._remove(key, entry["sock"])
            return False
        if echo:
            self.view.chat_line(my_name, text, mine=True, key=key)
        return True

    def send_message(self, text: str) -> bool:
        """Gửi `text` tới người đang chat, hoặc tới MỌI peer đang tick chọn.

        Multi-Peer không tạo group ở tầng mạng: mỗi người nhận một frame MSG
        riêng trên kết nối 1-1 của họ (`[Tuấn],[Khánh] > xin chào` = 2 lần
        `MSG` + `_deliver` như bình thường), khung chat chung chỉ là cách UI gộp
        các cuộc trò chuyện lại để hiển thị.
        """
        with self.state.lock:
            selected = [key for key in self.state.multi if key in self.state.connections]
            current = self.state.current
            my_name = self.state.me["name"]
        if not selected and current is None:
            self.view.error("Use /chat <name> first")
            return False
        if selected:
            ok = False
            for key in selected:
                ok = self._send_to(key, text, echo=False) or ok
            if ok:
                self.view.chat_line(my_name, text, mine=True, multi=True)
            return ok
        return self._send_to(current, text, echo=True)

    def leave_chat(self) -> None:
        """Say BYE to the current peer and close the connection."""
        with self.state.lock:
            key = self.state.current
            entry = self.state.connections.get(key)
        if key is None:
            return
        if entry is not None:
            try:
                framing.send_frame(entry["sock"], protocol.BYE)
            except OSError:
                pass
            self._remove(key, entry["sock"])
        self.view.notice("Left the chat")

    def close_chat(self, key) -> None:
        """Đóng một cuộc chat cụ thể (giữ các kết nối khác đang mở)."""
        with self.state.lock:
            entry = self.state.connections.get(key)
        if entry is None:
            return
        try:
            framing.send_frame(entry["sock"], protocol.BYE)
        except OSError:
            pass
        self._remove(key, entry["sock"])

    def close_all(self) -> None:
        """Shutdown: BYE every open chat, close all sockets, stop listening."""
        with self.state.lock:
            entries = list(self.state.connections.values())
            self.state.connections.clear()
            self.state.current = None
            self.state.multi.clear()
        for entry in entries:
            try:
                framing.send_frame(entry["sock"], protocol.BYE)
            except OSError:
                pass
            self._close(entry["sock"])
        if self._acceptor is not None:
            self._close(self._acceptor)
            self._acceptor = None

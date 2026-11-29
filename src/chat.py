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

try:
    from . import config, filetransfer, framing, protocol, state
    from .UI import ui
except ImportError:
    import config
    import filetransfer
    import framing
    import protocol
    import state
    from UI import ui


_acceptor: socket.socket | None = None


def _close(sock: socket.socket) -> None:
    try:
        sock.close()
    except OSError:
        pass


# ------------------------------------------------------ Connection registry ----
def _register(key, sock: socket.socket, name: str) -> None:
    """Record a connection; a previous one for the same peer is closed."""
    with state.lock:
        old = state.connections.get(key)
        state.connections[key] = {"sock": sock, "name": name}
    if old is not None and old["sock"] is not sock:
        _close(old["sock"])


def _remove(key, sock: socket.socket | None = None) -> None:
    """Forget and close the connection for `key`.

    If `sock` is given and the registered socket is a different (newer) one,
    do nothing: this is a stale thread cleaning up after itself.
    """
    with state.lock:
        entry = state.connections.get(key)
        if entry is None or (sock is not None and entry["sock"] is not sock):
            return
        del state.connections[key]
        if state.current == key:
            state.current = None
        # Mất kết nối thì không còn trong danh sách người nhận Multi-Peer.
        state.multi.discard(key)
    _close(entry["sock"])


# --------------------------------------------------------------- Receiving ----
def _deliver(key, name: str, text: str) -> None:
    """Show a message now if its chat is open, otherwise queue it as unread."""
    with state.lock:
        visible = state.current == key
        if not visible:
            state.history.setdefault(key, []).append(f"[{name}] {text}")
            state.unread[key] = state.unread.get(key, 0) + 1
            unread = state.unread[key]
    if visible:
        ui.chat_line(name, text, key=key)
    else:
        # `key=`: UI cần biết gói tin này của peer nào để đặt bong bóng, toast
        # và badge đúng chỗ (trước đây UI đoán theo state.current).
        ui.message_received(key, name, text, unread)


def _message_loop(sock: socket.socket, key, name: str) -> None:
    """Read MSG/BYE frames from an already-handshaked connection."""
    try:
        while not state.shutdown.is_set():
            header = framing.recv_line(sock)
            if header == protocol.BYE:
                # Bên kia chủ động đóng (/leave hoặc /quit): báo cho người dùng
                # (đề mục 5.3), _remove() bên dưới đưa về màn hình chính.
                if not state.shutdown.is_set():
                    ui.notice(f"{name} left the chat")
                break
            length = protocol.parse_msg_length(header)
            _deliver(key, name, framing.recv_exact(sock, length).decode())
    except (OSError, ValueError, framing.ConnectionClosed) as exc:
        # UnicodeError is a ValueError, so bad UTF-8 ends up here too.
        if not state.shutdown.is_set():
            ui.warn(f"{name} disconnected: {exc}")
    finally:
        _remove(key, sock)


def _receiver(sock: socket.socket, address) -> None:
    """Acceptor side: read the initiator's HI, then chat or receive a file."""
    key = None
    try:
        name, port, purpose = protocol.parse_hi(framing.recv_line(sock))
        key = (address[0], port)
        if purpose == "file":
            filetransfer.receive_file(sock, framing.recv_line(sock), name)
            return

        with state.lock:
            my_name, my_port = state.me["name"], state.me["port"]
        framing.send_frame(sock, protocol.hi(my_name, my_port, "chat"))
        _register(key, sock, name)
        _message_loop(sock, key, name)
    except (OSError, ValueError, framing.ConnectionClosed) as exc:
        if not state.shutdown.is_set():
            ui.warn(f"{address[0]} disconnected: {exc}")
    finally:
        if key is not None:
            _remove(key, sock)
        _close(sock)  # no-op if _remove already closed it


def _accept_loop(server: socket.socket) -> None:
    while not state.shutdown.is_set():
        try:
            connection, address = server.accept()
        except OSError:  # server socket closed by close_all()
            break
        threading.Thread(
            target=_receiver, args=(connection, address), daemon=True, name="tcp-receiver"
        ).start()


def start_acceptor(port: int) -> None:
    """Listen on `port`; raises OSError (with a readable message) if it is taken."""
    global _acceptor
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server.bind((config.HOST, port))
        server.listen(8)
    except OSError as exc:
        server.close()
        raise OSError(f"Cannot listen on TCP port {port}: {exc}") from exc
    _acceptor = server
    threading.Thread(target=_accept_loop, args=(server,), daemon=True, name="tcp-acceptor").start()
    ui.notice(f"Listening on TCP port {port}")


# ----------------------------------------------------------------- Sending ----
def open_chat(peer_key) -> None:
    """Make `peer_key` the current chat, connecting first if needed."""
    with state.lock:
        already_open = peer_key in state.connections
        if already_open:
            state.current = peer_key
        my_name, my_port = state.me["name"], state.me["port"]
        peer_name = state.peers.get(peer_key, {}).get("name", str(peer_key))
    if already_open:
        # Không gọi ui.show_history ở đây: nơi gọi (/chat, chọn trong sidebar)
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
            _close(sock)
        ui.error(f"Cannot chat with {peer_name} ({peer_key[0]}:{peer_key[1]}): {exc}")
        return

    _register(peer_key, sock, peer_name)
    with state.lock:
        state.current = peer_key
    threading.Thread(
        target=_message_loop, args=(sock, peer_key, peer_name), daemon=True, name="tcp-receiver"
    ).start()
    ui.notice(f"Chatting with {peer_name}")


def _send_to(key, text: str, *, echo: bool) -> bool:
    """Gửi `text` tới đúng một peer (không đổi `state.current`)."""
    with state.lock:
        entry = state.connections.get(key)
        my_name = state.me["name"]
    if entry is None:
        ui.warn(f"Message failed: chưa có kết nối chat với {key[0]}:{key[1]}")
        return False
    payload = text.encode()
    try:
        framing.send_frame(entry["sock"], protocol.msg_header(len(payload)), payload)
    except OSError as exc:
        ui.warn(f"Message failed: {exc}")
        _remove(key, entry["sock"])
        return False
    if echo:
        ui.chat_line(my_name, text, mine=True, key=key)
    return True


def send_message(text: str) -> bool:
    """Gửi `text` tới người đang chat, hoặc tới MỌI peer đang tick chọn.

    Multi-Peer không tạo group ở tầng mạng: mỗi người nhận một frame MSG
    riêng trên kết nối 1-1 của họ (`[Tuấn],[Khánh] > xin chào` = 2 lần
    `MSG` + `_deliver` như bình thường), khung chat chung chỉ là cách UI gộp
    các cuộc trò chuyện lại để hiển thị.
    """
    with state.lock:
        selected = [key for key in state.multi if key in state.connections]
        current = state.current
        my_name = state.me["name"]
    if not selected and current is None:
        ui.error("Use /chat <name> first")
        return False
    if selected:
        ok = False
        for key in selected:
            ok = _send_to(key, text, echo=False) or ok
        if ok:
            ui.chat_line(my_name, text, mine=True, multi=True)
        return ok
    return _send_to(current, text, echo=True)


def leave_chat() -> None:
    """Say BYE to the current peer and close the connection."""
    with state.lock:
        key = state.current
        entry = state.connections.get(key)
    if key is None:
        return
    if entry is not None:
        try:
            framing.send_frame(entry["sock"], protocol.BYE)
        except OSError:
            pass
        _remove(key, entry["sock"])
    ui.notice("Left the chat")


def close_chat(key) -> None:
    """Đóng một cuộc chat cụ thể (giữ các kết nối khác đang mở)."""
    with state.lock:
        entry = state.connections.get(key)
    if entry is None:
        return
    try:
        framing.send_frame(entry["sock"], protocol.BYE)
    except OSError:
        pass
    _remove(key, entry["sock"])


def close_all() -> None:
    """Shutdown: BYE every open chat, close all sockets, stop listening."""
    global _acceptor
    with state.lock:
        entries = list(state.connections.values())
        state.connections.clear()
        state.current = None
        state.multi.clear()
    for entry in entries:
        try:
            framing.send_frame(entry["sock"], protocol.BYE)
        except OSError:
            pass
        _close(entry["sock"])
    if _acceptor is not None:
        _close(_acceptor)
        _acceptor = None

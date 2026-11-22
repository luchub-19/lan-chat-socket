"""Minimal TCP chat implementation."""

import socket
import threading
from collections.abc import Mapping

try:
    from . import config, framing, state
    from .UI import ui
except ImportError:
    import config
    import framing
    import state
    from UI import ui


_lock = threading.Lock()
_acceptor: socket.socket | None = None


def _socket_from(connection: object) -> socket.socket | None:
    if not isinstance(connection, Mapping):
        return None
    sock = connection.get("sock")
    return sock if isinstance(sock, socket.socket) else None


def _remove(key, sock=None) -> None:
    with state.lock:
        connection = state.connections.get(key)
        if connection is None:
            return
        registered_sock = _socket_from(connection)
        if (
            sock is not None
            and isinstance(registered_sock, socket.socket)
            and registered_sock is not sock
        ):
            return
        state.connections.pop(key, None)
        if state.current == key:
            state.current = None
    if isinstance(registered_sock, socket.socket):
        try:
            registered_sock.close()
        except OSError:
            pass


def _register(key, sock, name: str) -> None:
    old_sock: socket.socket | None = None
    with state.lock:
        old = state.connections.get(key)
        candidate = _socket_from(old)
        if candidate is not None and candidate is not sock:
            old_sock = candidate
        state.connections[key] = {"sock": sock, "name": name}
    if old_sock is not None:
        try:
            old_sock.close()
        except OSError:
            pass


def _switch_to(key, name: str) -> None:
    """Đặt `key` làm người đang chat, rồi in các tin chưa đọc của họ.

    Đặt current và lấy unread trong CÙNG một lần giữ lock: tin đến sau đó thấy
    current == key nên in thẳng, không bị đếm lại hay in trùng. In ra màn hình
    sau khi đã nhả lock (không gọi ui khi giữ state.lock).
    """
    with state.lock:
        state.current = key
        count = state.unread.pop(key, 0)
        lines = state.history.get(key, [])[-count:] if count else []
    if lines:
        ui.notice(f"{len(lines)} unread message(s) from {name}:")
        for line in lines:
            ui.show(line)


def _message_loop(sock: socket.socket, key, name: str) -> None:
    """Read MSG/BYE frames from an already-handshaked connection."""
    try:
        while not state.shutdown.is_set():
            header = framing.recv_line(sock)
            if header == "BYE":
                break
            parts = header.split("|", 1)
            if len(parts) != 2 or parts[0] != "MSG":
                raise ValueError("invalid chat frame")
            text = framing.recv_exact(sock, int(parts[1])).decode()
            with state.lock:
                # Mọi tin đều vào lịch sử; chỉ tin của người KHÔNG đang chat mới tăng unread.
                state.history.setdefault(key, []).append(f"[{name}] {text}")
                show_now = state.current == key
                if not show_now:
                    state.unread[key] = state.unread.get(key, 0) + 1
                    unread = state.unread[key]
            if show_now:
                ui.chat_line(name, text)
            else:
                ui.notice(f"New message from {name} ({unread} unread)")
    except (OSError, ValueError, UnicodeError, framing.ConnectionClosed) as exc:
        if not state.shutdown.is_set():
            ui.warn(f"{key[0]} disconnected: {exc}")
    finally:
        _remove(key, sock)


def _receiver(sock: socket.socket, address) -> None:
    """Acceptor-side handler: reads the initiator's HI, replies with our HI, then loops."""
    key = None
    try:
        hello = framing.recv_line(sock).split("|")
        if len(hello) != 4 or hello[0] != "HI" or hello[3] not in {"chat", "file"}:
            raise ValueError("invalid handshake")
        _, name, port_text, purpose = hello
        key = (address[0], int(port_text))
        if purpose == "file":
            import filetransfer

            filetransfer.receive_file(sock, framing.recv_line(sock), name)
            return

        with state.lock:
            my_name = state.me["name"]
            my_port = state.me["port"]
        framing.send_frame(sock, f"HI|{my_name}|{my_port}|chat")
        _register(key, sock, name)
        _message_loop(sock, key, name)
    except (OSError, ValueError, UnicodeError, framing.ConnectionClosed) as exc:
        if not state.shutdown.is_set() and key is not None:
            ui.warn(f"{key[0]} disconnected: {exc}")
    finally:
        if key is not None:
            _remove(key, sock)
        else:
            try:
                sock.close()
            except OSError:
                pass


def _accept_loop(sock: socket.socket) -> None:
    while not state.shutdown.is_set():
        try:
            connection, address = sock.accept()
        except OSError:
            break
        threading.Thread(
            target=_receiver, args=(connection, address), daemon=True, name="tcp-receiver"
        ).start()


def start_acceptor(port: int) -> None:
    global _acceptor
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((config.HOST, port))
        sock.listen(8)
    except OSError as exc:
        sock.close()
        raise OSError(f"Cannot listen on TCP port {port}: {exc}") from exc
    _acceptor = sock
    threading.Thread(target=_accept_loop, args=(sock,), daemon=True, name="tcp-acceptor").start()
    ui.notice(f"Listening on TCP port {port}")


def open_chat(peer_key) -> None:
    with state.lock:
        existing = state.connections.get(peer_key)
        my_name = state.me["name"]
        my_port = state.me["port"]
        peer_name = state.peers.get(peer_key, {}).get("name", str(peer_key))
    if existing is not None:
        # Đã có kết nối (do mình mở trước đó, hoặc do họ nhắn tới): dùng lại, không mở thêm.
        name = existing.get("name", peer_name) if isinstance(existing, Mapping) else peer_name
        ui.notice(f"Chatting with {name}")
        _switch_to(peer_key, name)
        return
    try:
        sock = socket.create_connection(peer_key, timeout=config.CONNECT_TIMEOUT)
        sock.settimeout(None)
        framing.send_frame(sock, f"HI|{my_name}|{my_port}|chat")
        # Read the peer's HI reply before entering the message loop.
        hello = framing.recv_line(sock).split("|")
        if len(hello) != 4 or hello[0] != "HI" or hello[3] != "chat":
            sock.close()
            ui.error(f"Bad handshake reply from {peer_name}")
            return
        peer_name = hello[1]  # use the name the peer advertises over TCP
        _register(peer_key, sock, peer_name)
        ui.notice(f"Chatting with {peer_name}")
        # Chuyển current TRƯỚC khi bật receiver, để tin đầu tiên của họ được in thẳng.
        _switch_to(peer_key, peer_name)
        threading.Thread(
            target=_message_loop, args=(sock, peer_key, peer_name), daemon=True, name="tcp-receiver"
        ).start()
    except OSError as exc:
        ui.error(f"Cannot connect to {peer_key[0]}:{peer_key[1]}: {exc}")


def send_message(text: str) -> None:
    with state.lock:
        key = state.current
        connection = state.connections.get(key) if key is not None else None
        name = state.me["name"]
    if connection is None:
        ui.error("Use /chat <name> first")
        return
    sock = _socket_from(connection)
    if sock is None:
        ui.error("Use /chat <name> first")
        return
    payload = text.encode()
    try:
        framing.send_frame(sock, f"MSG|{len(payload)}", payload)
        with state.lock:
            state.history.setdefault(key, []).append(f"[{name}] {text}")
        ui.chat_line(name, text, mine=True)
    except OSError as exc:
        ui.warn(f"Message failed: {exc}")
        _remove(key, sock)


def leave_chat() -> None:
    with state.lock:
        key = state.current
        connection = state.connections.get(key) if key is not None else None
    if key is None:
        return
    if connection is not None:
        sock = _socket_from(connection)
        if sock is None:
            ui.notice("Left the chat")
            return
        try:
            framing.send_frame(sock, "BYE")
        except OSError:
            pass
        _remove(key, sock)
    ui.notice("Left the chat")


def close_all() -> None:
    global _acceptor
    with state.lock:
        connections = list(state.connections.items())
        state.connections.clear()
        state.current = None
    for _, connection in connections:
        sock = _socket_from(connection)
        if sock is None:
            continue
        try:
            framing.send_frame(sock, "BYE")
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass
    acceptor = _acceptor
    if acceptor is not None:
        try:
            acceptor.close()
        except OSError:
            pass
        _acceptor = None

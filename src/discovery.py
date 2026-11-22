"""UDP presence discovery for the LAN chat application."""

import socket
import threading
import time

import psutil

try:
    from . import config, state
    from .UI import ui
except ImportError:
    import config
    import state
    from UI import ui


_lock = threading.Lock()
_stop_event = threading.Event()
_sender: socket.socket | None = None
_listener_socket: socket.socket | None = None


def _make_socket(*, broadcast: bool) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except OSError:
            pass
    if broadcast:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    return sock


def _broadcast_addresses() -> list[str]:
    addresses = []
    for interface_addresses in psutil.net_if_addrs().values():
        for address in interface_addresses:
            if (
                address.family == socket.AF_INET
                and address.broadcast
                and address.address != "127.0.0.1"
            ):
                if address.broadcast not in addresses:
                    addresses.append(address.broadcast)

    with state.lock:
        configured = state.me["bcast"]
    if configured and configured not in addresses:
        addresses.append(configured)
    return addresses


def _local_addresses() -> set[str]:
    return {
        address.address
        for interface_addresses in psutil.net_if_addrs().values()
        for address in interface_addresses
        if address.family == socket.AF_INET
    }


def _sender_socket() -> socket.socket | None:
    with _lock:
        return _sender


def _send_to_broadcasts(
    sock: socket.socket, message: bytes, udp_port: int
) -> None:
    for address in _broadcast_addresses():
        try:
            sock.sendto(message, (address, udp_port))
        except OSError:
            continue


def _presence_message() -> bytes:
    with state.lock:
        name = state.me["name"]
        port = state.me["port"]
        status = state.me["status"]
    return f"HELLO|{name}|{port}|{status}".encode()


def _send_presence(sock: socket.socket) -> None:
    with state.lock:
        udp_port = state.me["udp_port"]
    _send_to_broadcasts(sock, _presence_message(), udp_port)


def _broadcaster() -> None:
    sock = _sender_socket()
    if sock is None:
        return
    while not state.shutdown.is_set() and not _stop_event.is_set():
        _send_presence(sock)
        _stop_event.wait(config.BROADCAST_INTERVAL)


def _listen_loop() -> None:
    with _lock:
        listener: socket.socket | None = _listener_socket
    if listener is None:
        return
    while not state.shutdown.is_set() and not _stop_event.is_set():
        try:
            data, address = listener.recvfrom(2048)
        except OSError:
            break
        _handle_datagram(data, address[0])


def _handle_datagram(data: bytes, ip: str) -> None:
    try:
        parts = data.decode().split("|")
        if parts[0] == "HELLO" and len(parts) == 4:
            _, name, port_text, status = parts
            port = int(port_text)
            if not name or status not in {"online", "away"} or not 1 <= port <= 65535:
                return
            _handle_hello((ip, port), name, status)
        elif parts[0] == "BYEUDP" and len(parts) == 3:
            _, name, port_text = parts
            port = int(port_text)
            if not name or not 1 <= port <= 65535:
                return
            _handle_bye((ip, port), name)
    except (UnicodeDecodeError, ValueError):
        return


def _handle_hello(key, name: str, status: str) -> None:
    local_addresses = _local_addresses()
    with state.lock:
        if key[1] == state.me["port"] and key[0] in local_addresses:
            return
        previous = state.peers.get(key)
        state.peers[key] = {"name": name, "status": status, "last_seen": time.time()}

    if previous is None:
        ui.notice(f"{name} is online")
    elif previous["status"] != status:
        ui.notice(f"{name} is now {status}")


def _handle_bye(key, name: str) -> None:
    with state.lock:
        removed = state.peers.pop(key, None)
    if removed is not None:
        ui.notice(f"{name or removed['name']} left (BYEUDP)")


def _reaper() -> None:
    while not state.shutdown.wait(config.REAPER_INTERVAL):
        now = time.time()
        expired = []
        with state.lock:
            for key, info in list(state.peers.items()):
                if now - info["last_seen"] > config.PEER_TIMEOUT:
                    expired.append(info["name"])
                    del state.peers[key]
        for name in expired:
            ui.notice(f"{name} went offline")


def start_discovery() -> None:
    global _sender, _listener_socket
    with _lock:
        if _sender is not None or _listener_socket is not None:
            return
        _stop_event.clear()
        with state.lock:
            udp_port = state.me["udp_port"]
        sender = _make_socket(broadcast=True)
        listener = _make_socket(broadcast=False)
        try:
            listener.bind((config.HOST, udp_port))
        except OSError:
            sender.close()
            listener.close()
            raise
        _sender = sender
        _listener_socket = listener

    for target in (_broadcaster, _listen_loop, _reaper):
        threading.Thread(target=target, name=target.__name__, daemon=True).start()
    ui.notice(f"Broadcasting presence on UDP port {udp_port}")
    ui.notice(
        f"Presence interval {config.BROADCAST_INTERVAL:g}s, "
        f"timeout {config.PEER_TIMEOUT:g}s"
    )


def send_presence_now() -> None:
    sock = _sender_socket()
    if sock is not None:
        _send_presence(sock)


def announce_quit() -> None:
    if not config.SEND_BYEUDP:
        return
    with state.lock:
        name = state.me["name"]
        port = state.me["port"]
        udp_port = state.me["udp_port"]
    message = f"BYEUDP|{name}|{port}".encode()
    sock = _sender_socket()
    if sock is None:
        return
    _send_to_broadcasts(sock, message, udp_port)


def stop() -> None:
    global _sender, _listener_socket
    _stop_event.set()
    with _lock:
        sender, listener = _sender, _listener_socket
        _sender = _listener_socket = None
    for sock in (sender, listener):
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


def list_peers() -> list:
    with state.lock:
        items = [
            (key, dict(info))
            for key, info in state.peers.items()
        ]
    return sorted(items, key=lambda item: (item[1]["name"].lower(), item[0]))


def find_peer(name_or_number: str):
    items = list_peers()
    try:
        index = int(name_or_number) - 1
    except ValueError:
        index = -1
    if 0 <= index < len(items):
        return items[index][0]
    wanted = name_or_number.casefold()
    return next(
        (key for key, info in items if info["name"].casefold() == wanted),
        None,
    )

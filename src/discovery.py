"""UDP presence discovery for the LAN chat application.

Three daemon threads run while discovery is started:

    _broadcaster  every BROADCAST_INTERVAL: send HELLO to each interface's
                  broadcast address
    _listen_loop  receive HELLO / BYEUDP from others and update state.peers
    _reaper       every REAPER_INTERVAL: drop peers silent for > PEER_TIMEOUT

A peer's key in `state.peers` is (ip, tcp_port). One real peer can appear under
several keys (one per interface it broadcasts on); `list_peers()` collapses
those, see `state.peer_identity`.
"""

import ipaddress
import random
import socket
import threading
import time

import psutil

try:
    from . import config, protocol, settings, state
    from .UI import ui
except ImportError:
    import config
    import protocol
    import settings
    import state
    from UI import ui


_lock = threading.Lock()                 # guards the two socket globals below
_stop_event = threading.Event()          # set by stop(); ends the three threads
_sender: socket.socket | None = None
_listener_socket: socket.socket | None = None
_next_broadcast_at: float = 0.0


def _running() -> bool:
    return not (state.shutdown.is_set() or _stop_event.is_set())


# ------------------------------------------------------------------ Sockets ----
def make_socket(*, broadcast: bool) -> socket.socket:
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

def _sender_socket() -> socket.socket | None:
    with _lock:
        return _sender


# def _interface_addresses():
#     """Every IPv4 address object on this machine (psutil is cross-platform)."""
#     for addresses in psutil.net_if_addrs().values():
#         for address in addresses:
#             if address.family == socket.AF_INET:
#                 yield address

def _interface_addresses():
    """Every active non-loopback IPv4 address object on this machine."""
    stats = psutil.net_if_stats()
    for iface_name, addresses in psutil.net_if_addrs().items():
        # Bỏ qua các card mạng đang tắt (disconnected / disabled) trên Windows
        if iface_name in stats and not stats[iface_name].isup:
            continue
        for address in addresses:
            if address.family == socket.AF_INET and address.address != "127.0.0.1":
                yield address


# def _broadcast_addresses() -> list[str]:
#     """Broadcast address of every non-loopback interface, without duplicates."""
#     found = []
#     for address in _interface_addresses():
#         if address.broadcast and address.address != "127.0.0.1" and address.broadcast not in found:
#             found.append(address.broadcast)
#     return found

def _broadcast_addresses() -> list[str]:
    """Broadcast address of every active non-loopback interface, without duplicates."""
    found = []
    for address in _interface_addresses():
        bcast = address.broadcast
        # Trên Windows psutil không trả về .broadcast, tự tính từ IP + netmask
        if not bcast and address.address and address.netmask:
            try:
                net = ipaddress.IPv4Network(
                    f"{address.address}/{address.netmask}", strict=False
                )
                bcast = str(net.broadcast_address)
            except ValueError:
                continue

        if bcast and bcast not in found:
            found.append(bcast)

    # Fallback cuối cùng nếu không tìm thấy card mạng nào có subnet mask hợp lệ
    if not found:
        found.append("255.255.255.255")

    return found

# def _local_addresses() -> set[str]:
#     return {address.address for address in _interface_addresses()}

def _local_addresses() -> set[str]:
    addrs = {address.address for address in _interface_addresses()}
    addrs.add("127.0.0.1")
    return addrs

def _send_to_broadcasts(sock: socket.socket, message: bytes, udp_port: int) -> None:
    for address in _broadcast_addresses():
        try:
            sock.sendto(message, (address, udp_port))
        except OSError:  # interface went down, or the OS forbids it: skip it
            continue


# ---------------------------------------------------------------- Announcing ----
def _send_presence(sock: socket.socket) -> None:
    with state.lock:
        message = protocol.hello(
            state.me["name"], state.me["port"], state.me["status"]
        )
        udp_port = state.me["udp_port"]
    _send_to_broadcasts(sock, message, udp_port)


def send_presence_now() -> None:
    """Announce immediately (e.g. after /status) instead of waiting for the timer."""
    sock = _sender_socket()
    if sock is not None:
        _send_presence(sock)


def announce_quit() -> None:
    """Tell everyone we are leaving so they need not wait for PEER_TIMEOUT."""
    sock = _sender_socket()
    if not config.SEND_BYEUDP or sock is None:
        return
    with state.lock:
        message = protocol.bye_udp(state.me["name"], state.me["port"])
        udp_port = state.me["udp_port"]
    _send_to_broadcasts(sock, message, udp_port)

def broadcast_countdown() -> tuple[float, float]:
    """Trả về (thời_gian_còn_lại, tổng_chu_kỳ) tính bằng giây."""
    interval = max(1.0, float(settings.get("broadcast_interval") or config.BROADCAST_INTERVAL))
    remaining = max(0.0, _next_broadcast_at - time.monotonic())
    return min(remaining, interval), interval

def _broadcaster() -> None:
    global _next_broadcast_at
    sock = _sender_socket()
    if sock is None:
        return
    while _running():
        _send_presence(sock)
        interval = max(1.0, float(settings.get("broadcast_interval") or config.BROADCAST_INTERVAL))
        _next_broadcast_at = time.monotonic() + interval
        _stop_event.wait(interval)


# ----------------------------------------------------------------- Receiving ----
def _listen_loop() -> None:
    with _lock:
        listener = _listener_socket
    if listener is None:
        return
    while _running():
        try:
            data, address = listener.recvfrom(2048)
        except OSError:  # socket closed by stop()
            break
        _handle_datagram(data, address[0])


def _handle_datagram(data: bytes, ip: str) -> None:
    parsed = protocol.parse_datagram(data)
    if parsed is None:
        return  # malformed or unknown: ignore silently
    kind, name, port, status = parsed
    if kind == "HELLO":
        _handle_hello((ip, port), name, status)
    else:
        _handle_bye((ip, port), name)


def _handle_hello(key, name: str, status: str) -> None:
    local_addresses = _local_addresses()  # psutil call: keep it outside the lock
    with state.lock:
        if key[1] == state.me["port"] and key[0] in local_addresses:
            return  # our own broadcast coming back
        previous = state.peers.get(key)
        # Already known through another IP (multi-homed peer)? Then it is not
        # "new" and must not be announced a second time.
        identity = (name.casefold(), key[1])
        known = previous is not None or any(
            state.peer_identity(k, info) == identity for k, info in state.peers.items()
        )
        state.peers[key] = {"name": name, "status": status, "last_seen": time.time()}

    if not known:
        ui.notice(f"{name} is online")
    elif previous is not None and previous["status"] != status:
        ui.notice(f"{name} is now {status}")


def _handle_bye(key, name: str) -> None:
    with state.lock:
        removed = state.peers.pop(key, None)
    if removed is not None:
        ui.notice(f"{name} left (BYEUDP)")


def _reaper() -> None:
    """Drop peers we have not heard from within PEER_TIMEOUT."""
    while _running():
        _stop_event.wait(config.REAPER_INTERVAL)
        now = time.time()
        expired = []
        with state.lock:
            for key, info in list(state.peers.items()):
                if now - info["last_seen"] > config.PEER_TIMEOUT:
                    expired.append(info["name"])
                    del state.peers[key]
        for name in expired:
            ui.notice(f"{name} went offline")


# ----------------------------------------------------------------- Lifecycle ----
def start_discovery() -> None:
    """Open the sockets and start the three threads (no-op if already started)."""
    global _sender, _listener_socket
    with _lock:
        if _sender is not None or _listener_socket is not None:
            return
        _stop_event.clear()
        with state.lock:
            udp_port = state.me["udp_port"]
        sender = make_socket(broadcast=True)
        listener = make_socket(broadcast=False)
        try:
            listener.bind((config.HOST, udp_port))
        except OSError:
            sender.close()
            listener.close()
            raise
        _sender, _listener_socket = sender, listener

    for target in (_broadcaster, _listen_loop, _reaper):
        threading.Thread(target=target, name=target.__name__, daemon=True).start()
    ui.notice(f"Broadcasting presence on UDP port {udp_port}")
    ui.notice(
        f"Presence interval {config.BROADCAST_INTERVAL:g}s, "
        f"timeout {config.PEER_TIMEOUT:g}s"
    )


def stop() -> None:
    """Stop the threads and close both sockets."""
    global _sender, _listener_socket
    _stop_event.set()
    with _lock:
        sockets = (_sender, _listener_socket)
        _sender = _listener_socket = None
    for sock in sockets:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


# ------------------------------------------------------------------- Lookup ----
def list_peers() -> list:
    """[(peer_key, info), ...] sorted by name, one entry per real peer.

    A peer reaching us over several interfaces appears under several keys;
    keep only the most recently seen one.
    """
    with state.lock:
        latest = {}
        for key, info in state.peers.items():
            identity = state.peer_identity(key, info)
            best = latest.get(identity)
            if best is None or info["last_seen"] > best[1]["last_seen"]:
                latest[identity] = (key, dict(info))
    return sorted(latest.values(), key=lambda item: (item[1]["name"].lower(), item[0]))


def find_peer(name_or_number: str):
    """Peer key for a 1-based number from /list, or a (case-insensitive) name."""
    items = list_peers()
    try:
        index = int(name_or_number) - 1
    except ValueError:
        index = -1
    if 0 <= index < len(items):
        return items[index][0]
    wanted = name_or_number.casefold()
    return next((key for key, info in items if info["name"].casefold() == wanted), None)


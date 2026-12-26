"""UDP presence discovery.

Three daemon threads run while discovery is started:

    _broadcaster  every broadcast interval: HELLO to each interface's broadcast address
    _listen_loop  receive HELLO / BYEUDP and update state.peers
    _reaper       every REAPER_INTERVAL: drop peers silent for > PEER_TIMEOUT
"""

import ipaddress
import socket
import threading
import time

import psutil

from core import config, protocol
from persistence import settings


class DiscoveryService:
    def __init__(self, state, view=None) -> None:
        self.state = state
        self.view = view
        self._lock = threading.Lock()  # guards the two sockets
        self._stop_event = threading.Event()
        self._sender: socket.socket | None = None
        self._listener: socket.socket | None = None
        self._next_broadcast_at = 0.0

    # ------------------------------------------------------------- Lifecycle
    def start_discovery(self) -> None:
        """Open the sockets and start the three threads (no-op if already started)."""
        with self._lock:
            if self._sender is not None or self._listener is not None:
                return
            self._stop_event.clear()
            with self.state.lock:
                udp_port = self.state.me["udp_port"]
            sender = self._make_socket(broadcast=True)
            listener = self._make_socket(broadcast=False)
            try:
                listener.bind((config.HOST, udp_port))
            except OSError:
                sender.close()
                listener.close()
                raise
            self._sender, self._listener = sender, listener

        for target in (self._broadcaster, self._listen_loop, self._reaper):
            threading.Thread(target=target, name=target.__name__, daemon=True).start()
        self.view.notice(f"Broadcasting presence on UDP port {udp_port}")
        self.view.notice(
            f"Presence interval {config.BROADCAST_INTERVAL:g}s, "
            f"timeout {config.PEER_TIMEOUT:g}s"
        )

    def stop(self) -> None:
        """Stop the threads and close both sockets."""
        self._stop_event.set()
        with self._lock:
            sockets = (self._sender, self._listener)
            self._sender = self._listener = None
        for sock in sockets:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass

    def _running(self) -> bool:
        return not (self.state.shutdown.is_set() or self._stop_event.is_set())

    # --------------------------------------------------------------- Sockets
    @staticmethod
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

    @staticmethod
    def _interface_addresses():
        """Every active non-loopback IPv4 address object on this machine."""
        stats = psutil.net_if_stats()
        for iface_name, addresses in psutil.net_if_addrs().items():
            if iface_name in stats and not stats[iface_name].isup:
                continue
            for address in addresses:
                if address.family == socket.AF_INET and address.address != "127.0.0.1":
                    yield address

    def _broadcast_addresses(self) -> list[str]:
        found = []
        for address in self._interface_addresses():
            bcast = address.broadcast
            # psutil gives no .broadcast on Windows: derive it from IP + netmask.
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
        return found or ["255.255.255.255"]

    def _local_addresses(self) -> set[str]:
        return {a.address for a in self._interface_addresses()} | {"127.0.0.1"}

    # ------------------------------------------------------------ Announcing
    def _send_to_broadcasts(self, sock: socket.socket, message: bytes, udp_port: int) -> None:
        for address in self._broadcast_addresses():
            try:
                sock.sendto(message, (address, udp_port))
            except OSError:  # interface went down, or the OS forbids it
                continue

    def _send_presence(self, sock: socket.socket) -> None:
        with self.state.lock:
            me = self.state.me
            message = protocol.hello(me["name"], me["port"], me["status"])
            udp_port = me["udp_port"]
        self._send_to_broadcasts(sock, message, udp_port)

    def send_presence_now(self) -> None:
        """Announce immediately (e.g. after /status)."""
        with self._lock:
            sock = self._sender
        if sock is not None:
            self._send_presence(sock)

    def announce_quit(self) -> None:
        """Tell everyone we are leaving so they need not wait for PEER_TIMEOUT."""
        with self._lock:
            sock = self._sender
        if not config.SEND_BYEUDP or sock is None:
            return
        with self.state.lock:
            me = self.state.me
            message = protocol.bye_udp(me["name"], me["port"])
            udp_port = me["udp_port"]
        self._send_to_broadcasts(sock, message, udp_port)

    @staticmethod
    def _interval() -> float:
        return max(1.0, float(settings.get("broadcast_interval") or config.BROADCAST_INTERVAL))

    def broadcast_countdown(self) -> tuple[float, float]:
        """(seconds left, cycle length) until the next HELLO."""
        interval = self._interval()
        remaining = max(0.0, self._next_broadcast_at - time.monotonic())
        return min(remaining, interval), interval

    def _broadcaster(self) -> None:
        with self._lock:
            sock = self._sender
        if sock is None:
            return
        while self._running():
            self._send_presence(sock)
            interval = self._interval()
            self._next_broadcast_at = time.monotonic() + interval
            self._stop_event.wait(interval)

    # ------------------------------------------------------------- Receiving
    def _listen_loop(self) -> None:
        with self._lock:
            listener = self._listener
        if listener is None:
            return
        while self._running():
            try:
                data, address = listener.recvfrom(2048)
            except OSError:  # socket closed by stop()
                break
            self._handle_datagram(data, address[0])

    def _handle_datagram(self, data: bytes, ip: str) -> None:
        parsed = protocol.parse_datagram(data)
        if parsed is None:
            return  # malformed or unknown: ignore
        kind, name, port, status = parsed
        if kind == "HELLO":
            self._handle_hello((ip, port), name, status)
        else:
            self._handle_bye((ip, port), name)

    def _handle_hello(self, key, name: str, status: str) -> None:
        local_addresses = self._local_addresses()  # psutil call: outside the lock
        state = self.state
        with state.lock:
            if key[1] == state.me["port"] and key[0] in local_addresses:
                return  # our own broadcast coming back
            previous = state.peers.get(key)
            # A multi-homed peer already known through another IP is not new.
            identity = (name.casefold(), key[1])
            known = previous is not None or any(
                state.peer_identity(k, info) == identity for k, info in state.peers.items()
            )
            state.peers[key] = {"name": name, "status": status, "last_seen": time.time()}

        if not known:
            self.view.notice(f"{name} is online")
        elif previous is not None and previous["status"] != status:
            self.view.notice(f"{name} is now {status}")

    def _handle_bye(self, key, name: str) -> None:
        with self.state.lock:
            removed = self.state.peers.pop(key, None)
        if removed is not None:
            self.view.notice(f"{name} left (BYEUDP)")

    def _reaper(self) -> None:
        """Drop peers not heard from within PEER_TIMEOUT."""
        while self._running():
            self._stop_event.wait(config.REAPER_INTERVAL)
            now = time.time()
            expired = []
            with self.state.lock:
                for key, info in list(self.state.peers.items()):
                    if now - info["last_seen"] > config.PEER_TIMEOUT:
                        expired.append(info["name"])
                        del self.state.peers[key]
            for name in expired:
                self.view.notice(f"{name} went offline")

    # ---------------------------------------------------------------- Lookup
    def list_peers(self) -> list:
        """[(key, info)] sorted by name, one entry per real peer (most recent)."""
        with self.state.lock:
            latest: dict[tuple, tuple] = {}
            for key, info in self.state.peers.items():
                identity = self.state.peer_identity(key, info)
                best = latest.get(identity)
                if best is None or info["last_seen"] > best[1]["last_seen"]:
                    latest[identity] = (key, dict(info))
        return sorted(latest.values(), key=lambda item: (item[1]["name"].lower(), item[0]))

    def find_peer(self, name_or_number: str):
        """Peer key for a 1-based number from /list, or a case-insensitive name."""
        items = self.list_peers()
        try:
            index = int(name_or_number) - 1
        except ValueError:
            index = -1
        if 0 <= index < len(items):
            return items[index][0]
        wanted = name_or_number.casefold()
        return next((k for k, info in items if info["name"].casefold() == wanted), None)

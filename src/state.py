"""Shared state used by every LAN chat thread.

Rules:
* Take `lock` for every read/write of the containers below, and keep the
  critical section short (no sockets, no printing while holding it).
* `shutdown` is set once, by /quit or Ctrl+C; every loop checks it.

Terminology: a *peer key* is `(ip, tcp_port)`.
"""

import threading

try:
    from . import config
except ImportError:
    import config


lock = threading.Lock()
shutdown = threading.Event()

# Our own identity; filled in by lanchat.main() from the command line.
me = {
    "name": "",
    "port": config.TCP_PORT,
    "udp_port": config.UDP_PORT,
    "status": "online",          # "online" | "away"
}

# discovery.py: peer key -> {"name", "status", "last_seen" (epoch seconds)}
peers = {}
# chat.py: peer key -> {"sock": socket, "name": str} for open chat connections
connections = {}
# chat.py: peer key -> ["[name] text", ...] received while that chat was not open
history = {}
# chat.py: peer key -> number of unread messages (cleared by ui.show_history)
unread = {}
# Peer key of the chat that is on screen, or None.
current = None


def peer_identity(key, info) -> tuple:
    """Who a peer *is*, independent of which IP reached us.

    A multi-homed peer broadcasts on every interface, so the same peer shows up
    under several keys; (name, tcp_port) is what they share.
    """
    return (info["name"].casefold(), key[1])

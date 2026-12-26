"""Shared state used by every LAN chat thread.

Rules:
* Take `lock` for every read/write of the containers, and keep the critical
  section short (no sockets, no printing while holding it).
* `shutdown` is set once, by /quit or Ctrl+C; every loop checks it.

A *peer key* is `(ip, tcp_port)`.
"""

import threading

from core import config


class AppState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.shutdown = threading.Event()
        # Our own identity; filled in by lanchat.main() from the command line.
        self.me = {
            "name": "",
            "port": config.TCP_PORT,
            "udp_port": config.UDP_PORT,
            "status": "online",  # "online" | "away"
        }
        self.peers = {}        # key -> {"name", "status", "last_seen"}
        self.connections = {}  # key -> {"sock", "name"}
        self.history = {}      # key -> ["[name] text", ...] received while not open
        self.unread = {}       # key -> unread count
        self.current = None    # key of the chat on screen
        self.multi = set()     # keys ticked for Multi-Peer send
        self.multi_mode = False

    @staticmethod
    def peer_identity(key, info) -> tuple:
        """Who a peer *is*, whichever IP reached us: (name, tcp_port)."""
        return info["name"].casefold(), key[1]


state = AppState()

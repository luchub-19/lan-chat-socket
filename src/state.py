"""Shared state used by the LAN chat threads."""

import threading

try:
    from . import config
except ImportError:
    import config


lock = threading.Lock()
shutdown = threading.Event()

me = {
    "name": "",
    "port": config.TCP_PORT,
    "udp_port": config.UDP_PORT,
    "bcast": config.BROADCAST_ADDR,
    "status": "online",
}
peers = {}
connections = {}
history = {}
unread = {}
current = None

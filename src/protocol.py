import os

try:
    from . import config
except ImportError:
    import config

BYE = "BYE"
STATUSES = ("online", "away")
PURPOSES = ("chat", "file")


# Validation
def valid_name(name: str) -> bool:
    """A display name must fit in one '|'-separated header field."""
    return bool(name) and len(name) <= config.NAME_MAX and "|" not in name and "\n" not in name


def valid_port(port: int) -> bool:
    return 1 <= port <= 65535


def _parse_port(text: str) -> int:
    port = int(text)  # ValueError on garbage
    if not valid_port(port):
        raise ValueError(f"port out of range: {port}")
    return port


def safe_filename(name: str) -> str:
    """Strip any directory part (Windows or POSIX) and '|'; never return ''/'.'/'..'."""
    base = os.path.basename(name.replace("\\", "/")).replace("|", "_").strip()
    return base if base not in ("", ".", "..") else "download"


# UDP
def hello(name: str, port: int, status: str) -> bytes:
    return f"HELLO|{name}|{port}|{status}".encode()


def bye_udp(name: str, port: int) -> bytes:
    return f"BYEUDP|{name}|{port}".encode()


def parse_datagram(data: bytes):
    """Return ("HELLO", name, port, status) or ("BYEUDP", name, port, None).

    Returns None for anything malformed or unknown: UDP is untrusted input and
    must never raise.
    """
    try:
        parts = data.decode().split("|")
        if parts[0] == "HELLO" and len(parts) == 4:
            _, name, port_text, status = parts
            if valid_name(name) and status in STATUSES:
                return "HELLO", name, _parse_port(port_text), status
        elif parts[0] == "BYEUDP" and len(parts) == 3:
            _, name, port_text = parts
            if valid_name(name):
                return "BYEUDP", name, _parse_port(port_text), None
    except ValueError:  # includes UnicodeDecodeError
        pass
    return None


# TCP
def hi(name: str, port: int, purpose: str) -> str:
    return f"HI|{name}|{port}|{purpose}"


def parse_hi(header: str):
    """Return (name, port, purpose); raise ValueError if the handshake is invalid."""
    parts = header.split("|")
    if len(parts) != 4 or parts[0] != "HI" or parts[3] not in PURPOSES:
        raise ValueError("invalid handshake")
    _, name, port_text, purpose = parts
    if not valid_name(name):
        raise ValueError("invalid peer name")
    return name, _parse_port(port_text), purpose


def msg_header(length: int) -> str:
    return f"MSG|{length}"


def parse_msg_length(header: str) -> int:
    """Payload length announced by a 'MSG|<n>' header; ValueError otherwise."""
    kind, _, length = header.partition("|")
    if kind != "MSG" or not (length.isascii() and length.isdigit()):
        raise ValueError("invalid chat frame")
    return int(length)


def file_header(size: int, filename: str) -> str:
    return f"FILE|{size}|{filename}"


def parse_file_header(header: str):
    """Return (size, filename) from 'FILE|<size>|<filename>'; ValueError otherwise."""
    parts = header.split("|", 2)
    if len(parts) != 3 or parts[0] != "FILE" or not (parts[1].isascii() and parts[1].isdigit()):
        raise ValueError("invalid file header")
    return int(parts[1]), parts[2]

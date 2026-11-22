"""UDP broadcast presence — milestone 1 (Khánh).

    python udp_presence.py send   --name Khanh --tcp-port 5000
    python udp_presence.py listen
    # không có mạng / test một máy: thêm --bcast 127.255.255.255 cho bản send

UDP không có kết nối: mỗi sendto() là một gói (datagram) độc lập, có ranh giới
sẵn (khác TCP), có thể mất nhưng không sao vì 3 giây sau lại phát.
"""

import argparse
import socket
import time

INTERVAL = 3.0


def do_send(name: str, tcp_port: int, status: str, bcast: str, udp_port: int) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # Không bật SO_BROADCAST thì sendto() tới địa chỉ broadcast bị hệ điều
    # hành từ chối (PermissionError / EACCES).
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    message = f"HELLO|{name}|{tcp_port}|{status}".encode("utf-8")
    print(f"Broadcasting {message.decode()} to {bcast}:{udp_port} every {INTERVAL:.0f}s")
    try:
        while True:
            sock.sendto(message, (bcast, udp_port))
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()


def do_listen(udp_port: int) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # Để 2 bản listen trên CÙNG một máy cùng bind cổng 9999. Phải đặt TRƯỚC bind().
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):   # Linux/macOS cần thêm cái này; Windows không có
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    sock.bind(("", udp_port))             # "" = mọi interface, nhận được gói broadcast
    print(f"Listening for HELLO on UDP port {udp_port} (Ctrl+C to stop)")
    try:
        while True:
            data, (ip, port) = sock.recvfrom(2048)   # một recvfrom = đúng một datagram
            parts = data.decode("utf-8", errors="replace").split("|")
            if len(parts) == 4 and parts[0] == "HELLO":
                _, name, tcp_port, status = parts
                print(f"{time.strftime('%H:%M:%S')}  {name} at {ip}:{tcp_port} is {status}")
            else:
                print(f"Ignored packet from {ip}:{port}: {data!r}")
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="UDP broadcast presence (HELLO)")
    parser.add_argument("mode", choices=["send", "listen"])
    parser.add_argument("--name", default="Khanh")
    parser.add_argument("--tcp-port", type=int, default=5000)
    parser.add_argument("--status", choices=["online", "away"], default="online")
    parser.add_argument("--bcast", default="255.255.255.255")
    parser.add_argument("--udp-port", type=int, default=9999)
    args = parser.parse_args()

    if args.mode == "send":
        do_send(args.name, args.tcp_port, args.status, args.bcast, args.udp_port)
    else:
        do_listen(args.udp_port)


if __name__ == "__main__":
    main()

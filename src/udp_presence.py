"""UDP presence broadcaster and listener."""

import argparse
import socket
import time

UDP_PORT = 9999
INTERVAL = 3.0


def make_socket(bcast: str) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except OSError:
            pass
    if bcast:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    return sock


def do_send(
    name: str,
    tcp_port: int,
    status: str,
    bcast: str,
    udp_port: int,
    count: int = 0,
) -> None:
    sock = make_socket(bcast)
    message = f"HELLO|{name}|{tcp_port}|{status}"
    print(
        f"[*] broadcasting '{message}' every {INTERVAL:.0f}s "
        f"to {bcast}:{udp_port}",
        flush=True,
    )
    sent = 0
    try:
        while True:
            sock.sendto(message.encode(), (bcast, udp_port))
            sent += 1
            print(f"[>] {time.strftime('%H:%M:%S')} broadcast sent", flush=True)
            if count and sent >= count:
                break
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print("\n[*] stopped broadcasting", flush=True)
    finally:
        sock.close()


def do_listen(bcast: str, udp_port: int) -> None:
    sock = make_socket(bcast)
    sock.bind(("", udp_port))
    print(f"[*] listening for HELLO on UDP port {udp_port}", flush=True)
    try:
        while True:
            data, addr = sock.recvfrom(2048)
            try:
                text = data.decode()
                parts = text.split("|")
                if len(parts) != 4 or parts[0] != "HELLO":
                    print(f"[!] invalid packet from {addr[0]}: {text!r}", flush=True)
                    continue
                _, name, tcp_port, status = parts
                tcp_port = int(tcp_port)
                print(
                    f"[<] {time.strftime('%H:%M:%S')} {name} "
                    f"{addr[0]}:{tcp_port} {status}",
                    flush=True,
                )
            except (UnicodeDecodeError, ValueError) as exc:
                print(f"[!] invalid packet from {addr[0]}: {exc}", flush=True)
    except KeyboardInterrupt:
        print("\n[*] stopped listening", flush=True)
    finally:
        sock.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="UDP presence broadcaster/listener")
    parser.add_argument("mode", choices=["send", "listen"])
    parser.add_argument("--name", default="Peer")
    parser.add_argument("--tcp-port", type=int, default=5000)
    parser.add_argument("--status", default="online", choices=["online", "away"])
    parser.add_argument("--udp-port", type=int, default=UDP_PORT)
    parser.add_argument("--bcast", default="255.255.255.255")
    parser.add_argument("--count", type=int, default=0)
    args = parser.parse_args()

    if args.mode == "send":
        do_send(
            args.name,
            args.tcp_port,
            args.status,
            args.bcast,
            args.udp_port,
            args.count,
        )
    else:
        do_listen(args.bcast, args.udp_port)


if __name__ == "__main__":
    main()

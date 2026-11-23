"""Demo/test tool: UDP presence broadcaster and listener (not used by lanchat).

    python udp_presence.py send   --name An --tcp-port 5000
    python udp_presence.py listen
"""

import argparse
import time

try:
    from . import config, protocol
    from .discovery import make_socket
except ImportError:
    import config
    import protocol
    from discovery import make_socket

def do_send(name: str, tcp_port: int, status: str, bcast: str, udp_port: int, count: int) -> None:
    sock = make_socket(broadcast=True)
    message = protocol.hello(name, tcp_port, status)
    print(
        f"[*] broadcasting {message.decode()!r} every {config.BROADCAST_INTERVAL:.0f}s "
        f"to {bcast}:{udp_port}",
        flush=True,
    )
    sent = 0
    try:
        while True:
            sock.sendto(message, (bcast, udp_port))
            sent += 1
            print(f"[>] {time.strftime('%H:%M:%S')} broadcast sent", flush=True)
            if count and sent >= count:
                break
            time.sleep(config.BROADCAST_INTERVAL)
    except KeyboardInterrupt:
        print("\n[*] stopped broadcasting", flush=True)
    finally:
        sock.close()


def do_listen(udp_port: int) -> None:
    sock = make_socket(broadcast=False)
    sock.bind(("", udp_port))
    print(f"[*] listening for HELLO on UDP port {udp_port}", flush=True)
    try:
        while True:
            data, addr = sock.recvfrom(2048)
            parsed = protocol.parse_datagram(data)
            if parsed is None:
                print(f"[!] invalid packet from {addr[0]}: {data!r}", flush=True)
                continue
            kind, name, port, status = parsed
            print(
                f"[<] {time.strftime('%H:%M:%S')} {kind} {name} {addr[0]}:{port} {status or ''}",
                flush=True,
            )
    except KeyboardInterrupt:
        print("\n[*] stopped listening", flush=True)
    finally:
        sock.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="UDP presence broadcaster/listener")
    parser.add_argument("mode", choices=["send", "listen"])
    parser.add_argument("--name", default="Peer")
    parser.add_argument("--tcp-port", type=int, default=config.TCP_PORT)
    parser.add_argument("--status", default="online", choices=protocol.STATUSES)
    parser.add_argument("--udp-port", type=int, default=config.UDP_PORT)
    parser.add_argument("--bcast", default="255.255.255.255")
    parser.add_argument("--count", type=int, default=0, help="stop after N packets (0 = forever)")
    args = parser.parse_args()

    if args.mode == "send":
        do_send(args.name, args.tcp_port, args.status, args.bcast, args.udp_port, args.count)
    else:
        do_listen(args.udp_port)


if __name__ == "__main__":
    main()

"""TCP echo client using length-aware framing."""

import argparse
import socket

try:
    from .framing import ConnectionClosed, recv_exact, recv_line, send_frame
except ImportError:
    from framing import ConnectionClosed, recv_exact, recv_line, send_frame


def receive_echo(sock: socket.socket) -> None:
    header = recv_line(sock)
    parts = header.split("|")
    if len(parts) != 2 or parts[0] != "MSG" or not parts[1].isdigit():
        print(f"[!] unexpected server frame: {header!r}")
        return

    data = recv_exact(sock, int(parts[1]))
    text = data.decode("replace")
    print(f"[server] {text}")


def main() -> None:
    parser = argparse.ArgumentParser(description="TCP framing echo client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--once", metavar="TEXT", help="send one text and exit")
    args = parser.parse_args()

    sock = socket.create_connection((args.host, args.port), timeout=5)
    print(f"[*] connected to {args.host}:{args.port}", flush=True)
    once = args.once
    try:
        while True:
            if once is not None:
                line, once = once, None
            else:
                try:
                    line = input("> ")
                except EOFError:
                    break
            if not line:
                continue

            data = line.encode()
            send_frame(sock, f"MSG|{len(data)}", data)
            receive_echo(sock)
            if args.once is not None and once is None:
                break
    except KeyboardInterrupt:
        print("\n[*] stopped by user", flush=True)
    except ConnectionClosed:
        print("[!] server closed the connection", flush=True)
    finally:
        sock.close()


if __name__ == "__main__":
    main()

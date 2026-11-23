"""Demo/test tool: TCP echo client using length-aware framing (not used by lanchat)."""

import argparse
import socket

try:
    from .framing import ConnectionClosed, recv_exact, recv_line, send_frame
    from .protocol import msg_header, parse_msg_length
except ImportError:
    from framing import ConnectionClosed, recv_exact, recv_line, send_frame
    from protocol import msg_header, parse_msg_length


def send_and_print_echo(sock: socket.socket, line: str) -> None:
    data = line.encode()
    send_frame(sock, msg_header(len(data)), data)
    try:
        echo = recv_exact(sock, parse_msg_length(recv_line(sock)))
    except ValueError as exc:
        print(f"[!] unexpected server frame: {exc}")
        return
    print(f"[server] {echo.decode(errors='replace')}")


def main() -> None:
    parser = argparse.ArgumentParser(description="TCP framing echo client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--once", metavar="TEXT", help="send one text and exit")
    args = parser.parse_args()

    sock = socket.create_connection((args.host, args.port), timeout=5)
    print(f"[*] connected to {args.host}:{args.port}", flush=True)
    try:
        if args.once is not None:
            send_and_print_echo(sock, args.once)
            return
        while True:
            try:
                line = input("> ")
            except EOFError:
                break
            if line:
                send_and_print_echo(sock, line)
    except KeyboardInterrupt:
        print("\n[*] stopped by user", flush=True)
    except ConnectionClosed:
        print("[!] server closed the connection", flush=True)
    finally:
        sock.close()


if __name__ == "__main__":
    main()

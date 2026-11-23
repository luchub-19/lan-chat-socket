"""Demo/test tool: TCP echo server using length-aware framing (not used by lanchat)."""

import argparse
import socket
import threading

try:
    from .framing import ConnectionClosed, recv_exact, recv_line, send_frame
    from .protocol import msg_header, parse_msg_length
except ImportError:
    from framing import ConnectionClosed, recv_exact, recv_line, send_frame
    from protocol import msg_header, parse_msg_length


def handle_client(conn: socket.socket, addr) -> None:
    who = f"{addr[0]}:{addr[1]}"
    print(f"[+] {who} connected", flush=True)
    try:
        while True:
            length = parse_msg_length(recv_line(conn))
            data = recv_exact(conn, length)
            print(f"[{who}] received {len(data)} bytes", flush=True)
            send_frame(conn, msg_header(len(data)), data)
    except ConnectionClosed:
        print(f"[-] {who} disconnected", flush=True)
    except (OSError, ValueError) as exc:
        print(f"[!] {who} error: {exc}", flush=True)
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="TCP framing echo server")
    parser.add_argument("--host", default="", help="address to bind")
    parser.add_argument("--port", type=int, default=5000, help="TCP port")
    args = parser.parse_args()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server.bind((args.host, args.port))
        server.listen()
        print(f"[*] TCP server listening on {args.host or '0.0.0.0'}:{args.port}", flush=True)
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        print("\n[*] server stopped", flush=True)
    except OSError as exc:
        print(f"[!] cannot start TCP server: {exc}", flush=True)
    finally:
        server.close()


if __name__ == "__main__":
    main()

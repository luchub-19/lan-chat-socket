"""TCP echo server using length-aware framing."""

import argparse
import socket
import threading

try:
    from .framing import ConnectionClosed, recv_exact, recv_line, send_frame
except ImportError:
    from framing import ConnectionClosed, recv_exact, recv_line, send_frame


def handle_client(conn: socket.socket, addr) -> None:
    print(f"[+] {addr[0]}:{addr[1]} connected", flush=True)
    try:
        while True:
            header = recv_line(conn)
            parts = header.split("|")
            if len(parts) != 2 or parts[0] != "MSG" or not parts[1].isdigit():
                print(f"[!] invalid header: {header!r}", flush=True)
                return

            length = int(parts[1])
            data = recv_exact(conn, length)
            print(
                f"[{addr[0]}:{addr[1]}] received {len(data)} bytes "
                f"(header length {length})",
                flush=True,
            )
            send_frame(conn, f"MSG|{len(data)}", data)
    except ConnectionClosed:
        print(f"[-] {addr[0]}:{addr[1]} disconnected", flush=True)
    except (OSError, ValueError) as exc:
        print(f"[!] {addr[0]}:{addr[1]} error: {exc}", flush=True)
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
        print(
            f"[*] TCP server listening on {args.host or '0.0.0.0'}:{args.port}",
            flush=True,
        )
        while True:
            conn, addr = server.accept()
            thread = threading.Thread(
                target=handle_client, args=(conn, addr), daemon=True
            )
            thread.start()
    except KeyboardInterrupt:
        print("\n[*] server stopped", flush=True)
    except OSError as exc:
        print(f"[!] cannot start TCP server: {exc}", flush=True)
    finally:
        server.close()


if __name__ == "__main__":
    main()

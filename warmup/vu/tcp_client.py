"""
TCP echo client có framing — Milestone 1, Đỗ Tấn Hoàng Vũ.

Mỗi dòng gõ vào được gửi thành một frame MSG|<độ dài byte>, rồi đọc frame echo
server trả về. Chạy: py warmup/vu/tcp_client.py --host 127.0.0.1 --port 5000
Thoát: gõ Ctrl+D (Linux/macOS) hoặc Ctrl+Z rồi Enter (Windows), hoặc Ctrl+C.
"""

import argparse
import socket

from framing import ConnectionClosed, recv_exact, recv_line, send_frame


def receive_echo(sock: socket.socket) -> None:
    header = recv_line(sock)
    parts = header.split("|")
    if len(parts) != 2 or parts[0] != "MSG" or not parts[1].isdigit():
        print(f"[!] server trả frame lạ: {header!r}")
        return
    data = recv_exact(sock, int(parts[1]))
    text = data.decode("utf-8", "replace")
    if len(text) > 200:                       # tin dài: in độ dài, đừng spam màn hình
        text = text[:60] + f"... ({len(data)} byte)"
    print(f"[server] {len(data)} byte: {text}")


def main() -> None:
    ap = argparse.ArgumentParser(description="TCP echo client có framing")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument(
        "--once",
        metavar="TEXT",
        help="gửi đúng một chuỗi rồi thoát (dùng cho test tự động)",
    )
    args = ap.parse_args()

    sock = socket.create_connection((args.host, args.port), timeout=5)
    print(f"[*] đã kết nối {args.host}:{args.port}", flush=True)
    once = args.once
    try:
        while True:
            if once is not None:
                line, once = once, None
            else:
                try:
                    line = input("> ")           # chờ người dùng gõ
                except EOFError:
                    break
            if not line:
                continue
            data = line.encode("utf-8")          # độ dài tính bằng BYTE
            send_frame(sock, f"MSG|{len(data)}", data)
            receive_echo(sock)
            if once is None and args.once is not None:
                break                            # chế độ --once: gửi 1 lần rồi thoát
    except KeyboardInterrupt:
        print("\n[*] ngắt bởi người dùng", flush=True)
    except ConnectionClosed:
        print("[!] server đã đóng kết nối", flush=True)
    finally:
        sock.close()


if __name__ == "__main__":
    main()

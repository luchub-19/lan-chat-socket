"""
TCP echo server có framing — Milestone 1, Đỗ Tấn Hoàng Vũ.

Mỗi client một thread: accept() trả về một socket riêng cho kết nối đó, nên
nhiều client nói chuyện song song, không ai phải chờ ai.
Chạy: py warmup/vu/tcp_server.py --port 5000
"""

import argparse
import socket
import threading

from framing import ConnectionClosed, recv_exact, recv_line, send_frame


def handle_client(conn: socket.socket, addr) -> None:
    """Đọc frame MSG|<len> + payload, in độ dài byte, gửi trả lại y nguyên."""
    print(f"[+] {addr[0]}:{addr[1]} đã kết nối", flush=True)
    try:
        while True:
            header = recv_line(conn)                  # chờ frame tiếp theo
            parts = header.split("|")
            if len(parts) != 2 or parts[0] != "MSG" or not parts[1].isdigit():
                print(f"[!] header sai định dạng: {header!r}", flush=True)
                return
            length = int(parts[1])
            data = recv_exact(conn, length)
            print(
                f"[{addr[0]}:{addr[1]}] nhận {len(data)} byte "
                f"(header ghi {length}): {data[:40]!r}",
                flush=True,
            )
            send_frame(conn, f"MSG|{len(data)}", data)  # echo lại
    except ConnectionClosed:
        print(f"[-] {addr[0]}:{addr[1]} ngắt kết nối", flush=True)
    except OSError as exc:
        print(f"[-] {addr[0]}:{addr[1]} lỗi socket: {exc}", flush=True)
    finally:
        conn.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="TCP echo server có framing")
    ap.add_argument("--host", default="", help="địa chỉ bind (mặc định: mọi interface)")
    ap.add_argument("--port", type=int, default=5000, help="cổng TCP (mặc định 5000)")
    args = ap.parse_args()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(5)
    print(f"[*] TCP server đang nghe ở {args.host or '0.0.0.0'}:{args.port}", flush=True)
    print("[*] Ctrl+C để thoát", flush=True)

    try:
        while True:
            conn, addr = srv.accept()                 # chờ kết nối mới
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        print("\n[*] server dừng", flush=True)
    finally:
        srv.close()


if __name__ == "__main__":
    main()

"""TCP echo server có framing — milestone 1 (Khánh).

    python tcp_server.py --port 6000

Mỗi client một thread: accept() trả về một socket MỚI riêng cho client đó,
còn socket lắng nghe tiếp tục accept() người khác. Nếu xử lý client ngay trong
vòng accept thì client thứ hai phải chờ client đầu thoát.
"""

import argparse
import socket
import threading

from framing import ConnectionClosed, recv_exact, recv_line, send_frame

print_lock = threading.Lock()   # nhiều thread cùng print -> chữ có thể chen nhau


def log(text: str) -> None:
    with print_lock:
        print(text, flush=True)


def handle_client(conn: socket.socket, addr) -> None:
    who = f"{addr[0]}:{addr[1]}"
    log(f"[+] {who} connected")
    try:
        while True:
            header = recv_line(conn)
            kind, _, length = header.partition("|")
            if kind != "MSG" or not length.isdigit():
                log(f"[!] {who} sent a bad header: {header!r}")
                break
            payload = recv_exact(conn, int(length))
            text = payload.decode("utf-8")
            preview = text if len(text) <= 60 else text[:60] + "..."
            log(f"[{who}] {len(payload)} bytes / {len(text)} chars: {preview}")
            send_frame(conn, f"MSG|{len(payload)}", payload)   # echo y nguyên
    except ConnectionClosed:
        log(f"[-] {who} disconnected")
    except (OSError, ValueError, UnicodeError) as exc:
        # Ctrl+C / kill client đột ngột thường ra ConnectionResetError (RST),
        # không phải b"". Bắt ở đây để CHỈ thread này kết thúc, server vẫn chạy.
        log(f"[-] {who} dropped: {exc}")
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="TCP echo server with framing")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=6000)
    args = parser.parse_args()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Tắt server rồi bật lại ngay: cổng cũ còn TIME_WAIT -> bind lỗi
    # "Address already in use". SO_REUSEADDR (Linux) cho bind lại ngay.
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((args.host, args.port))
    server.listen()
    log(f"Echo server listening on {args.host}:{args.port} (Ctrl+C to stop)")
    try:
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        log("Stopping server")
    finally:
        server.close()


if __name__ == "__main__":
    main()

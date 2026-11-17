"""
UDP presence — Milestone 1, Đỗ Tấn Hoàng Vũ.

Mỗi peer phát HELLO|<name>|<tcp_port>|<status> mỗi 3 giây lên địa chỉ broadcast.
Datagram là đơn vị độc lập: mỗi lần recvfrom() nhận đúng một gói, nên UDP không
cần framing như TCP. Mất một gói cũng không sao — 3 giây sau phát lại.

Chạy:
    py warmup/vu/udp_presence.py send   --name Vu --tcp-port 5000
    py warmup/vu/udp_presence.py listen
    # test trên 1 máy không có mạng: thêm --bcast 127.255.255.255
"""

import argparse
import socket
import time

UDP_PORT = 9999
INTERVAL = 3.0


def make_socket(bcast: str) -> socket.socket:
    """Socket UDP dùng chung cho send/listen.

    SO_REUSEADDR/SO_REUSEPORT phải bật TRƯỚC bind() thì nhiều bản mới cùng
    nghe được cổng 9999 trên một máy (bắt buộc khi test nhiều instance).
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):          # Linux/macOS; Windows không có
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except OSError:
            pass
    if bcast:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    return s


def do_send(
    name: str, tcp_port: int, status: str, bcast: str, udp_port: int, count: int
) -> None:
    sock = make_socket(bcast)
    msg = f"HELLO|{name}|{tcp_port}|{status}"
    print(f"[*] phát '{msg}' mỗi {INTERVAL:.0f}s tới {bcast}:{udp_port}", flush=True)
    sent = 0
    try:
        while True:
            sock.sendto(msg.encode("utf-8"), (bcast, udp_port))
            sent += 1
            print(f"[>] {time.strftime('%H:%M:%S')} đã phát", flush=True)
            if count and sent >= count:          # --count 1: dùng cho test tự động
                break
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print("\n[*] dừng phát", flush=True)
    finally:
        sock.close()


def do_listen(bcast: str, udp_port: int) -> None:
    sock = make_socket(bcast)
    sock.bind(("", udp_port))                    # "" = mọi interface
    print(f"[*] nghe HELLO trên cổng UDP {udp_port}", flush=True)
    try:
        while True:
            data, addr = sock.recvfrom(2048)     # 1 gói = 1 datagram
            try:
                text = data.decode("utf-8")
                parts = text.split("|")
                if len(parts) != 4 or parts[0] != "HELLO":
                    print(f"[!] gói lạ từ {addr[0]}: {text!r}", flush=True)
                    continue
                _, name, tcp_port, status = parts
                print(
                    f"[<] {time.strftime('%H:%M:%S')} {name:12s} "
                    f"{addr[0]}:{tcp_port:<5s} {status}",
                    flush=True,
                )
            except (UnicodeDecodeError, ValueError) as exc:
                print(f"[!] bỏ gói hỏng từ {addr[0]}: {exc}", flush=True)
    except KeyboardInterrupt:
        print("\n[*] dừng nghe", flush=True)
    finally:
        sock.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="UDP presence: phát/nhận HELLO")
    ap.add_argument("mode", choices=["send", "listen"])
    ap.add_argument("--name", default="Vu", help="tên hiển thị khi send")
    ap.add_argument("--tcp-port", type=int, default=5000)
    ap.add_argument("--status", default="online", choices=["online", "away"])
    ap.add_argument("--udp-port", type=int, default=UDP_PORT)
    ap.add_argument(
        "--bcast",
        default="255.255.255.255",
        help="255.255.255.255 khi có LAN; 127.255.255.255 khi test 1 máy",
    )
    ap.add_argument(
        "--count", type=int, default=0, help="số gói cần phát rồi thoát (0 = vô hạn)"
    )
    args = ap.parse_args()

    if args.mode == "send":
        do_send(
            args.name, args.tcp_port, args.status, args.bcast, args.udp_port, args.count
        )
    else:
        do_listen(args.bcast, args.udp_port)


if __name__ == "__main__":
    main()

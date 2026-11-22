"""TCP echo client — milestone 1 (Khánh).

    python tcp_client.py --port 6000
    python tcp_client.py --port 6000 --long 200000   # test "Tin rất dài"

Mỗi dòng gõ vào gửi thành một frame MSG|<số byte>, rồi chờ server echo lại.
"""

import argparse
import socket

from framing import ConnectionClosed, recv_msg, send_msg


def main() -> None:
    parser = argparse.ArgumentParser(description="TCP echo client with framing")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=6000)
    parser.add_argument("--long", type=int, metavar="N",
                        help="send one message of N 'a' characters, then exit")
    args = parser.parse_args()

    # create_connection = socket() + connect(); đây là lúc bắt tay 3 bước (SYN, SYN-ACK, ACK).
    try:
        sock = socket.create_connection((args.host, args.port), timeout=5)
    except OSError as exc:
        print(f"Cannot connect to {args.host}:{args.port}: {exc}")
        return
    sock.settimeout(None)   # timeout chỉ dùng cho lúc kết nối; sau đó chờ echo bao lâu cũng được

    try:
        if args.long:
            send_msg(sock, "a" * args.long)
            reply = recv_msg(sock)
            print(f"Sent {args.long} bytes, got back {len(reply)} bytes")
            return

        print(f"Connected to {args.host}:{args.port}. Type a line to send, Ctrl+C to quit.")
        while True:
            line = input("> ")
            send_msg(sock, line)
            reply = recv_msg(sock)
            print(f"echo ({len(reply.encode())} bytes / {len(reply)} chars): {reply}")
    except (KeyboardInterrupt, EOFError):
        print()
    except ConnectionClosed:
        print("Server closed the connection")
    except OSError as exc:
        print(f"Connection error: {exc}")
    finally:
        sock.close()


if __name__ == "__main__":
    main()

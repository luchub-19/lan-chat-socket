"""
Framing cho TCP — Milestone 1, Đỗ Tấn Hoàng Vũ.

Vì sao cần file này: TCP là một dòng byte liên tục, không có ranh giới tin nhắn.
Gửi "hello" rồi "hi", bên kia có thể nhận "hellohi" dính liền, hoặc "hel" rồi
"lohi". Vì vậy mỗi tin được đóng gói thành: header một dòng kết thúc bằng '\n',
sau đó (nếu có) là payload đúng N byte. N nhận được từ header nên bên nhận biết
chính xác phải đọc thêm bao nhiêu byte.

Ba hàm dùng chung:
    send_frame(sock, header, payload)  -> gửi header + payload
    recv_line(sock)                    -> đọc header đến '\n'
    recv_exact(sock, n)                -> đọc đúng n byte payload
"""

import socket


class ConnectionClosed(Exception):
    """Bên kia đã đóng kết nối (recv() trả về b'')."""


def send_frame(sock: socket.socket, header: str, payload: bytes = b"") -> None:
    """Gửi 1 frame. header không được chứa '\\n' vì '\\n' là ranh giới header."""
    if "\n" in header:
        raise ValueError("header không được chứa ký tự xuống dòng")
    # sendall: tự lặp đến khi gửi hết. send() có thể chỉ gửi được một phần.
    sock.sendall(header.encode("utf-8") + b"\n" + payload)


def recv_line(sock: socket.socket) -> str:
    """Đọc header: đọc từng byte đến khi gặp '\\n'.

    Đọc từng byte (không phải recv(1024)) để không đọc lố sang phần payload
    của frame sau. Header ngắn nên tốc độ không đáng kể.
    """
    buf = bytearray()
    while True:
        ch = sock.recv(1)
        if ch == b"":
            raise ConnectionClosed("kết nối đã đóng khi đang đọc header")
        if ch == b"\n":
            text = bytes(buf).decode("utf-8", errors="replace")
            return text.rstrip("\r")          # tha cho client gửi kiểu CRLF
        buf += ch
        if len(buf) > 1024:
            raise ValueError("header quá dài (> 1024 byte)")


def recv_exact(sock: socket.socket, n: int) -> bytes:
    """Đọc đúng n byte. recv(n) KHÔNG chắc trả về n byte, nên phải lặp."""
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if chunk == b"":
            raise ConnectionClosed(
                f"kết nối đã đóng khi mới nhận {len(buf)}/{n} byte"
            )
        buf += chunk
    return bytes(buf)


def demo() -> None:
    """Tự kiểm tra bằng socketpair, chạy: py warmup/vu/framing.py"""
    a, b = socket.socketpair()

    # 1) Tiếng Việt: 7 ký tự nhưng 9 byte UTF-8 -> độ dài phải tính bằng byte.
    text = "Chào Vũ"
    data = text.encode("utf-8")
    assert (len(text), len(data)) == (7, 9), f"byte != ký tự: {len(text)}/{len(data)}"

    # 2) Gửi tiếng Việt + tin 200 000 byte để chắc chắn recv_exact lặp đúng.
    for payload in (data, b"a" * 200_000):
        send_frame(a, f"MSG|{len(payload)}", payload)
        header = recv_line(b)
        kind, length = header.split("|")
        assert kind == "MSG"
        got = recv_exact(b, int(length))
        assert got == payload, "dữ liệu nhận không khớp"
        assert len(got) == len(payload)

    # 3) Bên kia đóng -> recv_exact phải ném ConnectionClosed, không treo.
    a.close()
    try:
        recv_exact(b, 10)
        raise AssertionError("đáng lẽ phải ném ConnectionClosed")
    except ConnectionClosed:
        pass

    b.close()
    print("framing.py: demo OK (UTF-8, 200000 byte, đóng kết nối)")


if __name__ == "__main__":
    demo()

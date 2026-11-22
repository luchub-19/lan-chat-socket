"""Framing cho TCP — milestone 1 (Khánh).

TCP là DÒNG BYTE, không có ranh giới tin nhắn: gửi "hello" rồi "hi" thì bên kia
có thể nhận "hellohi" một lần, hoặc "hel" rồi "lohi". Nên mỗi frame có dạng:

    <header>\\n<payload: đúng N byte>

- header: text UTF-8, các trường cách nhau bằng '|', tối đa 1024 byte.
- N nằm trong header (ví dụ MSG|32) và luôn tính bằng BYTE, không phải ký tự.

Chạy `python framing.py` để tự kiểm tra (không cần mạng thật, dùng socketpair).
"""

import socket

HEADER_MAX = 1024


class ConnectionClosed(Exception):
    """Bên kia đóng kết nối (recv trả về b"") khi mình còn đang đọc dở."""


def send_frame(sock: socket.socket, header: str, payload: bytes = b"") -> None:
    """Gửi một frame: header + '\\n' + payload.

    Dùng sendall() chứ không phải send(): send() có thể chỉ gửi được MỘT PHẦN
    dữ liệu và trả về số byte đã gửi; sendall() tự lặp cho tới khi gửi hết.
    """
    if "\n" in header:
        raise ValueError("header must not contain a newline")
    data = header.encode("utf-8")
    if len(data) > HEADER_MAX:
        raise ValueError(f"header too long ({len(data)} > {HEADER_MAX} bytes)")
    sock.sendall(data + b"\n" + payload)


def recv_line(sock: socket.socket) -> str:
    """Đọc header: từng byte một cho tới '\\n'.

    Vì sao không recv(1024)? Một lần recv có thể lấy luôn cả payload (thậm chí
    frame sau) -> phần đọc lố bị mất. Đọc từng byte thì dừng đúng ở '\\n'.
    Header ngắn nên chậm hơn không đáng kể.
    """
    buf = bytearray()
    while True:
        b = sock.recv(1)
        if b == b"":
            raise ConnectionClosed("closed while reading header")
        if b == b"\n":
            # Giải mã SAU khi đủ cả dòng: một ký tự tiếng Việt là 2-3 byte,
            # giải mã từng byte riêng sẽ lỗi.
            return buf.decode("utf-8")
        buf += b
        if len(buf) > HEADER_MAX:
            raise ValueError("header too long")


def recv_exact(sock: socket.socket, n: int) -> bytes:
    """Đọc ĐÚNG n byte.

    recv(n) chỉ hứa trả về TỐI ĐA n byte (có gì trong buffer nhận thì trả
    nấy), nên phải gọi lặp lại và nối các mảnh tới khi đủ. recv trả b"" nghĩa
    là bên kia đã đóng -> nếu chưa đủ thì đó là lỗi, ném ConnectionClosed
    (nếu không kiểm tra, vòng lặp sẽ quay mãi vì b"" không bao giờ làm đủ n).
    """
    if n < 0:
        raise ValueError("n must not be negative")
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(min(n - len(buf), 65536))
        if chunk == b"":
            raise ConnectionClosed(f"closed after {len(buf)}/{n} bytes")
        buf += chunk
    return bytes(buf)


def send_msg(sock: socket.socket, text: str) -> None:
    """Tiện ích: gửi frame MSG|<số byte> + nội dung UTF-8."""
    data = text.encode("utf-8")
    send_frame(sock, f"MSG|{len(data)}", data)


def recv_msg(sock: socket.socket) -> str:
    """Tiện ích: đọc một frame MSG và trả về nội dung."""
    header = recv_line(sock)
    kind, _, length = header.partition("|")
    if kind != "MSG" or not length.isdigit():
        raise ValueError(f"unexpected frame: {header!r}")
    return recv_exact(sock, int(length)).decode("utf-8")


if __name__ == "__main__":
    # Tự kiểm tra: socketpair cho hai đầu một kết nối nối sẵn với nhau.
    a, b = socket.socketpair()
    viet = "Chào Vũ, đồ án xong chưa?"
    send_msg(a, viet)
    send_msg(a, "a" * 200_000)            # tin dài hơn hẳn buffer của một lần recv
    send_msg(a, "")                        # tin rỗng: MSG|0
    assert recv_msg(b) == viet
    assert len(recv_msg(b)) == 200_000
    assert recv_msg(b) == ""
    print(f"'{viet}': {len(viet)} chars, {len(viet.encode())} bytes")

    send_frame(a, "MSG|10", b"abc")        # hứa 10 byte nhưng chỉ gửi 3 rồi đóng
    a.close()
    assert recv_line(b) == "MSG|10"
    try:
        recv_exact(b, 10)
    except ConnectionClosed as exc:
        print(f"closed mid-payload -> ConnectionClosed: {exc}")
    b.close()
    print("self-test OK")

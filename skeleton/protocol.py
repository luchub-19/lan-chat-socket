"""
Đóng gói / đọc frame TCP — owner: Khánh.

Bản giao việc, chỉ tham khảo — module thật là src/framing.py (đặc tả cũ gọi là
protocol.py), không copy đè. Nền ban đầu là `framing.py` của Vũ trong `warmup/vu/`.

Frame = header một dòng kết thúc bằng '\\n', sau đó (nếu có) đúng N byte payload.
    HI|<name>|<tcp_port>|<purpose>    purpose = chat | file
    MSG|<len>                        payload = len byte UTF-8
    FILE|<size>|<filename>           payload = size byte nội dung file
    BYE                              không payload

Bẫy: độ dài luôn tính bằng BYTE (`len(text.encode("utf-8"))`), không phải ký tự;
header dài quá config.HEADER_MAX (1024 byte) là lỗi giao thức.
"""

import socket

try:
    from . import config
except ImportError:
    import config


class ConnectionClosed(Exception):
    """Bên kia đã đóng kết nối (recv() trả về b'')."""

    # code-here
    # TODO(Khánh): giữ nguyên class rỗng này (chỉ cần kế thừa Exception)


def send_frame(sock: socket.socket, header: str, payload: bytes = b"") -> None:
    """Gửi 1 frame: header + '\\n' + payload (nếu có)."""
    # code-here
    # TODO(Khánh):
    #   - chặn header chứa '\n' (ValueError)
    #   - dùng sock.sendall() chứ không phải send() (send() có thể gửi thiếu)
    #   - encode UTF-8
    raise NotImplementedError("protocol.send_frame")


def recv_line(sock: socket.socket) -> str:
    """Đọc header đến '\\n' (header ngắn nên đọc từng byte để không lố payload)."""
    # code-here
    # TODO(Khánh):
    #   - recv(1) từng byte; b'' -> raise ConnectionClosed
    #   - gặp '\n' thì decode UTF-8, bỏ '\r' nếu client gửi CRLF
    #   - dài hơn config.HEADER_MAX -> ValueError
    raise NotImplementedError("protocol.recv_line")


def recv_exact(sock: socket.socket, n: int) -> bytes:
    """Đọc đúng n byte: recv(n) không hứa trả đủ n nên phải lặp."""
    # code-here
    # TODO(Khánh):
    #   - buffer rỗng; lặp recv(n - đã có); b'' -> raise ConnectionClosed
    #   - trả về đủ n byte
    raise NotImplementedError("protocol.recv_exact")


def demo() -> None:
    """Self-check tối thiểu cho các hàm framing (tham khảo khi viết test)."""
    # code-here
    # TODO(Khánh): assert 3 điều sau bằng socketpair:
    #   - "Chào Vũ" (7 ký tự, 9 byte) gửi/nhận y nguyên
    #   - payload 200_000 byte nhận đủ
    #   - bên kia đóng -> recv_exact ném ConnectionClosed
    pass

"""
TCP chat — owner: Khánh.

Bản giao việc, chỉ tham khảo — module thật ở src/chat.py, không copy đè. Hợp đồng hàm chi tiết ở
docs/khung-ung-dung.md mục 4; các module khác đang gọi đúng các hàm dưới đây.

Thread: `tcp-acceptor` chờ accept(), mỗi kết nối một `tcp-receiver`.
Mọi thao tác lên state qua state.lock; KHÔNG gọi send()/recv()/ui.show() khi
đang giữ lock.

Luồng /chat (2 chiều):
  A connect tới (ip, tcp_port) của B -> A gửi HI|A|port|chat
  -> B's receiver đọc HI, trả HI|B|port|chat, đăng ký connections[(ip_A, port_A)]
  -> hai bên gửi MSG qua lại.
Luồng gửi file: A mở kết nối MỚI, gửi HI|A|port|file rồi frame FILE|size|name;
bên nhận thấy purpose=file -> giao cho filetransfer.receive_file().
"""

import socket

try:  # cùng mẫu import với src/chat.py
    from . import config, framing, state
    from .UI import ui
except ImportError:
    import config
    import framing
    import state
    from UI import ui


def start_acceptor(port: int) -> None:
    """Mở cổng TCP và chờ người khác gọi tới; cổng bận -> ném OSError."""
    # code-here
    # TODO(Khánh):
    #   - socket TCP; trên Windows dùng SO_EXCLUSIVEADDRUSE thay SO_REUSEADDR
    #     (Windows cho phép bind trùng cổng nếu dùng SO_REUSEADDR -> lỗi đã gặp)
    #   - bind((config.HOST, port)); lỗi -> raise OSError("Cannot listen ...")
    #   - listen(8); chạy thread accept loop (daemon=True); ui.notice("Listening on TCP port ...")
    raise NotImplementedError("chat.start_acceptor")


def open_chat(peer_key) -> None:
    """/chat: mở kết nối tới peer, hoặc chuyển sang kết nối đã có."""
    # code-here
    # TODO(Khánh):
    #   - nếu state.connections đã có peer_key -> chỉ set current + in tin chưa đọc,
    #     KHÔNG mở kết nối mới
    #   - chưa có: socket.create_connection(peer_key, timeout=config.CONNECT_TIMEOUT);
    #     lỗi -> ui.error("Cannot connect to ...") và KHÔNG đổi current
    #   - gửi HI|my_name|my_port|chat rồi chạy receiver thread cho kết nối này
    #   - hai bên cùng /chat nhau: giữ kết nối mới nhất, đóng kết nối cũ
    raise NotImplementedError("chat.open_chat")


def send_message(text: str) -> None:
    """Gửi một dòng chat cho state.current (frame MSG|<len byte>)."""
    # code-here
    # TODO(Khánh):
    #   - current is None -> ui.error("Use /chat <name> first")
    #   - encode UTF-8, gửi MSG|<len(data)> + payload
    #   - lỗi gửi -> báo lỗi, dọn kết nối; in lại dòng của mình bằng ui.chat_line(..., mine=True)
    raise NotImplementedError("chat.send_message")


def leave_chat() -> None:
    """/leave: gửi BYE, đóng socket, xóa khỏi connections, về prompt."""
    # code-here
    # TODO(Khánh): gửi BYE (lỗi thì bỏ qua), _remove(key), ui.notice("Left the chat")
    raise NotImplementedError("chat.leave_chat")


def close_all() -> None:
    """/quit hoặc Ctrl+C: gửi BYE tới mọi kết nối rồi đóng hết socket + acceptor."""
    # code-here
    # TODO(Khánh): duyệt bản copy của state.connections, gửi BYE, đóng socket,
    #   clear connections, current = None, đóng acceptor
    raise NotImplementedError("chat.close_all")


# Các hàm nội bộ nên có (không bắt buộc giữ tên, nhưng phải giữ hành vi):
# _receiver(conn, addr, inbound)  — đọc HI -> chat/file; MSG -> hiện hoặc lưu unread;
#                                   BYE -> thông báo và đóng; lỗi chỉ chết thread này.
# _register / _remove / _send_bye / _still_connected
#
# Ghi chú bắt buộc:
# - purpose=file: KHÔNG trả HI (bên gửi không đọc -> đóng socket lúc còn dữ liệu
#   chưa đọc -> Windows gửi RST -> bên nhận mất file, WinError 10054).
# - receiver của kết nối file KHÔNG được xóa state.connections[key] (dùng chung
#   key với kết nối chat) -> chỉ dọn khi receiver đã đăng ký kết nối chat.
# - lỗi trong một receiver không được làm crash chương trình: bọc try/except,
#   báo qua ui.warn/ui.notice.

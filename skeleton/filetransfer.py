"""
Gửi / nhận file — owner: Tuấn.

Bản giao việc, chỉ tham khảo — module thật ở src/filetransfer.py, không copy đè. Hợp đồng hàm chi tiết ở
docs/khung-ung-dung.md mục 4.

Luồng gửi: /send <file> -> kiểm tra file -> thread `file-sender` mở kết nối TCP
MỚI tới peer, gửi HI|<name>|<port>|file, rồi FILE|<size>|<filename>, rồi đọc
file theo khối config.CHUNK_SIZE (64 KB) và sendall() từng khối, cập nhật %.
Luồng nhận: chat.py thấy purpose=file -> đọc frame FILE -> gọi receive_file();
ghi vào downloads/<tên>.part, đủ byte -> đổi tên bỏ .part; đứt giữa chừng ->
báo lỗi và xóa file .part.
"""

import socket


def send_file(peer_key, path: str) -> None:
    """/send: kiểm tra file rồi tạo thread gửi, trả về ngay (không chặn chat)."""
    # code-here
    # TODO(Tuấn):
    #   - path rỗng -> ui.error("Usage: /send <file>")
    #   - os.path.isfile() sai -> ui.error("File not found: ..."), KHÔNG mở kết nối
    #   - peer_key None -> ui.error("You are not in a chat. Use /chat <name> first")
    #   - tạo threading.Thread(target=..., daemon=True).start()
    raise NotImplementedError("filetransfer.send_file")


def receive_file(sock: socket.socket, header: str, sender_name: str) -> None:
    """Bên nhận: đọc đúng `size` byte vào .part, đủ thì os.replace() thành file thật."""
    # code-here
    # TODO(Tuấn):
    #   - parse header bằng split("|", 2) vì filename là trường cuối
    #   - filename = basename, bỏ '|' và '\n'; trùng tên trong downloads/ ->
    #     thêm hậu tố "  (1)", "  (2)"
    #   - ghi downloads/<tên>.part theo khối; recv trả b'' khi chưa đủ -> lỗi
    #   - đủ byte -> os.replace(part, dest); lỗi/đứt -> os.remove(part) + ui.error
    #   - cập nhật ui.progress(filename, received, size) mỗi 10%
    raise NotImplementedError("filetransfer.receive_file")


# Hàm nội bộ nên có: _send_worker(peer_key, peer_name, path), _unique_path(),
# _safe_name().
#
# Ghi chú bắt buộc:
# - Kết nối file là MỘT CHIỀU: bên nhận không trả HI; nếu trả, bên gửi đóng
#   socket lúc còn dữ liệu chưa đọc -> Windows gửi RST -> mất file (WinError 10054).
# - Không đọc cả file vào RAM: đọc/gửi 64 KB mỗi lần.
# - Chỉ lộ file trong downloads/ khi đã đủ byte: ghi .part rồi os.replace().
# - Tiến độ in mỗi 10% qua ui.progress(); xong thì ui.progress_reset().

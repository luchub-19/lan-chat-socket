"""
Dữ liệu dùng chung giữa các thread — owner: Khánh.

Đây là bản giao việc, chỉ tham khảo: module thật ở src/state.py, không copy đè.

Vai trò: mọi module khác đều đọc/ghi qua các biến dưới đây, nên tên biến và cấu
trúc phải đúng hợp đồng (docs/khung-ung-dung.md mục 4).

Quy tắc bắt buộc:
1. Mọi đọc/ghi state nằm trong `with lock:`.
2. KHÔNG gọi send()/recv()/ui.show() khi đang giữ lock (nhả lock trước).
3. `current` là biến module: gán bằng `state.current = key`, không dùng
   `from state import current` (sẽ giữ bản copy cũ, gán không có tác dụng).
"""

import threading

try:
    from . import config
except ImportError:
    import config

# code-here
# TODO(Khánh): khai báo đúng các biến sau (kiểu dữ liệu ghi trong comment):
#
# lock = threading.Lock()                 # một lock duy nhất cho toàn bộ state
# shutdown = threading.Event()            # /quit hoặc Ctrl+C đặt -> các thread dừng
#
# me = {                                  # lanchat.py điền lúc khởi động
#     "name": "",                         # --name
#     "port": config.TCP_PORT,            # --port
#     "udp_port": config.UDP_PORT,
#     "bcast": config.BROADCAST_ADDR,
#     "status": "online",                 # online | away
# }
# peers = {}       # (ip, tcp_port) -> {"name": str, "status": str, "last_seen": float}
# connections = {} # (ip, tcp_port) -> {"sock": socket, "name": str}
# history = {}     # (ip, tcp_port) -> ["[Tên] nội dung", ...]  (chỉ tin chưa đọc)
# unread = {}      # (ip, tcp_port) -> int
# current = None   # (ip, tcp_port) của người đang chat, hoặc None
raise NotImplementedError("state: chưa khai báo dữ liệu dùng chung")

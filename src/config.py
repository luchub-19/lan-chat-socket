"""
Hằng số dùng chung — LAN Chat.

Gom mọi giá trị "ma thuật" (cổng, địa chỉ, timeout, kích thước khối) về một chỗ
để cả nhóm không phải sửa rải rác. Đây là file bổ sung so với đặc tả mục 4;
đổi giá trị ở đây là đổi cho toàn chương trình.
"""

# ---------------------------------------------------------------- Mạng ----
HOST = ""                    # bind TCP/UDP ra mọi interface (LAN thấy được)
UDP_PORT = 9999              # cổng discovery, cố định cho cả nhóm
TCP_PORT = 5000              # cổng TCP mặc định, đổi bằng --port

# -------------------------------------------------------------- Timing ----
BROADCAST_INTERVAL = 3.0     # phát HELLO mỗi 3 giây
PEER_TIMEOUT = 10.0          # im lặng 10 giây thì coi là offline (~3 chu kỳ)
REAPER_INTERVAL = 1.0        # mỗi giây kiểm tra peer quá hạn một lần
CONNECT_TIMEOUT = 5.0        # /chat chờ kết nối + bắt tay TCP tối đa 5 giây

# ---------------------------------------------------------- Giao thức ----
HEADER_MAX = 1024            # header dài hơn = lỗi giao thức (framing.recv_line)
CHUNK_SIZE = 64 * 1024       # đọc/ghi file theo khối 64 KB
NAME_MAX = 32                # tên tối đa 32 ký tự, không chứa '|'
DOWNLOADS_DIR = "downloads"  # nơi lưu file nhận được (tính từ thư mục chạy)

# -------------------------------------------------- Quyết định cần chốt ----
# [cần chốt] CN 15/11: gửi BYEUDP khi /quit để người khác xóa ngay, thay vì
# chờ timeout 10 giây. Đặt False nếu nhóm chốt không gửi.
SEND_BYEUDP = True

"""
UDP discovery + danh sách online — owner: Tuấn.

Bản giao việc, chỉ tham khảo — module thật ở src/discovery.py, không copy đè. Hợp đồng hàm chi tiết ở
docs/khung-ung-dung.md mục 4.

Ba thread:
    udp-broadcaster — mỗi config.BROADCAST_INTERVAL giây gửi HELLO|<name>|<tcp_port>|<status>
                      tới (bcast, udp_port), mặc định 255.255.255.255:9999
    udp-listener    — recvfrom(), parse, cập nhật state.peers, báo online/offline
    peer-reaper     — mỗi config.REAPER_INTERVAL giây xóa peer có last_seen > 10 giây

Bẫy: phải SO_REUSEADDR (và SO_REUSEPORT nếu có) TRƯỚC bind(("", 9999)) để nhiều
bản cùng máy cùng nghe; bật SO_BROADCAST cho socket gửi; bỏ gói của chính mình
bằng cặp (ip, tcp_port) chứ không bằng tên.
"""


def start_discovery() -> None:
    """Mở socket UDP + chạy 3 thread (gọi một lần lúc khởi động)."""
    # code-here
    # TODO(Tuấn):
    #   - socket gửi: SO_REUSEADDR(+SO_REUSEPORT), SO_BROADCAST
    #   - socket nghe: SO_REUSEADDR(+SO_REUSEPORT) rồi bind((config.HOST, udp_port))
    #   - chạy 3 thread daemon; in ui.notice cổng + chu kỳ + timeout
    raise NotImplementedError("discovery.start_discovery")


def send_presence_now() -> None:
    """Gửi HELLO ngay lập tức, không chờ chu kỳ 3 giây (dùng cho /status)."""
    # code-here
    # TODO(Tuấn): lấy name/port/status dưới lock rồi gửi 1 datagram; lỗi -> ui.warn
    raise NotImplementedError("discovery.send_presence_now")


def announce_quit() -> None:
    """Gửi BYEUDP|<name>|<tcp_port> để người khác xóa mình ngay (nếu bật config.SEND_BYEUDP)."""
    # code-here
    # TODO(Tuấn): nếu config.SEND_BYEUDP -> sendto BYEUDP...; lỗi thì bỏ qua im lặng
    raise NotImplementedError("discovery.announce_quit")


def stop() -> None:
    """Đóng socket để các thread đang chờ recvfrom() thoát."""
    # code-here
    # TODO(Tuấn): đóng listener + sender; bọc OSError
    raise NotImplementedError("discovery.stop")


def list_peers() -> list:
    """Danh sách [(key, info)] đã sắp xếp cố định (theo tên) cho /list và /chat số."""
    # code-here
    # TODO(Tuấn): copy dữ liệu dưới lock rồi sort theo (name.lower(), key)
    #   (trả bản copy, KHÔNG trả dict sống của state.peers)
    raise NotImplementedError("discovery.list_peers")


def find_peer(name_or_number: str):
    """'2' -> peer thứ 2 trong /list; 'Khánh' -> so tên không phân biệt hoa thường. Trả key | None."""
    # code-here
    # TODO(Tuấn): dùng list_peers(); số ngoài phạm vi -> None; không khớp -> None
    raise NotImplementedError("discovery.find_peer")


# Hàm nội bộ nên có: _broadcaster, _listener, _reaper, _make_udp_socket(broadcast).
#
# Ghi chú bắt buộc:
# - Listener phải xử lý cả HELLO và BYEUDP; gói sai định dạng -> bỏ im lặng, không crash.
# - Peer mới -> ui.notice("<name> is online"); đổi status -> ui.notice("<name> is now away");
#   quá hạn -> ui.notice("<name> went offline").
# - Dùng state.shutdown.wait(chu_ky) thay time.sleep() để thoát nhanh khi /quit.

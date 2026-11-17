# NOTES — Milestone 1 (Đỗ Tấn Hoàng Vũ)

- **Học được:** `recv(n)` không hứa trả đủ `n` byte; TCP là dòng byte nên phải có header `\n` + payload N byte rồi lặp `recv()` đến đủ. Độ dài cực kỳ phải tính bằng **byte**: `"Chào Vũ, đồ án xong chưa?"` = 25 ký tự nhưng **32 byte** UTF-8.
- **Lỗi gặp 1:** đọc header bằng `recv(1024)` thì bị đọc lố sang payload frame sau → lần sau parse header sai. Sửa: `recv_line` đọc **từng byte** đến `\n`; payload chỉ lấy bằng `recv_exact`.
- **Lỗi gặp 2:** kill client đột ngột thì server nhận `ConnectionResetError` (WinError 10054) chứ không phải `b""`; đóng bình thường mới là `b""` → phải bắt cả `ConnectionClosed` và `OSError`, và chỉ thread của kết nối đó chết.
- **Lỗi gặp 3:** in tiếng Việt khi redirect output ra file bị `UnicodeEncodeError` (cp1252) → chạy với `PYTHONIOENCODING=utf-8` (console Windows thì không bị).
- **UDP:** bật `SO_REUSEADDR` (+`SO_REUSEPORT` nếu có) **trước** `bind(("", 9999))` thì 2 bản cùng máy mới cùng nhận broadcast; test 1 máy phải phát tới `127.255.255.255`.
- **Chưa hiểu:** vì sao trên Windows `SO_REUSEPORT` không tồn tại — hiện chỉ dựa vào `SO_REUSEADDR`; cần kiểm tra lại khi test trên Linux của bạn khác.

## Kết quả 5 test (chạy thật trên Windows 11, Python 3.13.7)

| Test | Kết quả |
| :-- | :-- |
| Tiếng Việt | ✅ `[server] 32 byte: Chào Vũ, đồ án xong chưa?` (25 ký tự / 32 byte) |
| Tin rất dài | ✅ `[server] 200000 byte` — nhận đủ, không cắt |
| Hai client | ✅ A và B cùng echo, không client nào chờ client kia |
| Tắt ngang | ✅ server in `lỗi socket: WinError 10054`, client B vẫn echo bình thường |
| UDP nhiều bản | ✅ 2 listener cùng nhận `HELLO\|Vu\|5000\|online` |
| `framing.py` self-test | ✅ `py warmup/vu/framing.py` → `demo OK (UTF-8, 200000 byte, đóng kết nối)` |

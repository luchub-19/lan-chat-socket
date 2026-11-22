# NOTES — Milestone 1 (Nguyễn Quốc Khánh)

- **TCP là dòng byte:** `recv(n)` chỉ trả *tối đa* n byte, nên tin phải có header `MSG|<len>\n` và bên nhận lặp `recv()` trong `recv_exact` đến đủ `len` byte. `recv()` trả `b""` = bên kia đã đóng → ném `ConnectionClosed`, không thì vòng lặp quay mãi.
- **Đếm byte, không đếm ký tự:** `"Chào Vũ, đồ án xong chưa?"` = 25 ký tự nhưng 32 byte UTF-8. Header ghi `len(text)` thì bên nhận đọc thiếu 7 byte, phần còn lại bị hiểu nhầm thành header của frame sau.
- **Header đọc từng byte đến `\n`:** `recv(1024)` sẽ đọc lố sang payload/frame sau. Giải mã UTF-8 sau khi đủ cả dòng vì một chữ tiếng Việt chiếm 2–3 byte.
- **`sendall()` thay vì `send()`:** `send()` có thể chỉ gửi một phần.
- **Server đa luồng:** `accept()` trả socket mới cho từng client; mỗi client một thread nên 2 client không phải chờ nhau. Client bị kill đột ngột cho ra `ConnectionResetError` (RST) chứ không phải `b""` → bắt cả `OSError` để chỉ thread đó chết.
- **UDP:** `SO_BROADCAST` bắt buộc để `sendto()` tới địa chỉ broadcast; `SO_REUSEADDR` (+`SO_REUSEPORT` trên Linux) phải đặt trước `bind()` để 2 bản listen cùng máy cùng nhận. Một máy không mạng thì phát tới `127.255.255.255`.
- **Chưa hiểu / cần hỏi thêm:** _(Khánh tự điền)_

## Kết quả 5 test (Arch Linux, Python 3.14, chạy trên một máy qua loopback)

| Test | Kết quả |
| :-- | :-- |
| Tiếng Việt | ✅ server in `32 bytes / 25 chars: Chào Vũ, đồ án xong chưa?`, client nhận lại y nguyên |
| Tin rất dài | ✅ `python tcp_client.py --long 200000` → `Sent 200000 bytes, got back 200000 bytes` |
| Hai client | ✅ A kết nối trước nhưng gửi sau, B vẫn echo ngay, không phải chờ A |
| Tắt ngang | ✅ một client gửi nửa frame rồi chết → server in `disconnected`, hai client còn lại vẫn echo |
| UDP nhiều bản | ✅ 2 bản `listen` cùng nhận `HELLO\|Khánh\|5000\|online` mỗi 3 giây |
| `framing.py` self-test | ✅ `python framing.py` → `self-test OK` |

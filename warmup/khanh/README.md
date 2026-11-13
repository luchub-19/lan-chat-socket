# Milestone 1 — Nguyễn Quốc Khánh

Bài tự làm riêng: TCP echo có framing và UDP broadcast. Nội dung lấy từ [docs/chuan-bi-kickoff.md](../../docs/chuan-bi-kickoff.md) mục 3.

- **Hạn nộp:** 23:59 T7 14/11/2026
- **Cách nộp:** tạo branch `m1/khanh`, đặt code trong thư mục này (`warmup/khanh/`), mở PR vào `main` và gắn reviewer cố định: **Đàm Anh Tuấn**.
- Được xem code mẫu của thầy và hỏi AI, nhưng phải giải thích được từng dòng.

## 5 file phải nộp

| File | Phải làm gì |
| :--- | :--- |
| `framing.py` | Ba hàm theo đặc tả mục 3: `send_frame(sock, header, payload)`, `recv_line(sock)` (đọc đến `\n`), `recv_exact(sock, n)` (lặp `recv()` đến đủ n byte, `b""` thì ném lỗi) |
| `tcp_server.py` | Lắng nghe một cổng (`--port`), mỗi client một thread; đọc frame `MSG\|<len>` và gửi trả lại (echo) |
| `tcp_client.py` | Kết nối tới server, mỗi dòng gõ vào gửi thành một frame `MSG`, in phần server trả về |
| `udp_presence.py` | Hai chế độ: `send` phát `HELLO\|<name>\|<tcp_port>\|<status>` mỗi 3 giây (đổi địa chỉ broadcast bằng `--bcast`); `listen` nhận và in các gói HELLO |
| `NOTES.md` | 5–10 dòng: học được gì, lỗi đã gặp và cách sửa, chỗ còn chưa hiểu |

## 5 test phải qua

| Test | Cách chạy | Kết quả đúng |
| :--- | :--- | :--- |
| Tiếng Việt | Gửi `Chào Vũ, đồ án xong chưa?` | Nhận lại y nguyên, không lỗi font, độ dài byte khác số ký tự |
| Tin rất dài | Client gửi `"a" * 200_000` | Server nhận đủ 200000 byte (in ra độ dài), không bị cắt |
| Hai client | Mở 2 terminal client cùng lúc | Cả hai echo được, không client nào phải chờ client kia |
| Tắt ngang | Đang kết nối thì Ctrl+C một client | Server in thông báo ngắt kết nối và vẫn phục vụ client còn lại |
| UDP nhiều bản | 2 terminal listen, 1 terminal send, thêm `--bcast 127.255.255.255` nếu không có mạng | Cả hai bản listen đều nhận HELLO mỗi 3 giây |

Trong buổi kick-off (CN 15/11), mỗi người chia sẻ màn hình chạy test "Tin rất dài" và giải thích hàm `recv_exact` của mình trong 2 phút.

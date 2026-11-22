# Chuẩn bị trước buổi kick-off — LAN Chat Socket Project

Mọi người hoàn thành tài liệu này trước buổi họp online Nov 15, 2026. Buổi họp chỉ có khoảng 60 phút để chốt giao thức, không phải để đọc đề cùng nhau.

## 1. Việc cần làm

Tổng cộng khoảng 3–4 tiếng mỗi người. Tick từng mục khi xong; nộp bài milestone 1 trước 23:59 T7 14/11 để cả nhóm kịp xem trước buổi họp.

- [ ] Đọc đề bài `LAN_Chat_Socket_Project.pdf` (bản PDF mới nhất, có cập nhật 09/11) — 30 phút
- [ ] Đọc tài liệu *Tổng quan nhóm* — 15 phút
- [ ] Đọc tài liệu *Đặc tả giao thức + interface*, đặc biệt mục 2 và 3 — 30 phút
- [ ] Chấp nhận lời mời vào repo GitHub (Khánh tạo và gửi link trong nhóm Messenger)
- [ ] Cài Python 3.10+ và `pip install prompt_toolkit`, chạy thử `option_a_prompt_toolkit.py` — 10 phút
- [ ] Làm và nộp bài milestone 1 (mục 3 bên dưới) — 1,5–2 tiếng
- [ ] Tự trả lời các câu hỏi ở mục 4; câu nào chưa chắc thì ghi lại để hỏi trong buổi họp
- [ ] Ghi ý kiến của mình cho các quyết định ở mục 5

## 2. Đọc gì và đọc để tìm gì

Đọc có mục đích: mỗi tài liệu dưới đây kèm câu hỏi cần trả lời được sau khi đọc.

| Tài liệu | Phần quan trọng | Đọc xong phải trả lời được |
| --- | --- | --- |
| Đề bài PDF | Mục 3 (yêu cầu), 4.1 (lệnh), 5.1 (thread), 5.2 (giao thức), 8 (chấm điểm) | Chương trình làm 4 việc gì? Phần nào nhiều điểm nhất? |
| Đề bài PDF | Mục 4.3 (gõ phím khi tin đến) | Vì sao in tin nhắn thẳng ra sẽ làm vỡ dòng đang gõ? |
| *Tổng quan nhóm* | Mục 2 (phân công), mục 4 (timeline) | Mình là owner và reviewer của module nào? Checkpoint đầu tiên là ngày nào, cần chạy được gì? |
| *Đặc tả giao thức* | Mục 1 (sơ đồ thread), 2 (UDP), 3 (TCP) | Một tin nhắn "Chào Vũ" đi từ bàn phím máy A đến màn hình máy B qua những thread và frame nào? |
| *Đặc tả giao thức* | Mục 4 (interface) | Module của mình cần gọi hàm nào của người khác, và người khác gọi hàm nào của mình? |

**Code mẫu của thầy** (trong thư mục `SOCKET` đã gửi), đọc để biết cách dùng socket cơ bản:

- `Demo TCP - UDP Socket application/`: client/server TCP và UDP đơn giản nhất. Lưu ý: các file này dùng `recv(1024)` và coi mỗi lần nhận là một tin trọn vẹn — đây chính là lỗi mà project phải sửa bằng framing.
- `Tai_lieu_Socket/sample_code/03_server.py`: server chat dùng một thread cho mỗi client — cùng mẫu với thread acceptor + receiver của mình.
- `UDP_TCP_projects/udp_broadcast_demo.py`: cách bật `SO_REUSEADDR`, `SO_BROADCAST` và chạy nhiều bản trên một máy.
- `UDP_TCP_projects/option_a_prompt_toolkit.py`: cách giao diện giữ dòng nhập khi có tin đến.

## 3. File cần nộp: bài milestone 1

Mỗi người **tự làm riêng** một bộ nhỏ gồm TCP echo có framing và UDP broadcast. Đây là milestone 1 của đề, và là nền tảng chắc chắn bị hỏi khi vấn đáp, nên không chia nhau làm. Được xem code mẫu của thầy và hỏi AI, nhưng phải giải thích được từng dòng.

**Cách nộp:** tạo branch `m1/<tên>` (ví dụ `m1/khanh`), đặt code trong thư mục `warmup/<tên>/`, mở PR vào `main` và gắn reviewer cố định của mình. Hạn: 23:59 T7 14/11.

| File | Phải làm gì |
| --- | --- |
| `framing.py` | Ba hàm theo đặc tả mục 3: `send_frame(sock, header, payload)`, `recv_line(sock)` (đọc đến `\n`), `recv_exact(sock, n)` (lặp `recv()` đến đủ `n` byte, `b""` thì ném lỗi) |
| `tcp_server.py` | Lắng nghe một cổng (`--port`), mỗi client một thread; đọc frame `MSG` |
| `tcp_client.py` | Kết nối tới server, mỗi dòng gõ vào gửi thành một frame `MSG`, in phần server trả về |
| `udp_presence.py` | Hai chế độ: `send` phát `HELLO` |
| `NOTES.md` | 5–10 dòng: học được gì, lỗi đã gặp và cách sửa, chỗ còn chưa hiểu |

### Bài phải qua 5 test này

| Test | Cách chạy | Kết quả đúng |
| --- | --- | --- |
| Tiếng Việt | Gửi `Chào Vũ, đồ án xong chưa?` | Nhận lại y nguyên, không lỗi font, độ dài byte khác số ký tự |
| Tin rất dài | Client gửi `"a" * 200_000` | Server nhận đủ 200000 byte (in ra độ dài), không bị cắt |
| Hai client | Mở 2 terminal client cùng lúc | Cả hai echo được, không client nào phải chờ client kia |
| Tắt ngang | Đang kết nối thì Ctrl+C một client | Server in thông báo ngắt kết nối và vẫn phục vụ client còn lại |
| UDP nhiều bản | 2 terminal `listen`, 1 terminal `send`, thêm `--bcast 127.255.255.255` nếu không có mạng | Cả hai bản `listen` đều nhận `HELLO` mỗi 3 giây |

Trong buổi kick-off, mỗi người chia sẻ màn hình chạy test "Tin rất dài" và giải thích hàm `recv_exact` của mình trong 2 phút. Sau buổi họp, `framing.py` tốt nhất sẽ làm nền cho `src/framing.py` của nhóm (đặc tả cũ gọi là `protocol.py`).

## 4. Cần hiểu gì trước buổi họp

Không cần hiểu hết cả project, nhưng phải tự trả lời được 8 câu dưới đây mà không nhìn tài liệu. Đáp án gợi ý nằm trong *Ngân hàng câu hỏi vấn đáp*; câu nào sai hoặc chưa chắc thì ghi lại để hỏi trong buổi họp.

1. TCP và UDP khác nhau ở điểm nào? Vì sao project dùng UDP để tìm nhau nhưng dùng TCP để chat?
2. Broadcast là gì? Vì sao một peer cứ 3 giây lại gửi `HELLO` một lần, và vì sao timeout là 10 giây?
3. Gửi "hello" rồi "hi" qua TCP, bên kia có thể nhận được những gì? Vì sao cần framing?
4. `recv(1024)` có chắc trả về 1024 byte không? Hàm `recv_exact` giải quyết việc đó thế nào?
5. "Chào" dài bao nhiêu ký tự và bao nhiêu byte UTF-8? Vì sao header phải ghi số byte?
6. Vì sao mỗi peer vừa là server vừa là client? Tin `HI` gửi ngay sau khi kết nối để làm gì?
7. Vì sao chương trình cần nhiều thread? Kể ít nhất 4 thread và mỗi thread chờ cái gì.
8. Race condition là gì? Cho một ví dụ có thể xảy ra trong project nếu không dùng lock.

Riêng phần mình làm owner, đọc kỹ thêm:

- **Khánh (TCP chat):** luồng chat ở đặc tả mục 3; dữ liệu `connections`, `history`, `unread`, `current`.
- **Tuấn (UDP + file):** đặc tả mục 2 và luồng gửi file ở mục 3; cách xử lý file `.part`.
- **Vũ (giao diện):** đề bài mục 4 (lệnh và giao diện); file `option_a_prompt_toolkit.py`; hàm `ui.show()` ở đặc tả mục 4.

## 5. Chuẩn bị ý kiến cho buổi họp

Mỗi người điền ý kiến vào cột của mình trước buổi họp (đồng ý, hoặc đề xuất khác kèm lý do một câu). Buổi họp chỉ bàn những dòng có ý kiến khác nhau.

| Quyết định | Đề xuất hiện tại | Khánh | Tuấn | Vũ |
| --- | --- | --- | --- | --- |
| Định danh peer | Cặp `(ip, tcp_port)`, không dùng tên |  |  |  |
| Giới hạn tên | Tối đa 32 ký tự, không chứa `\|` |  |  |  |
| `/status` | Gửi `HELLO` ngay, không chờ 3 giây |  |  |  |
| Thoát chương trình | Gửi thêm `BYEUDP` để người khác xóa ngay |  |  |  |
| Định dạng frame TCP | Header một dòng kết thúc `\n` + payload N byte |  |  |  |
| Đọc frame | Tự viết `recv_exact` (không dùng `makefile()`) |  |  |  |
| Hai người `/chat` nhau cùng lúc | Giữ kết nối mới nhất, đóng kết nối cũ |  |  |  |
| File trùng tên, hiển thị tiến độ | Thêm hậu tố `  (1) `; in mỗi 10% |  |  |  |
| Hàm giao tiếp (đặc tả mục 4) | Giữ như bản nháp |  |  |  |
| Môi trường test | Python 3.10+; mỗi người ghi hệ điều hành mình dùng |  |  |  |

### Chương trình buổi kick-off (\~60 phút)

1. Mỗi người demo test "Tin rất dài" và giải thích `recv_exact` (10 phút).
2. Chốt các dòng có ý kiến khác nhau trong bảng trên (25 phút).
3. Thống nhất interface giữa các module; ai cần thêm hàm thì nêu ra (10 phút).
4. Chốt cách review PR, lịch check-in Messenger, buổi gặp ở trường T3 17/11 (5 phút).
5. Mỗi người nói việc đầu tiên mình làm sáng T2 16/11 (5 phút).
6. Các câu ở mục 4 còn chưa chắc (thời gian còn lại).

Sau buổi họp, Khánh cập nhật các chỗ **\[cần chốt\]** trong *Đặc tả giao thức* thành quyết định chính thức.

#import "../template.typ": todo, placeholder

= Kiểm thử và minh chứng Wireshark

== Kịch bản kiểm thử
Nhóm kiểm thử theo hai cách. Cách thứ nhất là chạy trên nhiều máy thật cùng kết nối Wi-Fi của trường. Cách thứ hai là chạy nhiều bản trên một máy với cổng TCP khác nhau (`--port 5001`, `--port 5002`). Thư mục `tests/` có thêm các script kiểm thử tự động: `e2e_network.py` chạy hai bản chương trình thật rồi kiểm tra tìm nhau, chat tiếng Việt hai chiều, gửi file và ghi lịch sử; `e2e_multi.py` kiểm tra gửi nhiều người vẫn là từng frame `MSG` riêng.

#figure(
  table(
    columns: (auto, 1fr, auto),
    [STT], [Kịch bản], [Kết quả],
    [1], [Hai máy thấy nhau trong 3 giây; tắt một máy thì máy kia báo offline sau khoảng 10 giây], [#todo[]],
    [2], [`/status away` hiện ngay ở máy kia], [#todo[]],
    [3], [Chat hai chiều có dấu tiếng Việt; tin dài nhiều dòng], [#todo[]],
    [4], [Đang chat với B thì C nhắn tới: hiện số tin chưa đọc, chuyển sang C thấy đủ tin], [#todo[]],
    [5], [Gửi file lớn (> 100 MB) trong lúc vẫn chat; file nhận đúng kích thước], [#todo[]],
    [6], [Tắt ngang một bên khi đang chat và khi đang gửi file], [#todo[]],
    [7], [`/chat` tới người vừa tắt; `/send` file không tồn tại; gõ lệnh sai], [#todo[]],
  ),
  caption: [Kết quả kiểm thử],
) <tab-kiem-thu>

== Gói UDP broadcast
Bộ lọc `udp.port == 9999`. Trong ảnh cần thấy: địa chỉ đích là địa chỉ broadcast của mạng con, cổng đích 9999, nội dung gói là chuỗi `HELLO|<tên>|<cổng TCP>|<trạng thái>`, và các gói của cùng một máy cách nhau khoảng 3 giây (xem cột Time).

#figure(
  placeholder[Ảnh Wireshark: các gói HELLO gửi tới địa chỉ broadcast],
  // Khi có ảnh: image("../images/ws-udp.png", width: 100%)
  caption: [Gói chào UDP broadcast trong Wireshark],
) <fig-ws-udp>
#todo[2–3 câu giải thích ảnh thật: IP nguồn/đích, độ dài gói, khoảng cách thời gian]

== Bắt tay 3 bước TCP
Bộ lọc `tcp.port == 5000`. Khi gõ `/chat`, bên gọi gửi `SYN` từ một cổng tạm tới cổng 5000 của bên nhận. Bên nhận trả lời `SYN, ACK`, bên gọi gửi `ACK`, và kết nối được thiết lập. Gói có dữ liệu đầu tiên ngay sau đó chứa frame `HI|<tên>|<cổng>|chat`. Khi `/leave`, có thể thấy thêm frame `BYE` rồi các gói `FIN`.

#figure(
  placeholder[Ảnh Wireshark: SYN, SYN-ACK, ACK rồi gói chứa frame HI],
  // Khi có ảnh: image("../images/ws-tcp.png", width: 100%)
  caption: [Bắt tay 3 bước khi mở kết nối chat],
) <fig-ws-tcp>
#todo[2–3 câu giải thích ảnh thật: số thứ tự (seq/ack), cổng tạm của bên gọi]

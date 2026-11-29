#import "../template.typ": todo, placeholder

= Kiểm thử và minh chứng Wireshark

== Kịch bản kiểm thử
Kịch bản 1–2 được kiểm trên ba máy thật cùng một mạng Wi-Fi ngày 29/11/2026, bấm giờ bằng tay (riêng thời gian báo offline đo thêm bằng script). Kịch bản 3–7 chạy bằng script `report/kiem-thu/run.py` (kèm log): ba bản chương trình thật trên máy của Khánh, script gõ lệnh và đọc kết quả; gói `HELLO` gửi bằng unicast vì máy này không nhận lại broadcast của chính nó (dòng cuối @tab-kho-khan).

#figure(
  table(
    columns: (auto, 1fr, 1.25fr),
    table.header([STT], [Kịch bản], [Kết quả]),
    [1], [Hai máy thấy nhau trong 3 giây; tắt một máy thì máy kia báo offline sau khoảng 10 giây], [Đạt. Máy chạy sau thấy hai máy kia sau khoảng 1 s; tắt Wi-Fi một máy thì máy khác báo offline sau hơn 10 s (đo bằng script: 10,2 s kể từ gói `HELLO` cuối)],
    [2], [`/status away` hiện ngay ở máy kia], [Đạt. Bên kia đổi ngay sang away (@fig-away), vì lệnh gửi gói `HELLO` ngay chứ không chờ chu kỳ 3 s],
    [3], [Chat hai chiều có dấu tiếng Việt; tin dài nhiều dòng], [Đạt. 5 dòng gõ liên tiếp và 1 tin dài 2050 byte có dấu tới đủ, đúng thứ tự, mỗi tin hiện đúng một lần; tin trả lời chiều ngược lại cũng tới đủ],
    [4], [Đang chat với B thì C nhắn tới: hiện số tin chưa đọc, chuyển sang C thấy đủ tin], [Đạt. Lúc tin đến chỉ báo "Tin nhắn mới từ Khánh (2 chưa đọc)"; chuyển sang Khánh thấy đủ hai tin, mỗi tin một lần (giao diện tương tự @fig-chat)],
    [5], [Gửi file lớn (> 100 MB) trong lúc vẫn chat; file nhận đúng kích thước], [Đạt. File 120 MB nhận xong trong 2,1 s, đúng kích thước, SHA-256 hai bên khớp; 8 tin chat gửi trong lúc truyền đều tới trước khi file xong],
    [6], [Một bên `/leave`; tắt ngang một bên khi đang chat và khi đang gửi file], [Đạt. `/leave`: bên kia báo "Vũ đã rời cuộc chat". Tắt ngang: báo "đã ngắt kết nối"; bên gửi file báo "Gửi file thất bại", bên nhận xóa file `.part`. Các bản khác vẫn chạy],
    [7], [`/chat` tới người vừa tắt; `/send` file không tồn tại; gõ lệnh sai], [Đạt. Báo `Connection refused`, "Không tìm thấy file", "Lệnh không hợp lệ" kèm gợi ý; chương trình không dừng],
  ),
  caption: [Kết quả kiểm thử],
) <tab-kiem-thu>

== Gói UDP broadcast
Nhóm bắt gói bằng Wireshark trên máy Tuấn (`192.168.1.18`) ngày 28/11/2026, khi ba máy cùng chạy chương trình trong mạng Wi-Fi `192.168.1.0/24`; file bắt gói nằm trong `report/captures/`. Với bộ lọc `udp.port == 9999` (@fig-ws-udp), mỗi gói `HELLO` đi từ IP của máy gửi tới `192.168.1.255`, địa chỉ broadcast của mạng `/24`, cổng đích 9999. Wireshark không biết giao thức của nhóm nên hiện payload là `Data`, nhưng phần byte cho thấy đúng chuỗi `HELLO|tuan|5000|online`. Các gói của cùng một máy cách nhau khoảng 3 giây.

#figure(
  placement: auto,
  image("../images/ws-udp-mark.jpg", width: 95%),
  caption: [Gói chào UDP broadcast trong Wireshark (khung đỏ: đích broadcast, kích thước, payload)],
) <fig-ws-udp>

== Bắt tay 3 bước TCP
Với bộ lọc `tcp.port == 5000` (@fig-ws-tcp), kết nối chat từ Vũ (cổng tạm 62862) tới cổng 5000 của Tuấn mở đầu bằng ba gói `SYN`, `SYN, ACK`, `ACK`, mất khoảng 3 ms. Ba gói này không mang dữ liệu và do hệ điều hành tự gửi khi Vũ gọi `connect()`. Gói có dữ liệu đầu tiên là frame `HI|vu|5000|chat\n` dài 16 byte; Tuấn trả `Ack = 17`, nghĩa là đã nhận đủ 16 byte và chờ byte thứ 17.

#figure(
  placement: auto,
  image("../images/ws-tcp-mark.jpg", width: 95%),
  caption: [Bắt tay 3 bước rồi trao đổi frame `HI` (khung đỏ: ba gói bắt tay, `Ack = 17`, payload)],
) <fig-ws-tcp>

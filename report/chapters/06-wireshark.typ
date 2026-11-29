#import "../template.typ": todo, placeholder

= Kiểm thử và minh chứng Wireshark

== Kịch bản kiểm thử
Kịch bản 3–7 và phần báo offline của kịch bản 1 được chạy ngày 29/11/2026 trên máy của Khánh bằng script `report/kiem-thu/run.py`: ba bản chương trình thật (Vũ, Tuấn, Khánh) chạy trên cùng máy, script gõ lệnh vào từng bản và đọc kết quả; log nằm cùng thư mục. Máy này không nhận lại gói broadcast do chính nó gửi (dòng cuối @tab-kho-khan), nên script gửi gói `HELLO` đúng định dạng bằng unicast thay cho broadcast; toàn bộ phần TCP là thật. Kịch bản 1–2 được kiểm trên ba máy thật cùng một mạng Wi-Fi tối 29/11/2026, dùng broadcast thật và bấm giờ bằng tay.

#figure(
  table(
    columns: (auto, 1fr, 1.25fr),
    [STT], [Kịch bản], [Kết quả],
    [1], [Hai máy thấy nhau trong 3 giây; tắt một máy thì máy kia báo offline sau khoảng 10 giây], [Đạt. Trên ba máy thật, máy chạy sau thấy hai máy kia sau khoảng 1 s; tắt Wi-Fi một máy thì máy khác báo offline sau hơn 10 s. Bằng script: báo offline sau 10,1 s kể từ gói `HELLO` cuối của máy bị tắt (`kill -9`)],
    [2], [`/status away` hiện ngay ở máy kia], [Đạt. Vũ gõ `/status away`, máy Tuấn đổi ngay sang away và ghi "vu đã chuyển sang away" (@fig-away), vì lệnh gửi gói `HELLO` ngay chứ không chờ chu kỳ 3 s],
    [3], [Chat hai chiều có dấu tiếng Việt; tin dài nhiều dòng], [Đạt. 5 dòng gõ liên tiếp và 1 tin dài 2050 byte có dấu tới đủ, đúng thứ tự, mỗi tin hiện đúng một lần; tin trả lời chiều ngược lại cũng tới đủ],
    [4], [Đang chat với B thì C nhắn tới: hiện số tin chưa đọc, chuyển sang C thấy đủ tin], [Đạt. Hai tin của Khánh được giữ lại; khi chuyển sang Khánh hiện "2 tin nhắn chưa đọc" và đủ hai tin. Giao diện toàn màn hình hiện số chưa đọc ngay khi tin đến (@fig-chat)],
    [5], [Gửi file lớn (> 100 MB) trong lúc vẫn chat; file nhận đúng kích thước], [Đạt. File 120 MB nhận xong trong 2,1 s, đúng kích thước, SHA-256 hai bên khớp; 8 tin chat gửi trong lúc truyền đều tới trước khi file xong],
    [6], [Tắt ngang một bên khi đang chat và khi đang gửi file], [Đạt. Người đang chat thấy "đã ngắt kết nối"; bên nhận bị tắt thì bên gửi báo "Gửi file thất bại"; bên gửi bị tắt thì bên nhận báo lỗi và xóa file `.part`. Các bản còn lại vẫn chạy],
    [7], [`/chat` tới người vừa tắt; `/send` file không tồn tại; gõ lệnh sai], [Đạt. Lần lượt báo `Connection refused`, "Không tìm thấy file", "Lệnh không hợp lệ" kèm gợi ý, và cách dùng đúng của `/chat`, `/status`; chương trình không dừng],
  ),
  caption: [Kết quả kiểm thử],
) <tab-kiem-thu>

== Gói UDP broadcast
Nhóm bắt gói bằng Wireshark trên máy Tuấn (`192.168.1.18`) ngày 28/11/2026, khi ba máy cùng chạy chương trình trong mạng Wi-Fi `192.168.1.0/24`. Với bộ lọc `udp.port == 9999` (@fig-ws-udp), mỗi gói `HELLO` đi từ IP của máy gửi tới `192.168.1.255`, địa chỉ broadcast của mạng `/24`, cổng đích 9999. Wireshark không biết giao thức của nhóm nên hiện payload là `Data`, nhưng phần byte cho thấy đúng chuỗi `HELLO|tuan|5000|online`. Các gói của cùng một máy cách nhau khoảng 3 giây. @pl-pcap phân tích kích thước gói, chu kỳ gửi và một lần mất gói UDP.

#figure(
  placement: auto,
  image("../images/ws-udp.jpg", width: 80%),
  caption: [Gói chào UDP broadcast trong Wireshark],
) <fig-ws-udp>

== Bắt tay 3 bước TCP
Với bộ lọc `tcp.port == 5000` (@fig-ws-tcp), kết nối chat từ Vũ (cổng tạm 62862) tới cổng 5000 của Tuấn mở đầu bằng ba gói `SYN`, `SYN, ACK`, `ACK`, mất khoảng 3 ms. Ba gói này không mang dữ liệu và do hệ điều hành tự gửi khi Vũ gọi `connect()`. Gói có dữ liệu đầu tiên là frame `HI|vu|5000|chat\n` dài 16 byte; Tuấn trả `Ack = 17`, nghĩa là đã nhận đủ 16 byte và chờ byte thứ 17.

#figure(
  placement: auto,
  image("../images/ws-tcp.jpg", width: 80%),
  caption: [Bắt tay 3 bước rồi trao đổi frame `HI`],
) <fig-ws-tcp>

@pl-pcap phân tích thêm một frame `MSG`, các gói TCP tự gửi lại trên Wi-Fi và cách kết nối đóng bằng frame `BYE` rồi gói `RST`.

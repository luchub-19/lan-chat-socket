#import "../template.typ": todo, placeholder

= Kiểm thử và minh chứng Wireshark

== Kịch bản kiểm thử
Nhóm kiểm thử theo hai cách. Cách thứ nhất là chạy trên nhiều máy thật cùng kết nối một mạng Wi-Fi. Cách thứ hai là chạy nhiều bản trên một máy với cổng TCP khác nhau. Thư mục `tests/` có thêm các script kiểm thử tự động: `e2e_network.py` chạy hai bản chương trình thật rồi kiểm tra tìm nhau, chat tiếng Việt hai chiều, gửi file và ghi lịch sử; `e2e_multi.py` kiểm tra gửi nhiều người vẫn là từng frame `MSG` riêng.

Kịch bản 3–7 và phần báo offline của kịch bản 1 được chạy ngày 29/11/2026 trên máy của Khánh bằng script `report/kiem-thu/run.py`: ba bản chương trình thật (Vũ, Tuấn, Khánh; cổng TCP 5411–5413), script gõ lệnh vào từng bản và đọc kết quả. Máy này không nhận lại gói broadcast do chính nó gửi (Mục 8.2), nên mỗi bản dùng một cổng UDP riêng và script gửi gói `HELLO` đúng định dạng bằng unicast tới từng bản thay cho broadcast; toàn bộ phần TCP (chat, gửi file, xử lý lỗi) là thật. Log đầy đủ nằm cùng thư mục với script. Kịch bản 1–2 được kiểm trên ba máy thật (Arch Linux, Linux Mint, macOS) cùng một mạng Wi-Fi tối 29/11/2026, dùng broadcast thật và bấm giờ bằng tay. Gói broadcast thật giữa ba máy được kiểm bằng Wireshark ở Mục 6.2.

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
Nhóm bắt gói bằng Wireshark trên máy của Tuấn (`192.168.1.18`) ngày 28/11/2026, khi ba máy cùng chạy chương trình trong một mạng Wi-Fi `192.168.1.0/24`. Hai file bắt gói nộp kèm trong `report/captures/`; bảng chi tiết từng gói ở Phụ lục D.

Bộ lọc `udp.port == 9999` (@fig-ws-udp). Mỗi gói `HELLO` đi từ IP của máy gửi tới `192.168.1.255`, là địa chỉ broadcast của mạng `/24`, cổng đích 9999. Wireshark không có bộ giải mã cho giao thức của nhóm nên hiện payload dưới dạng `Data`; phần byte cho thấy đúng chuỗi văn bản `HELLO|<tên>|<cổng TCP>|<trạng thái>`.

#figure(
  placement: auto,
  image("../images/ws-udp.jpg", width: 100%),
  caption: [Gói chào UDP broadcast trong Wireshark],
) <fig-ws-udp>

- *Kích thước gói khớp với giao thức.* Gói `HELLO|tuan|5000|online` dài 64 byte = 14 byte Ethernet + 20 byte IP + 8 byte UDP + 22 byte payload. Gói UDP không cần ký tự kết thúc vì mỗi gói đã là một tin trọn vẹn.
- *Chu kỳ 3 giây.* Các gói của máy Tuấn cách nhau đúng 3,00 giây; máy Vũ (Windows) 3,07–3,28 giây vì bộ hẹn giờ của Windows kém chính xác hơn.
- *UDP có thể mất gói.* Có lúc hai gói liên tiếp của Khánh không tới máy bắt gói (khoảng trống 9 giây). Khoảng trống này vẫn dưới ngưỡng 10 giây nên Khánh không bị báo offline nhầm.

== Bắt tay 3 bước TCP
Bộ lọc `tcp.port == 5000` (@fig-ws-tcp), kết nối chat từ Vũ (cổng tạm 62862) tới cổng 5000 của Tuấn:

+ *Ba gói đầu là bắt tay 3 bước:* Vũ gửi `SYN`, Tuấn trả `SYN, ACK`, Vũ gửi `ACK`, mất khoảng 3 ms. Các gói này không có dữ liệu và do hệ điều hành tự gửi khi chương trình gọi `connect()` (bên Vũ) và trước khi `accept()` của Tuấn trả về.
+ *Sau đó là hai frame `HI`:* Vũ gửi `HI|vu|5000|chat\n` (16 byte), Tuấn trả lời `HI|tuan|5000|chat\n`. Đây là dữ liệu đầu tiên của chương trình trên kết nối.
+ *`Ack` = số byte đã nhận + 1:* sau 16 byte của Vũ, Tuấn trả `Ack = 17`, nghĩa là "đã nhận đủ tới byte 16, hãy gửi tiếp byte 17".

#figure(
  placement: auto,
  image("../images/ws-tcp.jpg", width: 100%),
  caption: [Bắt tay 3 bước rồi trao đổi frame `HI`],
) <fig-ws-tcp>

Phụ lục D phân tích thêm một frame `MSG` (độ dài trong header khớp số byte Wireshark đếm), các gói TCP tự gửi lại trên Wi-Fi mà tin không bị hiện trùng, và cách kết nối đóng bằng frame `BYE` rồi gói `RST`.

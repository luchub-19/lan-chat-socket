#import "../template.typ": todo, placeholder

= Hướng dẫn cài đặt và chạy

Yêu cầu Python 3.10 trở lên. Cài thư viện rồi chạy (trên Windows có thể dùng `py` thay cho `python`):

```bash
pip install -r requirements.txt
python src/lanchat.py --name Vũ
# Nhiều bản trên một máy: mỗi bản một cổng TCP
python src/lanchat.py --name Vũ    --port 5001
python src/lanchat.py --name Khánh --port 5002
```

Lưu ý khi chạy trên nhiều máy:
- Các máy phải ở cùng một mạng con. Mạng Wi-Fi nhóm dùng để thử (`192.168.1.0/24`) không chặn broadcast nên chạy được trực tiếp. Một số Wi-Fi công cộng khác bật chế độ cách ly máy khách (client isolation) và chặn broadcast; khi đó có thể dùng hotspot điện thoại.
- Trên Windows, lần chạy đầu cần cho phép Python qua Windows Firewall, nếu không sẽ không nhận được gói UDP.
- Kiểm thử tự động: `python tests/e2e_network.py` và `python tests/e2e_multi.py`.

= Đối chiếu yêu cầu đề bài

#figure(
  table(
    columns: (1fr, auto, auto),
    [Tiêu chí], [Điểm], [Vị trí trong báo cáo],
    [UDP discovery, danh sách online, trạng thái], [15], [@fig-online, @fig-away],
    [TCP chat (bất kỳ lúc nào, nhiều peer)], [20], [@fig-chat],
    [Gửi file có tiến độ, lưu đúng], [15], [@fig-file],
    [Giao diện: gõ không bị vỡ], [15], [@fig-ui],
    [Thiết kế giao thức và framing], [10], [@tab-frame],
    [Xử lý lỗi và ổn định], [10], [@tab-loi],
    [Báo cáo], [10], [@fig-kien-truc, @tab-thread, @tab-frame, @fig-ws-udp, @fig-ws-tcp, @tab-kho-khan],
    [Demo và chất lượng mã], [5], [Phụ lục A; thư mục `tests/`],
  ),
  caption: [Đối chiếu tiêu chí chấm điểm với nội dung báo cáo],
) <tab-rubric>

= Danh mục từ viết tắt

#figure(
  table(
    columns: (auto, 1fr),
    [Viết tắt], [Ý nghĩa],
    [LAN], [Local Area Network],
    [P2P], [Peer-to-Peer],
    [TCP], [Transmission Control Protocol],
    [UDP], [User Datagram Protocol],
    [UTF-8], [Unicode Transformation Format – 8-bit],
  ),
  caption: [Danh mục từ viết tắt],
) <tab-viet-tat>

= Phân tích chi tiết file bắt gói

Phụ lục này bổ sung cho Mục 6: liệt kê từng gói và giải thích các hiện tượng quan sát được trong hai file bắt gói.

== Dữ liệu bắt gói
Nhóm bắt gói bằng Wireshark trên máy của Tuấn (`192.168.1.18`, card `wlan0`) ngày 28/11/2026, khi ba máy cùng chạy chương trình trong một mạng Wi-Fi `192.168.1.0/24` (@tab-ws-may). Hai file bắt gói nộp kèm trong thư mục `report/captures/`:

- `shark.pcapng` (45,9 giây, 671 gói): ba máy phát `HELLO`, hai kết nối chat được mở và trao đổi tin nhắn.
- `goodbye.pcapng` (10,5 giây, 112 gói): Vũ gõ `/leave` để rời cuộc chat với Tuấn.

#figure(
  table(
    columns: (auto, auto, 1fr),
    [Địa chỉ IP], [Tên trong chương trình], [Ghi chú],
    [`192.168.1.18`], [`tuan`], [Máy bắt gói],
    [`192.168.1.16`], [`vu`], [TTL = 128, tức máy Windows],
    [`192.168.1.7`], [`khanh`], [TTL = 64 (Linux hoặc macOS)],
  ),
  caption: [Các máy xuất hiện trong file bắt gói],
) <tab-ws-may>

Trong file còn nhiều gói không thuộc chương trình (HTTPS, mDNS, SSDP, NetBIOS...). Bộ lọc `udp.port == 9999 || tcp.port == 5000` chỉ giữ lại gói của LAN Chat.

== Gói UDP
Cổng nguồn của gói `HELLO` (@fig-ws-udp) là cổng tạm do hệ điều hành chọn và giữ nguyên suốt phiên chạy (máy Tuấn luôn là 58781), vì chương trình dùng lại một socket gửi. @tab-ws-udp liệt kê một số gói đầu tiên.

#figure(
  table(
    columns: (auto, auto, auto, auto, 1fr),
    align: (right, right, left, right, left),
    [Gói], [Thời điểm (s)], [IP nguồn], [Độ dài], [Payload],
    [9], [0,409], [`192.168.1.7`], [60], [`BYEUDP|Khánh|5000`],
    [19], [1,247], [`192.168.1.18`], [64], [`HELLO|tuan|5000|online`],
    [71], [3,789], [`192.168.1.7`], [65], [`HELLO|khanh|5000|online`],
    [74], [4,248], [`192.168.1.18`], [64], [`HELLO|tuan|5000|online`],
    [85], [4,915], [`192.168.1.16`], [62], [`HELLO|vu|5000|online`],
    [99], [7,249], [`192.168.1.18`], [64], [`HELLO|tuan|5000|online`],
  ),
  caption: [Một số gói UDP đầu tiên trong `shark.pcapng`],
) <tab-ws-udp>

Ba điều đọc được từ các gói này:

- *Kích thước gói khớp với giao thức.* Gói 19 dài 64 byte = 14 byte Ethernet + 20 byte IP + 8 byte UDP + 22 byte payload, đúng bằng độ dài chuỗi `HELLO|tuan|5000|online`. Không có byte nào thừa: gói UDP không cần ký tự kết thúc vì mỗi gói đã là một tin trọn vẹn.
- *Chu kỳ 3 giây.* Máy Tuấn gửi 15 gói, các gói cách nhau 3,00 giây. Máy Vũ (Windows) cách nhau 3,07–3,28 giây, vì bộ hẹn giờ của Windows kém chính xác hơn. Cả ba máy đều nằm rất xa ngưỡng offline 10 giây.
- *`BYEUDP` hoạt động.* Gói 9 là `BYEUDP|Khánh|5000`: Khánh thoát bản chạy cũ bằng `/quit`. Khoảng 3,4 giây sau, bản chạy mới của Khánh (tên `khanh`) bắt đầu gửi `HELLO` từ một cổng nguồn khác (44528 thay vì 47410), chứng tỏ đó là một socket mới.

*UDP có thể mất gói.* Giữa gói `HELLO` lúc 21,8 giây và gói kế tiếp lúc 30,8 giây của máy Khánh có khoảng trống 9,0 giây: máy bắt gói đã không nhận được hai gói broadcast. Trên Wi-Fi, gói broadcast không được bên nhận xác nhận và không được gửi lại, nên mất là mất hẳn. Khoảng trống 9 giây vẫn nhỏ hơn ngưỡng 10 giây, nên Khánh không bị báo offline nhầm. Đây là lý do nhóm chọn ngưỡng khoảng ba chu kỳ: mất một hai gói liên tiếp vẫn chưa bị coi là rời mạng.

== Bắt tay 3 bước và frame TCP
Trong `shark.pcapng` có hai kết nối tới cổng 5000 của máy Tuấn: Vũ gọi từ cổng tạm 62862 (lúc 1,435 giây) và Khánh gọi từ cổng tạm 60480 (lúc 11,167 giây). @tab-ws-tcp là kết nối của Vũ. Các số `Seq`/`Ack` là số tương đối do Wireshark tính, bắt đầu từ 0.

#figure(
  table(
    columns: (auto, auto, auto, auto, auto, 1fr),
    align: (right, left, left, right, right, left),
    [Gói], [Chiều], [Cờ], [Seq], [Ack], [Dữ liệu],
    [20], [Vũ → Tuấn], [`SYN`], [0], [—], [—],
    [21], [Tuấn → Vũ], [`SYN, ACK`], [0], [1], [—],
    [24], [Vũ → Tuấn], [`ACK`], [1], [1], [—],
    [25], [Vũ → Tuấn], [`PSH, ACK`], [1], [1], [`HI|vu|5000|chat\n` (16 byte)],
    [26], [Tuấn → Vũ], [`ACK`], [1], [17], [—],
    [27], [Tuấn → Vũ], [`PSH, ACK`], [1], [17], [`HI|tuan|5000|chat\n` (18 byte)],
    [28], [Vũ → Tuấn], [`ACK`], [17], [19], [—],
  ),
  caption: [Mở kết nối chat giữa Vũ và Tuấn],
) <tab-ws-tcp>

Đọc bảng theo thứ tự:

+ *Gói 20–24 là bắt tay 3 bước.* Vũ gửi `SYN`, Tuấn trả `SYN, ACK`, Vũ gửi `ACK`. Ba gói này không có dữ liệu. Chúng do hệ điều hành tự gửi khi chương trình gọi `connect()` (bên Vũ) và trước khi `accept()` của Tuấn trả về; mã nguồn của nhóm không tự gửi gói nào trong số này. Cả ba gói mất khoảng 3 ms.
+ *Gói 25 và 27 là frame `HI` của hai bên.* Đây là dữ liệu đầu tiên của chương trình trên kết nối. Bên gọi gửi `HI` trước, bên nhận trả lời bằng `HI` của mình, và `purpose = chat` cho biết đây là kết nối chat chứ không phải kết nối gửi file.
+ *`Ack` = số byte đã nhận + 1.* Sau `HI|vu|5000|chat\n` dài 16 byte, Tuấn trả `Ack = 17` (gói 26), nghĩa là "đã nhận đủ tới byte 16, hãy gửi tiếp byte 17". Tương tự, `HI` của Tuấn dài 18 byte nên Vũ trả `Ack = 19`.

Khi có tin nhắn, mỗi dòng chat là một frame `MSG`. Ví dụ gói 283 chứa `MSG|23\nhi ong, ong an com chua`: header `MSG|23\n` dài 7 byte, payload dài 23 byte, tổng cộng 30 byte, nên `Seq` của Vũ tăng từ 17 lên 47 và Tuấn trả `Ack = 47` (gói 284). Độ dài trong header khớp đúng số byte payload mà Wireshark đếm được.

== Gửi lại gói trên TCP
Trên kết nối giữa Tuấn và Khánh, một số tin xuất hiện hai lần. Gói 339 và 340 cùng chứa `MSG|5\nhello`, cùng `Seq = 19`, cách nhau 202 ms; Wireshark đánh dấu gói 340 là _retransmission_ (gửi lại). Cặp 567–568 cũng vậy. Nguyên nhân: Tuấn chờ khoảng 200 ms (thời gian chờ tối thiểu của Linux) mà chưa thấy `ACK` qua Wi-Fi, nên TCP tự gửi lại. Gói `ACK` thứ hai của Khánh (342) mang tùy chọn D-SACK, báo rằng bản đầu đã tới nơi, tức là lần gửi lại này thừa.

Điều quan trọng là chương trình không bị ảnh hưởng: TCP bên nhận thấy hai đoạn trùng `Seq` thì bỏ bớt một, nên `recv()` chỉ trả `hello` một lần và màn hình chat không hiện tin trùng. Đây là khác biệt cơ bản với UDP ở phần trên: UDP mất gói `HELLO` thì mất luôn, còn TCP tự gửi lại và tự loại bản trùng mà ứng dụng không cần làm gì.

== Đóng kết nối
Trong `goodbye.pcapng`, Vũ gõ `/leave` (@fig-ws-bye, @tab-ws-bye).

#figure(
  image("../images/ws-bye.jpg", width: 100%),
  caption: [Frame `BYE` rồi gói `RST` khi rời cuộc chat],
) <fig-ws-bye> Wireshark bắt đầu ghi khi kết nối đã mở từ trước, nên các số `Seq`/`Ack` bắt đầu lại từ 1.

#figure(
  table(
    columns: (auto, auto, auto, 1fr),
    align: (right, left, left, left),
    [Gói], [Chiều], [Cờ], [Dữ liệu],
    [60], [Vũ → Tuấn], [`PSH, ACK`], [`BYE\n` (4 byte)],
    [61], [Vũ → Tuấn], [`RST, ACK`], [—],
    [62], [Tuấn → Vũ], [`ACK`], [—],
  ),
  caption: [Rời cuộc chat bằng `/leave`],
) <tab-ws-bye>

Frame `BYE` tới nơi trước. Thread nhận tin của Tuấn đọc được `BYE` thì thoát vòng lặp một cách bình thường (`_message_loop` trong `src/chat.py`), không hiện cảnh báo "disconnected" như khi mất kết nối thật. Ngay sau đó (cách 0,1 µs) máy Vũ gửi `RST` thay vì `FIN` như cách đóng thông thường. Chương trình chỉ gọi `close()` lên socket, trong khi thread nhận tin của Vũ vẫn đang chờ trong `recv()`; trên Windows, đóng socket trong tình huống này có thể khiến hệ điều hành hủy ngang kết nối bằng `RST`. Nhờ có frame `BYE` ở tầng ứng dụng, việc kết nối kết thúc bằng `RST` không làm mất thông tin: bên kia vẫn biết đây là rời đi có chủ ý.

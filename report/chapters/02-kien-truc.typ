#import "../template.typ": todo, placeholder

= Kiến trúc chương trình

== Mô hình ngang hàng
Chương trình không có máy chủ trung tâm: mỗi peer vừa là *server*, luôn mở một cổng TCP (mặc định 5000) để chờ người khác kết nối tới, vừa là *client*, chủ động kết nối tới người khác khi người dùng gõ `/chat`. Một peer được định danh bằng cặp `(địa chỉ IP, cổng TCP)` chứ không bằng tên, vì hai người có thể trùng tên và nhiều bản chương trình chạy trên cùng một máy thì có cùng IP.

Mỗi giao thức vận chuyển được dùng cho đúng việc nó làm tốt:

- *UDP* cho tìm nhau và trạng thái. Gói chào được phát định kỳ nên mất một gói cũng không sao, 3 giây sau có gói mới. UDP không cần thiết lập kết nối và gửi được broadcast tới mọi máy trong mạng con.
- *TCP* cho chat và gửi file. Tin nhắn và nội dung file không được mất hay đảo thứ tự, điều mà TCP bảo đảm.

#figure(
  image("../images/architecture.png", width: 85%),
  caption: [Kiến trúc một peer: phần UDP (tìm nhau) và phần TCP (chat, file) gặp nhau ở dữ liệu dùng chung],
) <fig-kien-truc>
// TODO: ảnh hiện tại mờ (576x381 px) và vẽ theo bản đặc tả nháp, cần thay sau.

== Các module mã nguồn
Mã nguồn chia theo nguyên tắc: tầng mạng không biết gì về cách hiển thị, tầng giao diện không mở socket. Mọi thông báo ra màn hình đi qua một cửa duy nhất là module `UI/ui.py`.

#figure(
  table(
    columns: (auto, 1fr, auto),
    [Module], [Nhiệm vụ], [Phụ trách],
    [`lanchat.py`], [Điểm vào: đọc `--name`, `--port`, khởi động các thành phần, dọn dẹp khi thoát], [Vũ],
    [`config.py`], [Hằng số dùng chung: cổng, chu kỳ, timeout, kích thước khối], [Khánh],
    [`protocol.py`], [Tạo và phân tích các gói `HELLO`, `BYEUDP`, `HI`, `MSG`, `FILE`, `BYE`], [Khánh],
    [`framing.py`], [Gửi frame; đọc header (`recv_line`) và đọc đủ N byte (`recv_exact`)], [Khánh],
    [`chat.py`], [Thread acceptor, bắt tay `HI`, vòng nhận tin, nhiều kết nối, chưa đọc], [Khánh],
    [`discovery.py`], [Phát và nghe gói chào UDP, danh sách online, xóa peer quá hạn], [Tuấn],
    [`filetransfer.py`], [Gửi/nhận file trên kết nối TCP riêng, tiến độ, file `.part`], [Tuấn],
    [`state.py`], [Dữ liệu dùng chung giữa các thread và khóa `state.lock`], [Khánh],
    [`UI/`], [Giao diện `prompt_toolkit`, bộ phân tích lệnh, `/help`], [Vũ],
    [`storage.py`, `settings.py`], [Lưu lịch sử chat, danh sách file, cấu hình vào `.chat_data/`], [Vũ],
  ),
  caption: [Các module chính trong thư mục `src/`],
) <tab-module>
// TODO: cả nhóm kiểm tra lại cột "Phụ trách" cho đúng người đã viết.

== Dữ liệu dùng chung
Các thread chia sẻ một số cấu trúc dữ liệu đặt trong `state.py`, đều được bảo vệ bởi một khóa chung `state.lock`:

- `peers`: danh sách người online, khóa là `(ip, cổng TCP)`, giá trị gồm tên, trạng thái và thời điểm nhận gói chào gần nhất (`last_seen`).
- `connections`: các kết nối chat đang mở, khóa là `(ip, cổng TCP)`, giá trị gồm socket và tên.
- `history` và `unread`: tin nhận được khi cuộc chat đó không mở, và số tin chưa đọc của từng người.
- `current`: người đang chat trên màn hình; `multi`: các người nhận được chọn khi gửi nhiều người.
- `shutdown`: một `threading.Event`, bật một lần khi thoát để mọi vòng lặp dừng lại.

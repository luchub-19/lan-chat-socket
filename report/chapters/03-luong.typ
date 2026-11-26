#import "../template.typ": todo, placeholder

= Mô hình thread

Các lệnh `input()`, `recvfrom()`, `accept()` và `recv()` đều *chặn*: thread gọi chúng phải đứng chờ cho tới khi có dữ liệu. Một thread chỉ chờ được một thứ tại một thời điểm, nên mỗi việc phải chờ được giao cho một thread riêng. Tất cả thread nền đều là `daemon`, nên không giữ chương trình lại khi thoát.

#figure(
  table(
    columns: (auto, auto, 1fr),
    [Thread], [Chờ sự kiện], [Nhiệm vụ],
    [Main], [Bàn phím], [Chạy giao diện `prompt_toolkit`, đọc lệnh, gửi tin nhắn],
    [`_broadcaster`], [Hẹn giờ 3 s], [Phát gói `HELLO` tới địa chỉ broadcast của từng card mạng],
    [`_listen_loop`], [Gói UDP], [Nhận `HELLO`/`BYEUDP`, cập nhật `peers`, báo online/offline],
    [`_reaper`], [Hẹn giờ 1 s], [Xóa peer không có gói chào quá 10 s, báo offline],
    [`tcp-acceptor`], [Kết nối mới], [`accept()` rồi tạo một `tcp-receiver` cho kết nối đó],
    [`tcp-receiver` (mỗi kết nối)], [Socket của kết nối], [Đọc `HI`; kết nối chat thì nhận `MSG`/`BYE`, kết nối file thì lưu file],
    [`file-sender` (mỗi lần gửi)], [—], [Mở kết nối riêng, gửi file theo khối 64 KB, cập nhật tiến độ],
  ),
  caption: [Các thread của một peer],
) <tab-thread>

Thread `_reaper` là thread thêm so với bảng mẫu của đề. Nhóm tách việc kiểm tra quá hạn ra khỏi `_listen_loop`, vì `_listen_loop` bị chặn ở `recvfrom()`: nếu mạng không còn gói nào đến thì nó không bao giờ có dịp kiểm tra. Bên khởi tạo cuộc chat (`/chat`) cũng chạy một thread nhận tin cho kết nối của mình, nên mỗi kết nối chat ở cả hai phía luôn có đúng một thread đọc.

== Đồng bộ dữ liệu
Mọi thao tác đọc hoặc ghi các cấu trúc trong `state.py` đều nằm trong `with state.lock:`. Nếu không có khóa, ví dụ `_reaper` đang xóa một peer đúng lúc giao diện duyệt danh sách để vẽ, Python sẽ báo lỗi `dictionary changed size during iteration`. Nhóm giữ hai quy tắc:

+ *Đoạn giữ khóa phải ngắn:* chỉ sao chép hoặc sửa dữ liệu. Không gọi `send()`, `recv()` hay in ra màn hình khi đang giữ khóa, vì `send()` có thể chặn khi mạng chậm và làm mọi thread khác cần khóa bị treo theo.
+ *Ai xóa kết nối khỏi `connections` thì người đó đóng socket* (hàm `_remove`). Nhờ vậy một socket không bị đóng hai lần, và thread cũ không đóng nhầm kết nối mới hơn của cùng một peer.

Màn hình là tài nguyên dùng chung thứ hai. Các thread không gọi `print()` trực tiếp mà gọi các hàm của `UI/ui.py` (`notice`, `chat_line`, `progress`...). Ở chế độ toàn màn hình, các hàm này ghi sự kiện vào một `ChatModel` có khóa riêng rồi yêu cầu vòng lặp sự kiện của `prompt_toolkit` vẽ lại, nên hai thread không bao giờ cùng ghi ra terminal.

== Vòng đời một kết nối chat
#figure(
  placeholder[Sơ đồ tuần tự: A `/chat` → kết nối TCP → `HI` ↔ `HI` → `MSG` ↔ `MSG` → `BYE`],
  caption: [Vòng đời một kết nối chat giữa hai peer],
) <fig-vong-doi>

+ A gõ `/chat B`. Nếu đã có kết nối với B (do B gọi tới trước) thì chỉ chuyển màn hình sang B và hiện các tin chưa đọc.
+ Nếu chưa có, A mở kết nối TCP tới `(ip, cổng)` của B với timeout 5 giây và gửi `HI|A|5000|chat`.
+ Thread acceptor của B nhận kết nối, tạo thread receiver; receiver đọc `HI`, trả lời bằng `HI` của B và ghi kết nối vào `connections`.
+ Hai bên trao đổi các frame `MSG`. Tin từ người đang mở thì hiện ngay; tin từ người khác thì vào `history`, tăng `unread` và hiện thông báo.
+ `/leave` gửi `BYE` rồi đóng socket. Bên kia nhận `BYE`, hoặc `recv()` trả về rỗng nếu A tắt ngang, thì báo người đó đã ngắt kết nối và dọn kết nối.

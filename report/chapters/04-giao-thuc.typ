#import "../template.typ": todo, placeholder

= Thiết kế giao thức

== Giao thức UDP: tìm nhau và trạng thái
Mỗi peer gửi một gói UDP dạng văn bản UTF-8 tới cổng 9999 mỗi 3 giây (@code-hello). Gói được gửi tới địa chỉ broadcast của *từng* card mạng đang bật (ví dụ `192.168.1.255`), tính từ địa chỉ IP và netmask; nếu không xác định được thì dùng `255.255.255.255`. Socket gửi bật `SO_BROADCAST`; socket nhận bật `SO_REUSEADDR` (và `SO_REUSEPORT` nếu hệ điều hành có) trước khi `bind(("", 9999))`, để nhiều bản chương trình trên cùng một máy cùng nghe được một cổng.

#figure(
  ```
  HELLO|<name>|<tcp_port>|<status>      ví dụ: HELLO|Khánh|5000|online
  BYEUDP|<name>|<tcp_port>              gửi khi /quit
  ```,
  caption: [Hai loại gói UDP],
) <code-hello>

Bên nhận xử lý như sau:

- Bỏ qua gói của chính mình, nhận ra nhờ cổng TCP trùng và IP nguồn là một địa chỉ của máy mình.
- Gói sai định dạng (sai số trường, cổng không phải số, trạng thái lạ, không giải mã được UTF-8) bị bỏ qua, không làm chương trình lỗi, vì UDP là dữ liệu không tin cậy từ bất kỳ ai trong mạng.
- Mỗi gói `HELLO` cập nhật `last_seen`, tên và trạng thái. Peer mới thì báo online; trạng thái đổi thì báo trạng thái mới.
- `/status` gửi `HELLO` mới ngay lập tức, không chờ hết chu kỳ 3 giây.
- `BYEUDP` là phần nhóm thêm: người thoát bằng `/quit` báo cho mọi người xóa ngay, không phải chờ 10 giây.

== Giao thức TCP: đóng khung (framing)
TCP là một dòng byte liên tục, không có ranh giới giữa các tin. Bên gửi gửi `"hello"` rồi `"hi"`, bên nhận có thể nhận `"hellohi"` trong một lần `recv()`, hoặc `"hel"` rồi `"lohi"`. Vì vậy mỗi frame của nhóm gồm *một dòng header kết thúc bằng `\n`*, theo sau (nếu có) là *đúng N byte payload* mà header đã báo trước (@tab-frame). Các trường trong header cách nhau bằng `|`; header dài quá 1024 byte bị coi là lỗi giao thức.

#figure(
  table(
    columns: (auto, auto, auto, 1fr),
    [Frame], [Header], [Payload], [Khi nào gửi],
    [Chào], [`HI|<name>|<port>|<purpose>`], [—], [Ngay sau khi kết nối; `purpose` là `chat` hoặc `file`],
    [Tin nhắn], [`MSG|<len>`], [`len` byte UTF-8], [Mỗi dòng chat],
    [File], [`FILE|<size>|<filename>`], [`size` byte], [Trên kết nối file, sau `HI`],
    [Kết thúc], [`BYE`], [—], [`/leave`, `/quit`],
  ),
  caption: [Các loại frame TCP],
) <tab-frame>

Ba quyết định thiết kế đáng chú ý:

- Độ dài tính bằng byte, không phải ký tự. Chuỗi `"Chào"` có 4 ký tự nhưng 5 byte UTF-8 (chữ `à` chiếm 2 byte); nếu tính theo ký tự, bên nhận đọc thiếu và các frame sau bị lệch. Bên gửi luôn mã hóa trước rồi mới lấy `len()`.
- Frame `HI` cho biết ai đang gọi. Khi `accept()` một kết nối, bên nhận chỉ biết IP và cổng *tạm* của bên gọi, không biết tên hay cổng lắng nghe. `HI` cho biết cả hai, đồng thời cho biết kết nối dùng để chat hay để gửi file.
- Tên file là trường cuối của header `FILE`, nên bên nhận tách bằng `split("|", 2)`: tên file có chứa `|` vẫn không làm lệch các trường. Bên nhận chỉ lấy phần tên (bỏ mọi đường dẫn), nên gói `FILE` không thể ghi file ra ngoài thư mục nhận.

== Đọc đúng một frame
Hai hàm trong `framing.py` đọc một frame:

- `recv_line` đọc từng byte cho tới khi gặp `\n`. Đọc từng byte thì chậm, nhưng header rất ngắn, và cách này không bao giờ đọc lố sang phần payload phía sau.
- `recv_exact` (@code-recv-exact) gọi `recv()` lặp lại cho tới khi đủ đúng `n` byte, vì một lần `recv(n)` có thể trả về ít hơn `n` byte @beej. Nếu `recv()` trả về chuỗi rỗng thì bên kia đã đóng kết nối, hàm ném `ConnectionClosed` thay vì lặp mãi.

#figure(
  ```python
  def recv_exact(sock, n):
      data = bytearray()
      while len(data) < n:
          chunk = sock.recv(n - len(data))
          if chunk == b"":
              raise ConnectionClosed(f"closed after {len(data)}/{n} bytes")
          data.extend(chunk)
      return bytes(data)
  ```,
  caption: [Hàm `recv_exact` (rút gọn từ `src/framing.py`)],
) <code-recv-exact>

== Gửi file trên kết nối riêng
Mỗi lần gửi file dùng một kết nối TCP *mới*, không dùng chung kết nối chat. Nếu dùng chung, trong lúc đẩy hàng MB dữ liệu file thì tin nhắn phải xếp hàng chờ phía sau. Bản cập nhật đề ngày 09/11 cho phép mô hình "một receiver cho mỗi kết nối" này.

+ `/send <file>` kiểm tra file tồn tại, rồi tạo thread `file-sender`.
+ Thread mở kết nối tới peer, gửi `HI|<tên>|<cổng>|file`, rồi `FILE|<size>|<tên file>`, rồi nội dung file theo từng khối 64 KB, cập nhật phần trăm sau mỗi khối.
+ Receiver bên nhận thấy `purpose = file` nên ghi dữ liệu vào `downloads/<tên>.part`. Khi nhận đủ `size` byte mới đổi tên bỏ đuôi `.part`; nếu trùng tên với file đã có thì thêm `(1)`, `(2)`...
+ Nếu kết nối đứt giữa chừng, file `.part` bị xóa. Nhờ vậy thư mục nhận không bao giờ có một file thiếu dữ liệu mà trông như file hoàn chỉnh.

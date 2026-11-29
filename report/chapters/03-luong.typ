#import "../template.typ": todo, placeholder

// Sơ đồ tuần tự vẽ tay: hai đường đời A, B; mỗi bước là một mũi tên.
// os: true = gói do hệ điều hành tự gửi (vẽ xám); note-a/note-b = chú thích hai bên.
#let seq-diagram(steps, w: 15cm, xa: 3.6cm, xb: 11.4cm, row: 0.9cm) = {
  set par(justify: false, leading: 0.35em)
  show raw: set text(size: 8pt)
  let head = 0.75cm
  let y0 = head + 0.25cm
  let h = y0 + steps.len() * row + 0.2cm
  let dashed = (thickness: 0.6pt, dash: "dashed", paint: luma(110))
  box(width: w, height: h, {
    for (x, name) in ((xa, [Peer A (gọi)]), (xb, [Peer B (đang nghe)])) {
      place(top + left, dx: x - 1.6cm,
        box(width: 3.2cm, height: head, stroke: 0.6pt, radius: 3pt,
          align(center + horizon, text(size: 9pt, weight: "bold", name))))
      place(top + left, line(start: (x, head), end: (x, h), stroke: dashed))
    }
    for (i, s) in steps.enumerate() {
      let y = y0 + i * row + row * 0.7
      let col = if s.at("os", default: false) { luma(120) } else { black }
      let (x0, x1) = if s.dir == "ab" { (xa, xb) } else { (xb, xa) }
      let d = if s.dir == "ab" { -1 } else { 1 }
      place(top + left, line(start: (x0, y), end: (x1 + d * 5pt, y), stroke: 0.8pt + col))
      place(top + left, polygon(fill: col, (x1, y), (x1 + d * 6pt, y - 2.8pt), (x1 + d * 6pt, y + 2.8pt)))
      place(top + left, dx: xa, dy: y - 0.4cm,
        box(width: xb - xa, align(center, text(size: 8.5pt, fill: col, s.label))))
      if "note-a" in s {
        place(top + left, dx: 0pt, dy: y - 0.25cm,
          box(width: xa - 0.25cm, align(right, text(size: 7.5pt, s.note-a))))
      }
      if "note-b" in s {
        place(top + left, dx: xb + 0.25cm, dy: y - 0.25cm,
          box(width: w - xb - 0.25cm, align(left, text(size: 7.5pt, s.note-b))))
      }
    }
  })
}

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
  kind: image,
  seq-diagram((
    (dir: "ab", label: [`SYN`], os: true, note-a: [`/chat B`: `connect()`, chờ tối đa 5 s]),
    (dir: "ba", label: [`SYN, ACK`], os: true),
    (dir: "ab", label: [`ACK`], os: true, note-b: [`accept()`, tạo thread receiver]),
    (dir: "ab", label: [`HI|A|5000|chat`], note-a: [tạo thread nhận tin]),
    (dir: "ba", label: [`HI|B|5000|chat`], note-b: [lưu vào `connections`]),
    (dir: "ab", label: [`MSG|<len>` + `len` byte], note-b: [hiện tin hoặc tăng `unread`]),
    (dir: "ba", label: [`MSG|<len>` + `len` byte]),
    (dir: "ab", label: [`BYE`], note-a: [`/leave`]),
    (dir: "ab", label: [đóng socket (`FIN` hoặc `RST`)], os: true, note-b: [thoát vòng nhận, dọn kết nối]),
  )),
  caption: [Vòng đời một kết nối chat giữa hai peer (mũi tên xám do hệ điều hành gửi)],
) <fig-vong-doi>

+ A gõ `/chat B`. Nếu đã có kết nối với B (do B gọi tới trước) thì chỉ chuyển màn hình sang B và hiện các tin chưa đọc.
+ Nếu chưa có, A mở kết nối TCP tới `(ip, cổng)` của B với timeout 5 giây và gửi `HI|A|5000|chat`.
+ Thread acceptor của B nhận kết nối, tạo thread receiver; receiver đọc `HI`, trả lời bằng `HI` của B và ghi kết nối vào `connections`.
+ Hai bên trao đổi các frame `MSG`. Tin từ người đang mở thì hiện ngay; tin từ người khác thì vào `history`, tăng `unread` và hiện thông báo.
+ `/leave` gửi `BYE` rồi đóng socket. Bên kia nhận `BYE`, hoặc `recv()` trả về rỗng nếu A tắt ngang, thì báo người đó đã ngắt kết nối và dọn kết nối.

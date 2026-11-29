#import "../template.typ": todo, placeholder

= Chức năng và giao diện

== Danh sách online và trạng thái
Cột *Online peers* bên trái màn hình luôn hiện danh sách người đang online, gồm tên, trạng thái, địa chỉ và tin gần nhất; lệnh `/list` vẫn được giữ để in bảng như đề yêu cầu. Khi có người vào mạng, đổi trạng thái hoặc quá 10 giây không có gói chào, chương trình hiện thông báo tương ứng. Một máy có nhiều card mạng (ví dụ vừa Wi-Fi vừa card ảo) gửi gói chào trên mỗi card, nên có thể hiện ra dưới nhiều IP; chương trình gộp các bản ghi có cùng tên và cổng TCP thành một dòng.

#place(auto, float: true, clearance: 1em, grid(
  columns: (1fr, 1fr),
  column-gutter: 1em,
  [#figure(
    image("../images/ui-online.jpg", width: 100%),
    caption: [Cột peer online và System Logs ghi các lần peer online, offline, rời mạng],
  ) <fig-online>],
  [#figure(
    kind: image,
    // TODO: thay dòng placeholder bằng image("../images/ui-away.png", width: 100%) khi có ảnh
    placeholder(height: 6cm)[Ảnh: một máy gõ `/status away`, máy khác thấy trạng thái away],
    caption: [Trạng thái `away` hiện ở máy khác],
  ) <fig-away>],
))

== Chat với nhiều peer
Người dùng mở chat bằng `/chat <tên|số>` hoặc chọn trong cột bên trái rồi nhấn Enter. Chương trình giữ đồng thời nhiều kết nối, mỗi người một lịch sử. Tin từ người không đang mở được lưu lại, kèm thông báo và số tin chưa đọc cạnh tên người đó (ví dụ `(4)` ở @fig-chat). Khi chuyển sang người đó, các tin chưa đọc hiện ra và bộ đếm về 0. `/leave` đóng cuộc chat hiện tại.

#figure(
  placement: auto,
  image("../images/ui-chat-unread.png", width: 80%),
  caption: [Tuấn đang chat với Khánh thì Vũ nhắn tới: hiện thông báo và 4 tin chưa đọc],
) <fig-chat>

== Gửi file
`/send <đường dẫn>` gửi file cho người đang chat. Thanh tiến độ ở đáy khung chat cập nhật phần trăm ở cả hai phía; người dùng vẫn chat bình thường trong lúc file đang gửi vì việc gửi chạy trên thread và kết nối riêng. File nhận được lưu trong thư mục `downloads/`.

#figure(
  placement: auto,
  image("../images/ui-file.png", width: 70%),
  caption: [Bảng file đã truyền (F7) và thanh tiến độ ở đáy khung chat; chat vẫn tiếp tục sau khi nhận file],
) <fig-file>

== Gõ không bị vỡ khi có tin đến
Đề yêu cầu dòng cuối màn hình luôn là dòng nhập; khi tin đến lúc đang gõ dở thì tin phải hiện phía trên và phần đã gõ được giữ nguyên. Nhóm dùng `prompt_toolkit` để dựng giao diện toàn màn hình: ô nhập là một vùng cố định ở đáy, khung chat là một vùng riêng phía trên. Thread mạng không ghi thẳng ra terminal mà đưa sự kiện vào `ChatModel` (có khóa); vòng lặp sự kiện của `prompt_toolkit` vẽ lại khung chat, còn nội dung ô nhập không bị đụng tới. Khi đầu vào/đầu ra không phải terminal (ví dụ lúc chạy test tự động), chương trình tự chuyển về chế độ in từng dòng.

#figure(
  placement: auto,
  image("../images/ui-typing.png", width: 70%),
  caption: [Giao diện chương trình: thanh tab và trạng thái, cột peer, khung chat, ô nhập đang gõ dở],
) <fig-ui>

== Tính năng mở rộng <sec-mo-rong>
Ngoài yêu cầu của đề, nhóm bổ sung một số tính năng; các tính năng này không thay đổi giao thức ở @tab-frame:

- *Giao diện nhiều tab* (F1–F4): Chat, History, Settings, Downloads; thanh trạng thái hiện cổng, tình trạng Firewall và độ trễ tới người đang chat.
- *Multi-Peer* (`/multi`): gửi một câu cho nhiều người. Ở tầng mạng đây vẫn là các frame `MSG` riêng trên từng kết nối 1-1, không có khái niệm nhóm.
- *Lịch sử và danh sách file lưu cục bộ* trong `.chat_data/`, khôi phục lại khi mở chương trình lần sau (`/history`, `/downloads`).
- *Trang cài đặt* (`/setting`): giao diện sáng/tối, âm báo, thư mục nhận file, chu kỳ phát gói chào.

== Xử lý lỗi
Mỗi vòng lặp của thread mạng đều được bọc trong `try/except`, nên lỗi của một kết nối chỉ kết thúc thread của kết nối đó và được báo ra màn hình, không làm cả chương trình dừng.

#figure(
  table(
    columns: (1fr, 1.4fr),
    [Tình huống], [Cách chương trình xử lý],
    [Peer đóng kết nối hoặc tắt ngang], [`recv()` trả về rỗng hoặc báo lỗi → báo người đó đã ngắt kết nối, xóa kết nối, quay về màn hình chính],
    [`/chat` tới người vừa offline], [Kết nối bị từ chối hoặc quá 5 giây → báo lỗi, chương trình chạy tiếp],
    [`/send` file không tồn tại], [Kiểm tra trước khi tạo thread → báo "File not found"],
    [Đứt kết nối khi đang nhận file], [Báo lỗi và xóa file `.part`],
    [Cổng TCP đã có chương trình khác dùng], [Báo lỗi và gợi ý chạy lại với `--port` khác],
    [Lệnh sai, thiếu tham số], [Hiện cách dùng đúng của lệnh],
    [Gói UDP hoặc header TCP sai định dạng], [UDP: bỏ qua. TCP: coi là lỗi giao thức và đóng kết nối đó],
    [Tên có ký tự `|` hoặc quá 32 ký tự], [Từ chối ngay lúc khởi động, vì `|` sẽ làm lệch các trường của gói tin],
  ),
  caption: [Các tình huống lỗi và cách xử lý],
) <tab-loi>

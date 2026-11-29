#import "../template.typ": todo, placeholder

= Chức năng và giao diện

== Danh sách online, chat và gửi file
Cột *Online peers* bên trái luôn hiện người đang online kèm trạng thái và địa chỉ; lệnh `/list` vẫn in bảng như đề yêu cầu. Khi có người vào mạng, đổi trạng thái hoặc quá 10 giây không có gói chào, System Logs ghi lại (@fig-online, @fig-away). Một máy có nhiều card mạng có thể hiện dưới nhiều IP; chương trình gộp các bản ghi cùng tên và cổng TCP thành một dòng.

#figure(
  image("../images/ui-online.jpg", width: 100%),
  caption: [Cột peer online và System Logs ghi các lần peer online, offline, rời mạng],
) <fig-online>

#figure(
  placement: auto,
  image("../images/ui-away.png", width: 100%),
  caption: [Màn hình của Tuấn ngay sau khi Vũ gõ `/status away`: Vũ chuyển sang away ở cột bên trái và trong System Logs],
) <fig-away>

Người dùng mở chat bằng `/chat <tên|số>` hoặc chọn trong cột bên trái. Chương trình giữ nhiều kết nối cùng lúc; tin từ người không đang mở được lưu lại, số tin chưa đọc hiện cạnh tên người đó (@fig-chat) và về 0 khi chuyển sang. `/send <file>` gửi file cho người đang chat; thanh tiến độ ở đáy khung chat cập nhật phần trăm ở cả hai phía (@fig-ui), file nhận được lưu trong `downloads/`.

#figure(
  placement: auto,
  image("../images/ui-chat-unread.png", width: 85%),
  caption: [Tuấn đang chat với Khánh thì Vũ nhắn tới: 4 tin chưa đọc],
) <fig-chat>

#figure(
  placement: auto,
  image("../images/ui-typing.png", width: 100%),
  caption: [Ô nhập đang gõ dở; đáy khung chat là thanh tiến độ gửi file],
) <fig-ui>

== Gõ không bị vỡ khi có tin đến <sec-go>
Nhóm chọn phương án (a) của đề là dùng `prompt_toolkit`, nhưng dựng giao diện toàn màn hình thay cho `patch_stdout()` của bản đầu (lý do ở @tab-kho-khan): ô nhập là một vùng cố định ở đáy, khung chat là vùng riêng phía trên. Thread mạng không ghi thẳng ra terminal mà đưa sự kiện vào `ChatModel` (có khóa); vòng lặp sự kiện của `prompt_toolkit` chỉ vẽ lại khung chat, nên phần đang gõ dở được giữ nguyên (@fig-ui). Khi đầu vào/đầu ra không phải terminal (lúc chạy test tự động), chương trình tự chuyển về chế độ in từng dòng.

== Xử lý lỗi
Mỗi vòng lặp của thread mạng đều được bọc trong `try/except`, nên lỗi của một kết nối chỉ kết thúc thread của kết nối đó và được báo ra màn hình, không làm cả chương trình dừng.

#figure(
  table(
    columns: (1fr, 1.4fr),
    [Tình huống], [Cách chương trình xử lý],
    [Peer gõ `/leave` hoặc `/quit` (gửi `BYE`)], [Báo "… đã rời cuộc chat", đóng kết nối, quay về màn hình chính],
    [Peer tắt ngang, mất mạng], [`recv()` trả về rỗng hoặc báo lỗi → báo "… đã ngắt kết nối", xóa kết nối, quay về màn hình chính],
    [`/chat` tới người vừa offline], [Kết nối bị từ chối hoặc quá 5 giây → báo lỗi, chương trình chạy tiếp],
    [`/send` file không tồn tại], [Kiểm tra trước khi tạo thread → báo "Không tìm thấy file"],
    [Đứt kết nối khi đang nhận file], [Báo lỗi và xóa file `.part`],
    [Cổng TCP đã có chương trình khác dùng], [Báo lỗi và gợi ý chạy lại với `--port` khác],
    [Lệnh sai, thiếu tham số], [Hiện cách dùng đúng của lệnh],
    [Gói UDP hoặc header TCP sai định dạng], [UDP: bỏ qua. TCP: coi là lỗi giao thức và đóng kết nối đó],
    [Tên có ký tự `|` hoặc quá 32 ký tự], [Từ chối ngay lúc khởi động, vì `|` sẽ làm lệch các trường của gói tin],
  ),
  caption: [Các tình huống lỗi và cách xử lý],
) <tab-loi>

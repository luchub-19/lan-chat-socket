#import "../template.typ": todo, placeholder

= Khó khăn và cách giải quyết

// Các dòng dưới đây suy ra từ mã nguồn và lịch sử commit; cả nhóm kiểm tra lại,
// bỏ dòng không đúng và thêm khó khăn thật đã gặp (Wi-Fi trường, Firewall...).
#figure(
  table(
    columns: (1fr, 1.2fr, 1.4fr),
    [Vấn đề], [Nguyên nhân], [Cách giải quyết],
    [Máy Windows không nhận hoặc không gửi được broadcast],
    [Windows Firewall chặn Python; trên Windows `psutil` không trả về địa chỉ broadcast của card mạng],
    [Cho Python qua Firewall; tự tính địa chỉ broadcast từ IP và netmask, bỏ qua card mạng đang tắt],

    [Wi-Fi của trường chặn gói broadcast],
    [Mạng công cộng thường cách ly các máy với nhau],
    [Thử nghiệm qua hotspot điện thoại #todo[xác nhận]],

    [Một người hiện thành nhiều dòng trong danh sách],
    [Máy có nhiều card mạng gửi gói chào trên mỗi card nên có nhiều IP],
    [Gộp theo cặp (tên, cổng TCP), giữ bản ghi mới nhất],

    [Chạy nhiều bản trên một máy thì bản sau không nghe được UDP],
    [Cổng 9999 đã bị bản trước `bind`],
    [Bật `SO_REUSEADDR`/`SO_REUSEPORT` trước khi `bind`],

    [Tin tiếng Việt bị cắt hoặc frame sau bị lệch],
    [Tính độ dài theo ký tự thay vì byte UTF-8],
    [Luôn mã hóa trước rồi lấy độ dài byte; đọc bằng `recv_exact`],

    [Đọc header lấn sang dữ liệu file],
    [Một lần `recv()` lớn có thể nuốt luôn phần payload phía sau],
    [`recv_line` đọc từng byte cho tới `\n`],

    [Tin đến làm vỡ dòng đang gõ],
    [Nhiều thread cùng in ra terminal],
    [Giao diện `prompt_toolkit` toàn màn hình; mọi thread chỉ gửi sự kiện qua `UI/ui.py`],

    [Lỗi `UnicodeEncodeError` khi chạy test trên Windows],
    [Khi đầu ra bị chuyển hướng, Windows dùng bảng mã cp1252],
    [Ép `stdout`/`stderr` dùng UTF-8 lúc khởi động],
  ),
  caption: [Khó khăn gặp phải và cách giải quyết],
) <tab-kho-khan>

Về làm việc nhóm: mỗi module có một người phụ trách và một người review cố định; nhánh `main` chỉ nhận thay đổi qua pull request đã được review. Mỗi tuần, người phụ trách trình bày lại module của mình cho hai người còn lại, để cả ba người đều giải thích được mọi phần khi vấn đáp.

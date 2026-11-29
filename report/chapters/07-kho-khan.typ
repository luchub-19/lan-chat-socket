#import "../template.typ": todo, placeholder

= Khó khăn và cách giải quyết

#figure(
  table(
    columns: (1fr, 1.2fr, 1.4fr),
    [Vấn đề], [Nguyên nhân], [Cách giải quyết],
    [Máy Windows của Vũ không phát được gói chào],
    [`psutil` trên Windows không trả về địa chỉ broadcast; card tắt vẫn được liệt kê],
    [Tự tính địa chỉ broadcast từ IP và netmask, bỏ qua card mạng đang tắt],

    [Một người hiện thành nhiều dòng trong danh sách],
    [Máy có nhiều card mạng gửi gói chào trên mỗi card nên có nhiều IP],
    [Gộp theo cặp (tên, cổng TCP), giữ bản ghi mới nhất],

    [Chạy nhiều bản trên một máy thì bản sau không nghe được UDP],
    [Cổng 9999 đã bị bản trước `bind`],
    [Bật `SO_REUSEADDR`/`SO_REUSEPORT` trước khi `bind`],

    [Tin tiếng Việt bị cắt hoặc frame sau bị lệch],
    [Tính độ dài theo ký tự thay vì byte UTF-8],
    [Luôn mã hóa trước rồi lấy độ dài byte; đọc bằng `recv_exact`],

    [Màu chữ hiện thành chuỗi `?[38;5;117m`],
    [`patch_stdout()` mặc định đổi ký tự ESC thành `?`],
    [Dùng `patch_stdout(raw=True)`],

    [Khung System Logs không hiện log mới, PageUp không cuộn],
    [Bộ nhớ đệm khung chat dùng khóa thiếu vị trí cuộn và chiều cao khung],
    [Chỉ lưu đệm phần tốn CPU (các dòng bong bóng chat), vẽ lại phần cắt theo cuộn mỗi khung hình],

    [`UnicodeEncodeError` khi chạy test trên Windows],
    [Khi đầu ra bị chuyển hướng, Windows dùng bảng mã cp1252],
    [Ép `stdout`/`stderr` dùng UTF-8 lúc khởi động],

    [Nhiều bản trên máy Arch Linux không thấy nhau],
    [Gói broadcast do máy gửi không quay về chính máy đó],
    [Kiểm thử tìm nhau trên nhiều máy thật; script kiểm thử một máy gửi gói chào bằng unicast],
  ),
  caption: [Khó khăn gặp phải và cách giải quyết],
) <tab-kho-khan>

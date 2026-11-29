#import "../template.typ": todo, placeholder

= Khó khăn và cách giải quyết

#figure(
  table(
    columns: (1fr, 1.2fr, 1.4fr),
    table.header([Vấn đề], [Nguyên nhân], [Cách giải quyết]),
    [Máy Windows của Vũ không phát được gói chào],
    [`psutil` trên Windows không trả về địa chỉ broadcast; liệt kê cả card tắt],
    [Tự tính địa chỉ broadcast từ IP và netmask, bỏ qua card mạng đang tắt],

    [Màu chữ hiện thành chuỗi `?[38;5;117m`],
    [Bản đầu dùng `patch_stdout()`, hàm này mặc định đổi ký tự ESC thành `?`],
    [Tạm sửa bằng `raw=True`; bản cuối bỏ hẳn `patch_stdout()`, dựng giao diện toàn màn hình (@sec-go)],

    [System Logs không hiện log mới, PageUp không cuộn],
    [Khóa bộ nhớ đệm khung chat thiếu vị trí cuộn và chiều cao],
    [Chỉ lưu đệm bong bóng chat, phần cuộn vẽ lại mỗi lần],

    [Tin từ người không đang mở bị hiện và lưu hai lần],
    [Tin được đưa vào khung chat qua hai đường],
    [Chỉ thêm qua `_sync_chat_histories()`],

    [Nhiều bản trên máy Arch Linux không thấy nhau],
    [Gói broadcast do máy gửi không quay về chính máy đó],
    [Thử trên nhiều máy thật; script một máy gửi `HELLO` unicast],
  ),
  caption: [Khó khăn gặp phải và cách giải quyết],
) <tab-kho-khan>

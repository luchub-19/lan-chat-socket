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
- Các máy phải ở cùng một mạng con. Wi-Fi của trường không chặn broadcast nên chạy được trực tiếp. Một số Wi-Fi công cộng khác bật chế độ cách ly máy khách (client isolation) và chặn broadcast; khi đó có thể dùng hotspot điện thoại.
- Trên Windows, lần chạy đầu cần cho phép Python qua Windows Firewall, nếu không sẽ không nhận được gói UDP.
- Kiểm thử tự động: `python tests/e2e_network.py` và `python tests/e2e_multi.py`.

= Đối chiếu yêu cầu đề bài

#figure(
  table(
    columns: (1fr, auto, auto),
    [Tiêu chí], [Điểm], [Vị trí trong báo cáo],
    [UDP discovery, danh sách online, trạng thái], [15], [@fig-online],
    [TCP chat (bất kỳ lúc nào, nhiều peer)], [20], [@fig-chat],
    [Gửi file có tiến độ, lưu đúng], [15], [@fig-file],
    [Giao diện: gõ không bị vỡ], [15], [@fig-ui],
    [Thiết kế giao thức và framing], [10], [@tab-frame],
    [Xử lý lỗi và ổn định], [10], [@tab-loi],
    [Báo cáo], [10], [—],
    [Demo và chất lượng mã], [5], [—],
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

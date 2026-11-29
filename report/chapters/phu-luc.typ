#import "../template.typ": todo, placeholder

= Hướng dẫn cài đặt và chạy <pl-cai-dat>

Yêu cầu Python 3.10 trở lên. Cài thư viện rồi chạy (trên Windows có thể dùng `py` thay cho `python`):

```bash
pip install -r requirements.txt
python src/lanchat.py --name Vũ
# Nhiều bản trên một máy: mỗi bản một cổng TCP
python src/lanchat.py --name Vũ    --port 5001
python src/lanchat.py --name Khánh --port 5002
```

Lưu ý khi chạy trên nhiều máy:
- Các máy phải ở cùng một mạng con. Mạng Wi-Fi nhóm dùng để thử (`192.168.1.0/24`) không chặn broadcast nên chạy được trực tiếp. Một số Wi-Fi công cộng khác bật chế độ cách ly máy khách (client isolation) và chặn broadcast; khi đó có thể dùng hotspot điện thoại.
- Trên Windows, lần chạy đầu cần cho phép Python qua Windows Firewall, nếu không sẽ không nhận được gói UDP.
- Kiểm thử tự động: `python tests/e2e_network.py` và `python tests/e2e_multi.py`.

= Đối chiếu yêu cầu đề bài <pl-rubric>

#figure(
  table(
    columns: (1fr, auto, auto),
    [Tiêu chí], [Điểm], [Vị trí trong báo cáo],
    [UDP discovery, danh sách online, trạng thái], [15], [@fig-online, @fig-away],
    [TCP chat (bất kỳ lúc nào, nhiều peer)], [20], [@fig-chat],
    [Gửi file có tiến độ, lưu đúng], [15], [@fig-ui],
    [Giao diện: gõ không bị vỡ], [15], [@fig-ui],
    [Thiết kế giao thức và framing], [10], [@tab-frame],
    [Xử lý lỗi và ổn định], [10], [@tab-loi],
    [Báo cáo], [10], [@fig-kien-truc, @tab-thread, @tab-frame, @fig-ws-udp, @fig-ws-tcp, @tab-kho-khan],
    [Demo và chất lượng mã], [5], [@pl-cai-dat; thư mục `tests/`],
  ),
  caption: [Đối chiếu tiêu chí chấm điểm với nội dung báo cáo],
) <tab-rubric>

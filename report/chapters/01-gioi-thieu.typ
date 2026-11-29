#import "../template.typ": todo, placeholder

= Giới thiệu đồ án

== Mục tiêu
Đồ án xây dựng *LAN Chat & File Sharing*, một chương trình chat ngang hàng (peer-to-peer) chạy trong terminal, viết bằng Python. Mọi người dùng chạy cùng một chương trình và không cần máy chủ trung tâm. Chương trình tự tìm các máy khác trong cùng mạng LAN, hiển thị ai đang online, cho phép chat với nhiều người cùng lúc và gửi file kèm phần trăm tiến độ.

Qua đồ án, nhóm thực hành các nội dung chính của lập trình socket: phân biệt TCP (hướng kết nối, tin cậy, dòng byte) với UDP (không kết nối, gói tin độc lập); tạo, `bind` và dùng socket TCP/UDP, kể cả UDP broadcast; tự thiết kế giao thức tầng ứng dụng có đóng khung (framing) trên dòng byte TCP; xử lý nhiều kết nối đồng thời bằng thread; giữ giao diện không bị vỡ khi tin nhắn đến lúc người dùng đang gõ; và xử lý các lỗi như mất kết nối, hết thời gian chờ hay dữ liệu đến không đủ.

== Phạm vi
Chương trình đáp ứng đủ bốn nhóm chức năng của đề:

- *Tìm nhau (UDP):* mỗi máy phát gói chào mỗi 3 giây, giữ danh sách người online và tự xóa người im lặng quá 10 giây.
- *Trạng thái (UDP):* người dùng đổi giữa `online` và `away`; trạng thái đi kèm gói chào.
- *Chat (TCP):* chat với nhiều người cùng lúc; tin từ người không đang mở được lưu lại và đếm số tin chưa đọc.
- *Gửi file (TCP):* gửi file cho người đang chat, hiển thị phần trăm tiến độ, lưu vào thư mục `downloads/`; chat vẫn hoạt động trong lúc gửi.

Ngoài yêu cầu của đề, nhóm làm thêm giao diện toàn màn hình nhiều tab, gửi một tin cho nhiều người (Multi-Peer), lưu lịch sử chat giữa các lần chạy và trang cài đặt. Phần này được tóm tắt ngắn ở @sec-mo-rong.

== Môi trường thực hiện

#figure(
  table(
    columns: (auto, 1fr),
    [Thành phần], [Chi tiết],
    [Ngôn ngữ], [Python 3.10+; dùng thư viện chuẩn `socket`, `threading` @python-socket @python-threading],
    [Thư viện ngoài], [`prompt_toolkit` (giao diện terminal) @prompt-toolkit, `psutil` (liệt kê card mạng)],
    [Hệ điều hành], [Khánh: Arch Linux; Tuấn: Linux (KDE, chạy trong distrobox); Vũ: Windows],
    [Mạng thử nghiệm], [Một mạng Wi-Fi qua router thông thường (`192.168.1.0/24`, không chặn broadcast); 3 máy],
    [Công cụ], [Wireshark, `nc` (netcat), Git/GitHub],
  ),
  caption: [Môi trường và công cụ sử dụng],
) <tab-moi-truong>

== Cấu trúc báo cáo
Mục 2 trình bày kiến trúc chương trình và các module. Mục 3 mô tả mô hình thread và cách đồng bộ dữ liệu dùng chung. Mục 4 đặc tả giao thức UDP và TCP. Mục 5 trình bày các chức năng, giao diện và cách xử lý lỗi. Mục 6 là kiểm thử và ảnh Wireshark. Mục 7 tổng hợp khó khăn và cách giải quyết; Mục 8 kết luận. Phụ lục hướng dẫn cài đặt, đối chiếu tiêu chí chấm điểm, liệt kê từ viết tắt và phân tích chi tiết file bắt gói.

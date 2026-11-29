#import "../template.typ": todo, placeholder

= Giới thiệu đồ án

== Mục tiêu
Đồ án xây dựng *LAN Chat & File Sharing*, một chương trình chat ngang hàng (peer-to-peer) chạy trong terminal, viết bằng Python. Mọi người dùng chạy cùng một chương trình và không cần máy chủ trung tâm. Chương trình tự tìm các máy khác trong cùng mạng LAN, hiển thị ai đang online, cho phép chat với nhiều người cùng lúc và gửi file kèm phần trăm tiến độ.

Qua đồ án, nhóm thực hành phần cốt lõi của lập trình socket: dùng UDP broadcast để tìm nhau, tự thiết kế cách đóng khung tin nhắn trên dòng byte TCP, chạy nhiều kết nối cùng lúc bằng thread và xử lý khi mạng đứt giữa chừng.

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
    [Hệ điều hành], [Khánh: Arch Linux; Tuấn: Gentoo Linux (KDE, chạy chương trình trong distrobox); Vũ: Windows 11 Home],
    [Mạng thử nghiệm], [Một mạng Wi-Fi qua router thông thường (`192.168.1.0/24`, không chặn broadcast); 3 máy],
    [Công cụ], [Wireshark, `nc` (netcat), Git/GitHub],
  ),
  caption: [Môi trường và công cụ sử dụng],
) <tab-moi-truong>

#import "../template.typ": todo, placeholder

= Giới thiệu đồ án

== Mục tiêu
Đồ án xây dựng *LAN Chat & File Sharing*, một chương trình chat ngang hàng (peer-to-peer) chạy trong terminal, viết bằng Python. Mọi người dùng chạy cùng một chương trình và không cần máy chủ trung tâm. Chương trình tự tìm các máy khác trong cùng mạng LAN, hiển thị ai đang online, cho phép chat với nhiều người cùng lúc và gửi file kèm phần trăm tiến độ.

Qua đồ án, nhóm thực hành phần cốt lõi của lập trình socket: dùng UDP broadcast để tìm nhau, tự thiết kế cách đóng khung tin nhắn trên dòng byte TCP, chạy nhiều kết nối cùng lúc bằng thread và xử lý khi mạng đứt giữa chừng.

== Phạm vi
Chương trình đáp ứng đủ bốn nhóm chức năng của đề: tìm nhau qua UDP (gói chào mỗi 3 giây, xóa người im lặng quá 10 giây), trạng thái `online`/`away` đi kèm gói chào, chat TCP với nhiều người cùng lúc có đếm tin chưa đọc, và gửi file TCP có phần trăm tiến độ trong khi vẫn chat được. Ngoài ra nhóm làm thêm giao diện nhiều tab, lệnh `/multi` gửi một câu cho nhiều người (vẫn là từng frame `MSG` riêng trên từng kết nối) và lưu lịch sử chat vào `.chat_data/`.

== Môi trường thực hiện

#figure(
  table(
    columns: (auto, 1fr),
    [Thành phần], [Chi tiết],
    [Ngôn ngữ], [Python 3.10+; dùng thư viện chuẩn `socket`, `threading` @python-socket @python-threading],
    [Thư viện ngoài], [`prompt_toolkit` (giao diện terminal) @prompt-toolkit, `psutil` (liệt kê card mạng)],
    [Hệ điều hành], [Khánh: Arch Linux; Tuấn: Gentoo Linux (KDE), chạy chương trình trong sandbox firejail, mạng của sandbox cấu hình bằng lệnh `nft`; Vũ: Windows 11 Home],
    [Mạng thử nghiệm], [Một mạng Wi-Fi qua router thông thường (`192.168.1.0/24`, không chặn broadcast); 3 máy],
    [Công cụ], [Wireshark 4.6.9 (bắt gói bằng `dumpcap` qua BPF), `nc` (netcat), Git/GitHub],
  ),
  caption: [Môi trường và công cụ sử dụng],
) <tab-moi-truong>

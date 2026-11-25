#import "../template.typ": todo, placeholder

= Kết luận

== Kết quả đạt được
Nhóm đã hoàn thành chương trình chat ngang hàng đáp ứng các yêu cầu của đề. UDP broadcast dùng để tìm nhau và báo trạng thái. TCP dùng cho chat với nhiều người và gửi file có tiến độ. Giao thức tự thiết kế có đóng khung theo độ dài byte. Mô hình đa luồng có khóa bảo vệ dữ liệu chung, giao diện không bị vỡ khi tin đến, và các lỗi mạng thường gặp đều được xử lý. Phụ lục B đối chiếu từng tiêu chí chấm điểm với nội dung báo cáo.

== Hạn chế và hướng phát triển
- Tin nhắn và file được gửi dạng rõ, không mã hóa; ai bắt gói trong cùng mạng đều đọc được (có thể thấy ngay bằng Wireshark). Hướng phát triển: dùng TLS (`ssl`) cho kết nối TCP.
- Không xác thực danh tính: bất kỳ máy nào cũng gửi được gói `HELLO` mang tên người khác.
- Chỉ tìm được nhau trong cùng mạng con, vì gói broadcast không đi qua router.
- Không có xác nhận đã nhận tin ở tầng ứng dụng; tin gửi lúc kết nối vừa đứt có thể bị mất.
#todo[thêm hạn chế nhóm tự thấy khi demo]

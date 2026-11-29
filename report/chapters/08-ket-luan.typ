#import "../template.typ": todo, placeholder

= Kết luận

== Kết quả đạt được
Chương trình đáp ứng các yêu cầu của đề: UDP broadcast để tìm nhau và báo trạng thái, TCP cho chat nhiều người và gửi file có tiến độ, giao thức đóng khung theo độ dài byte, các thread dùng chung dữ liệu qua một khóa, giao diện không vỡ khi tin đến và các lỗi mạng thường gặp đều được xử lý. @pl-rubric đối chiếu từng tiêu chí chấm điểm với nội dung báo cáo.

== Hạn chế và hướng phát triển
- Tin nhắn và file gửi dạng rõ, ai bắt gói trong mạng cũng đọc được; cũng không có xác thực, nên bất kỳ máy nào cũng gửi được gói `HELLO` mang tên người khác. Hướng phát triển: dùng TLS (`ssl`) cho kết nối TCP.
- Chỉ tìm được nhau trong cùng mạng con, vì gói broadcast không đi qua router.
- Không có xác nhận đã nhận tin ở tầng ứng dụng; tin gửi đúng lúc kết nối đứt có thể mất.
- Ngưỡng offline 10 giây chỉ chịu được mất khoảng hai gói `HELLO` liên tiếp. Trên Wi-Fi yếu, một peer có thể bị báo offline rồi online lại.
- Đôi khi tin nhận được hiện và lưu hai lần, dù Wireshark chỉ thấy một frame `MSG`; lỗi ở phía nhận, chưa sửa.

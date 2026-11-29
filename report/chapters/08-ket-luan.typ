#import "../template.typ": todo, placeholder

= Kết luận

== Kết quả đạt được
Nhóm đã hoàn thành chương trình chat ngang hàng đáp ứng các yêu cầu của đề. UDP broadcast dùng để tìm nhau và báo trạng thái. TCP dùng cho chat với nhiều người và gửi file có tiến độ. Giao thức tự thiết kế có đóng khung theo độ dài byte. Mô hình đa luồng có khóa bảo vệ dữ liệu chung, giao diện không bị vỡ khi tin đến, và các lỗi mạng thường gặp đều được xử lý. Phụ lục B đối chiếu từng tiêu chí chấm điểm với nội dung báo cáo.

== Hạn chế và hướng phát triển
- Tin nhắn và file được gửi dạng rõ, không mã hóa; ai bắt gói trong cùng mạng đều đọc được (có thể thấy ngay bằng Wireshark). Hướng phát triển: dùng TLS (`ssl`) cho kết nối TCP.
- Không xác thực danh tính: bất kỳ máy nào cũng gửi được gói `HELLO` mang tên người khác.
- Chỉ tìm được nhau trong cùng mạng con, vì gói broadcast không đi qua router.
- Không có xác nhận đã nhận tin ở tầng ứng dụng; tin gửi lúc kết nối vừa đứt có thể bị mất.
- Ngưỡng offline 10 giây chỉ chịu được mất khoảng hai gói `HELLO` liên tiếp. Trên Wi-Fi yếu, một peer có thể bị báo offline rồi online lại dù chưa rời mạng.
- Trên một số máy Linux, gói broadcast do chính máy gửi không quay về các bản chương trình khác trên cùng máy (gửi unicast hoặc tới `127.255.255.255` thì vẫn nhận được). Khi đó chạy nhiều bản trên một máy không thấy nhau, và `tests/e2e_network.py` thất bại ở bước tìm nhau; chạy trên nhiều máy thật thì không gặp.
- Trong một số lần chạy thử, tin nhận được hiện và lưu hai lần (hai bản cách nhau khoảng 20 ms), dù Wireshark cho thấy bên gửi chỉ gửi một frame `MSG`. Lỗi nằm ở phía nhận hoặc hiển thị và chưa được sửa.

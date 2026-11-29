#import "../template.typ": todo, placeholder

= Kết luận

Chương trình đáp ứng đủ yêu cầu của đề (đối chiếu ở @pl-rubric): tìm nhau và báo trạng thái qua UDP broadcast, chat nhiều người và gửi file có tiến độ qua TCP với framing theo độ dài byte, dữ liệu chung có khóa, giao diện không vỡ khi tin đến và xử lý các lỗi mạng thường gặp. Hướng phát triển tiếp theo:

- Mã hóa kết nối TCP bằng TLS (`ssl`) và xác thực người dùng; hiện tin nhắn đi dạng rõ, như thấy ở @fig-ws-tcp.
- Tìm nhau giữa nhiều mạng con; broadcast theo đề chỉ đi trong một mạng LAN.
- Cho người dùng chỉnh ngưỡng offline; ngưỡng 10 giây của đề chịu được mất hai gói `HELLO` liên tiếp, hợp với tính chất "mất gói chấp nhận được" của UDP.

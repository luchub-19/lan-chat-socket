# LAN Chat & File Sharing

Đồ án Socket môn Mạng máy tính (HCMUS): chương trình chat ngang hàng (P2P) chạy trong terminal, viết bằng Python, không có server trung tâm. Mỗi máy chạy cùng một chương trình: dùng **UDP broadcast** để tự tìm nhau và báo trạng thái online/away, dùng **TCP** để chat với nhiều người cùng lúc và gửi file có hiển thị % tiến độ. Hạn nộp: **CN 29/11/2026**.

## Thành viên

| Thành viên | GitHub | Module (owner) | Reviewer cố định |
| :--- | :--- | :--- | :--- |
| Nguyễn Quốc Khánh | [@luchub-19](https://github.com/luchub-19) | Giao thức + TCP chat | Đàm Anh Tuấn |
| Đàm Anh Tuấn | (cập nhật sau) | UDP discovery + gửi file | Đỗ Tấn Hoàng Vũ |
| Đỗ Tấn Hoàng Vũ | [@HVux-ux](https://github.com/HVux-ux) | Giao diện + README/báo cáo | Nguyễn Quốc Khánh |

## Tài liệu

- [Tổng quan nhóm](docs/tong-quan.md): đồ án là gì, phân công, quy trình, timeline
- [Đặc tả giao thức + interface](docs/dac-ta.md): giao thức UDP/TCP, cấu trúc code, hàm giao tiếp giữa module
- [Khung ứng dụng + hợp đồng hàm + luồng UI](docs/khung-ung-dung.md): hằng số HOST/PORT, thread, chữ ký hàm giữa các module, thiết kế giao diện terminal
- [skeleton/](skeleton/README.md): bản giao việc 5 module (`state`, `protocol` → `src/framing.py`, `chat`, `discovery`, `filetransfer`) — chữ ký hàm + `TODO`, chỉ để tham khảo, **không copy đè lên `src/`**
- [Ngân hàng câu hỏi vấn đáp](docs/van-dap.md)
- [Chuẩn bị trước buổi kick-off](docs/chuan-bi-kickoff.md): việc cần làm trước CN 15/11, bài milestone 1
- [Đề bài](docs/LAN_Chat_Socket_Project.pdf) (bản cập nhật 09/11/2026)

## Cách chạy

Yêu cầu Python 3.10+, `prompt_toolkit` và `psutil`:

```bash
pip install -r requirements.txt
```

Chạy trong LAN (cả nhóm cùng mạng Wi-Fi/LAN, cho Python qua Windows Firewall):

```bash
py src/lanchat.py --name Vũ
```

Chạy nhiều bản trên **một** máy để test (mỗi bản một cổng TCP khác nhau):

```bash
py src/lanchat.py --name Vũ     --port 5001
py src/lanchat.py --name Khánh  --port 5002
```

Giao diện full-screen: header + trạng thái, cột **Online peers**, khung chat bong bóng
(trái = peer, phải = mình), ô nhập cố định ở đáy. `/help` mở modal giữa màn hình —
nhấn phím bất kỳ để đóng. PageUp/PageDown cuộn lịch sử chat; Ctrl+C thoát.
Khi stdin/stdout bị pipe (test tự động) chương trình tự chuyển sang chế độ in từng dòng.

Trong chương trình: `/help` xem lệnh, `/list` xem ai online, `/chat <tên|số>` mở chat,
gõ chữ thường để gửi tin, `/send <file>` gửi file, `/status online|away` đổi trạng thái, `/quit` thoát.

## Quy trình làm việc

- **Nhánh `main` được bảo vệ:** không push thẳng, chỉ merge qua Pull Request có ít nhất 1 approve của reviewer cố định.
- **Mỗi việc một branch**, đặt tên `<Tên>-<việc>` (quy ước cập nhật 17/11): ví dụ `HoangVuux-m1-warmup`, `Khanh-tcp-framing`, `Tuan-udp-discovery`. Bài milestone 1 đặt code trong `warmup/<tên>/`.
- **Theo dõi việc bằng Issues:** mỗi issue có người phụ trách, label module và milestone (M1, Kick-off, Checkpoint 1, Checkpoint 2, Nộp bài).
- **Mỗi PR điền đủ mẫu**, đặc biệt mục **Giải thích**: dùng khái niệm mạng nào, tại sao làm vậy, làm cách khác thì hỏng chỗ nào.
- **Reviewer chỉ approve khi tự giải thích lại được logic**, không phải chỉ vì thấy code chạy.
- Check-in Messenger mỗi tối; họp online CN 15/11, CN 22/11, T7 28/11; test nhiều máy ở trường T3 17/11, T5 19/11, T3 24/11, T5 26/11.

# Skeleton module — bản giao việc cho owner

Thư mục này **không nằm trên đường import**: nó không phải nơi chạy chương trình.
Mỗi file ở đây là bản giao việc cho owner của module: đã có docstring mô tả trách
nhiệm, danh sách thread, chữ ký hàm đúng hợp đồng, và các chỗ cần viết code được
đánh dấu `# code-here` + `TODO`.

> **Chỉ để tham khảo.** Module thật đã có trong `src/` và đang chạy được.
> **KHÔNG copy file ở đây vào `src/`** — sẽ ghi đè code thật bằng stub chỉ ném
> `NotImplementedError`, làm hỏng `/chat` và gửi file.

| File ở đây | Owner | Module thật tương ứng | Ghi chú |
| :--- | :--- | :--- | :--- |
| `state.py` | Khánh | `src/state.py` | dữ liệu dùng chung + 1 lock |
| `protocol.py` | Khánh | `src/framing.py` (đặc tả cũ gọi là protocol) | `send_frame`, `recv_line`, `recv_exact`, `ConnectionClosed` |
| `chat.py` | Khánh | `src/chat.py` | acceptor, receiver, `/chat`, `/leave` |
| `discovery.py` | Tuấn | `src/discovery.py` | broadcaster, listener, reaper, `/list` |
| `filetransfer.py` | Tuấn | `src/filetransfer.py` | gửi/nhận file, `.part`, tiến độ |

## Cách dùng

1. Mở song song file ở đây với module thật trong `src/` (ví dụ
   `diff skeleton/chat.py src/chat.py`) để đối chiếu TODO còn thiếu; sửa thẳng
   trong `src/`, không copy cả file.
2. Đọc `docs/khung-ung-dung.md` mục 4 để biết hàm nào module khác đang gọi — giữ
   nguyên chữ ký, đổi thì báo cả nhóm.
3. Phần nào còn thiếu thì viết vào module trong `src/` theo TODO tương ứng ở đây.
4. Branch riêng theo tên `<Tên>-<việc>`, mở PR; reviewer cố định review theo
   `.github/CODEOWNERS`.

## Vì sao không commit bản chạy được

Bản stub chạy được (để test end-to-end 1 máy) chỉ nằm trên máy Vũ, đã thêm vào
`.git/info/exclude` — **không push**, để không trùng/ghi đè module thật của
Khánh và Tuấn. Thư mục này chỉ chứa chữ ký + TODO, không có logic.

Khi module thật đã merge: xóa 5 file stub local ở thư mục gốc, chương trình chạy
y nguyên.

## Lỗi đã gặp khi ráp thử (đừng lặp lại)

1. **Kết nối file không được trả `HI`**: bên gửi không đọc gì trên kết nối file;
   nếu bên nhận trả `HI`, bên gửi đóng socket lúc còn dữ liệu chưa đọc → Windows
   gửi `RST` thay vì `FIN` → bên nhận mất phần file còn lại (WinError 10054).
2. **Kết nối file dùng chung `(ip, tcp_port)` với peer** — receiver của file
   không được xóa `state.connections[key]`, vì đó là socket của kết nối chat.
3. **Windows: `SO_REUSEADDR` cho phép bind trùng cổng** — TCP listener phải dùng
   `SO_EXCLUSIVEADDRUSE` trên Windows, `SO_REUSEADDR` trên Linux/macOS. UDP
   listener thì vẫn cần `SO_REUSEADDR` để nhiều bản cùng nghe cổng 9999.

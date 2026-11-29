# LAN Chat & File Sharing

Đồ án Socket môn Mạng máy tính (HCMUS): chương trình chat ngang hàng (P2P) chạy trong terminal, viết bằng Python, không có server trung tâm. Mỗi máy chạy cùng một chương trình: dùng **UDP broadcast** để tự tìm nhau và báo trạng thái online/away, dùng **TCP** để chat với nhiều người cùng lúc và gửi file có hiển thị % tiến độ. Hạn nộp: **CN 29/11/2026**.

## Thành viên

| Thành viên | GitHub | Module (owner) | Reviewer cố định |
| :--- | :--- | :--- | :--- |
| Nguyễn Quốc Khánh | [@luchub-19](https://github.com/luchub-19) | Giao thức + TCP chat | Đàm Anh Tuấn |
| Đàm Anh Tuấn | (cập nhật sau) | UDP discovery + gửi file | Đỗ Tấn Hoàng Vũ |
| Đỗ Tấn Hoàng Vũ | [@HVux-ux](https://github.com/HVux-ux) | Giao diện + README/báo cáo | Nguyễn Quốc Khánh |

## Tài liệu

- [Hướng dẫn sử dụng từ cơ bản đến nâng cao](docs/huong-dan-su-dung.md): thực hành 10 phút, thao tác chat/file/Multi-Peer, xử lý lỗi và kịch bản demo họp nhóm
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

### Giao diện

Bố cục full-screen gồm 3 phần:

- **Header 3 dòng**: thanh tab `[ 1. Chat ]  [ 2. History ]  [ 3. Settings ]  [ 4. Downloads ]`
  (F1–F4) và thanh trạng thái thời gian thực: `Tên ● online · TCP :5000 · UDP :9999`,
  `Firewall`, `Signal` (RTT tới peer đang chat), `Broadcast`. Không còn nút bánh răng
  (trước đây rê/click vào là nhảy tab Settings ngoài ý muốn) — vào Settings bằng `F3`/`Ctrl+P`.
- **Cột `Online peers`**: mũi tên ↑↓ chọn, `Enter` mở chat 1-1. Mỗi peer luôn đúng 3 dòng (tên ·
  trạng thái · **đúng tin gần nhất**, cắt 1 dòng) nên danh sách không nhảy chiều cao khi có tin
  mới; badge `[2]` khi có tin chưa đọc. Ô tick chỉ hiện ở peer đang chọn/đã tick/đang ở `/multi`.
- **Khung phải (bảng chính)**: chưa chọn ai → `System Logs`; chọn 1 peer → bong bóng chat với
  peer đó (trái = peer, phải = mình); tick ≥2 peer → `Multi-Peer` gộp tin của các peer đã tick.
  `2. History`, `3. Settings`, `4. Downloads` **cũng là view của bảng chính này** — Header
  (tab bar + thanh trạng thái) luôn cố định, không có màn hình/modal nào phủ toàn bộ; `/help`
  và danh sách file (`F7`) là popup nổi **trong suốt** — vẫn thấy nội dung phía sau. Cuối khung
  là thanh tiến độ file đang truyền (chỉ hiện khi có file; `F7` xem mọi file).

Ô nhập cố định ở đáy, `PageUp/PageDown` (hoặc `Alt+↑/↓`, con lăn chuột) cuộn lịch sử chat.
Thanh trượt bên phải khung chat vẽ bằng ký tự (`│` nền, `█` con trượt) nên thấy rõ đang ở
đoạn nào; tiêu đề khung hiện thêm `· ▲n` khi đang cuộn lên. `Ctrl+C` thoát.
Toast thông báo hiện ở góc trên phải. Khi stdin/stdout bị pipe (test tự động) chương trình
tự chuyển sang chế độ in từng dòng.

### Phím tắt

`F1` Chat · `F2` History · `F3`/`Ctrl+P` Settings · `F4`/`Ctrl+J` Downloads · `F7` popup file ·
`Ctrl+1` về Chat · `Ctrl+B` bật/tắt **nav mode** (chỉ Ctrl+B tắt được) · `Esc` trong pane
Settings/Downloads về Chat · `Del` (trong nav mode) xoá lịch sử peer đang chọn · `Ctrl+K` xoá ô nhập.

`Enter` ở ô nhập **luôn** là gửi tin / chạy lệnh (`/help`, `/chat`, `/leave`, …), bất kể đang
mở tab nào — ô nhập không bao giờ mất focus.

**Nav mode (điều hướng bằng phím):** mặc định ô nhập giữ mọi phím, nên gõ chữ không bao giờ bị
nuốt (Space/ký tự `o`… luôn là gõ chữ). Muốn điều hướng sidebar/pane: bấm **`Ctrl+B`** — prompt đổi
thành `NAV …` (hoặc `MULTI …` khi đang `/multi`). Nav mode **"dính"**: gõ phím, đổi tab, mở chat…
đều **không** tắt nó — chỉ `Ctrl+B` lần nữa mới tắt. Khi bật: `↑↓` chọn peer, `Space` tick (chỉ
trong `/multi`), `Enter` mở chat, `Tab` chuyển peer (Settings: xuống mục, Downloads: đổi bộ lọc),
`Del` xoá lịch sử, `Esc` đóng pane Settings/Downloads. `Tab`/`Esc`/`F6` **không** còn bật nav mode.
Đổi kiểu điều hướng trong **Settings → Phím tắt → Điều hướng bằng phím** (`ctrl_b` = thủ công như
trên, `auto` = quy ước cũ: ô nhập rỗng thì phím thuộc sidebar). `PageUp/PageDown` luôn cuộn lịch sử
chat mà không cần nav mode; `Alt+↑/↓` chỉ hoạt động ở terminal gửi `Esc` + mũi tên (Windows
Terminal không gửi dạng đó).

**Chuột:** chỉ dùng con lăn để cuộn khung chat. Mọi click đã bỏ (trước đây click tab / peer /
ô tick / bánh răng gây nhảy trang ngoài ý muốn) — điều hướng hoàn toàn bằng bàn phím và lệnh.

### Lệnh trong chương trình

`/help` xem đầy đủ (popup trong suốt, nhấn phím bất kỳ để đóng; gõ `/` là có gợi ý lệnh). Tóm tắt:
`/chat <tên|số>` mở chat, `/send <file>` gửi file, `/leave` rời cuộc chat, `/multi` chọn nhiều peer,
`/del [tên|số]` xoá lịch sử, `/logs` về System Logs (log khởi động + sự kiện mạng),
`/history [tên|số]` lịch sử mọi peer, `/downloads [tên_peer]` mở tab Downloads (lọc theo peer nếu
có), `/setting` · `/config` tab cài đặt, `/reload` quét lại UDP discovery, `/status online|away`,
`/quit`.

**Multi-Peer (chọn nhiều):** không còn tick "lúc nào cũng bật". Gõ `/multi` để vào chế độ chọn —
prompt hiện `MULTI …`, mọi peer hiện ô `[ ]`, nav mode bật sẵn; `↑↓` chọn, `Space` tick, `Enter`
xong (giữ lựa chọn), `/multi` lần nữa để huỷ. Gửi một tin là gửi cho cả nhóm rồi **tự thoát** chế
độ, nên tin sau không rơi nhầm vào nhóm. Ngoài chế độ này, `Space` không tick ai — không bao giờ
chọn nhầm. Nav mode vẫn chỉ tắt bằng `Ctrl+B` (thoát `/multi` không tắt nav mode).

**Gợi ý lệnh:** gõ `/` ở ô nhập là hiện ngay dòng gợi ý các lệnh khớp (tên + mô tả); gõ tiếp để
thu hẹp. Không cần nhớ hết lệnh.

**Xoá lịch sử:** `Del` trong nav mode xoá lịch sử peer đang chọn (ở tab History: peer đang trỏ;
đang chat: peer đó; đang ở `/multi`: mọi peer đã tick). Hoặc `/del <tên|số>`.

### Khám phá peer (UDP broadcast)

Mỗi máy phát `HELLO` mỗi **~3 giây** (`BROADCAST_INTERVAL`, lệch ±0,5 giây để nhiều máy bật cùng
lúc không phát đồng loạt); peer im lặng quá 10 giây bị coi là offline. Vì mỗi máy chỉ phát **một
gói nhỏ / 3 giây**, phòng 10 người ≈ 3,3 gói/giây — không phải "quét liên tục" và không tăng theo
bình phương số người. Chỉ số `Broadcast: Active (n giây)` trên thanh trạng thái là tuổi của HELLO
gần nhất mà máy bạn nghe được (đổi màu theo mức trễ), không phải tần suất quét của bạn.

### Lưu trữ cục bộ

Mọi thứ nằm trong `.chat_data/` (tự tạo, tự thêm vào `.gitignore`): `config.json` (cài đặt),
`history.json` (lịch sử chat), `transfers.json` (danh sách file). Nhận diện peer khi khôi
phục lịch sử dựa trên `ip + tcp_port + udp_port` (không dùng tên), nên đổi tên hiển thị vẫn
giữ nguyên lịch sử và hiện `Tuấn Dev (phiên trước: Tuấn)`. File nhận về mặc định ở
`./downloads` (có thể đổi trong Settings).

## Kiểm thử

```bash
python tests/smoke_tui.py     # TUI headless: bố cục vẽ ra (VT emulator), phím, modal, lưu trữ
python tests/e2e_multi.py     # Multi-Peer: 1 tin -> 1 gói/peer, lịch sử riêng từng peer
python tests/e2e_network.py   # 2 tiến trình thật: UDP discovery, TCP chat, gửi file
```

Ba file chạy độc lập, không cần mạng LAN thật (dùng loopback + cổng tạm), in `ok ...`
cho từng mục và kết thúc bằng `TẤT CẢ KIỂM TRA ĐỀU ĐẠT`.

## Quy trình làm việc

- **Nhánh `main` được bảo vệ:** không push thẳng, chỉ merge qua Pull Request có ít nhất 1 approve của reviewer cố định.
- **Mỗi việc một branch**, đặt tên `<Tên>-<việc>` (quy ước cập nhật 17/11): ví dụ `HoangVuux-m1-warmup`, `Khanh-tcp-framing`, `Tuan-udp-discovery`. Bài milestone 1 đặt code trong `warmup/<tên>/`.
- **Theo dõi việc bằng Issues:** mỗi issue có người phụ trách, label module và milestone (M1, Kick-off, Checkpoint 1, Checkpoint 2, Nộp bài).
- **Mỗi PR điền đủ mẫu**, đặc biệt mục **Giải thích**: dùng khái niệm mạng nào, tại sao làm vậy, làm cách khác thì hỏng chỗ nào.
- **Reviewer chỉ approve khi tự giải thích lại được logic**, không phải chỉ vì thấy code chạy.
- Check-in Messenger mỗi tối; họp online CN 15/11, CN 22/11, T7 28/11; test nhiều máy ở trường T3 17/11, T5 19/11, T3 24/11, T5 26/11.

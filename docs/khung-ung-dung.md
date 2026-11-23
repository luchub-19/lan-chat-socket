# Khung ứng dụng & hợp đồng giữa các module

Tài liệu này mô tả **phần Vũ dựng ngày 17/11/2026**: hằng số mạng, các module đã viết, hợp đồng hàm giữa 3 người, luồng giao diện và kết quả test thật. Mục tiêu: Khánh và Tuấn cắm code vào khung mà không phải sửa file của nhau.

> **Stub local, không commit:** để test end-to-end trên một máy, Vũ tạo bản nháp `state.py`, `protocol.py` (nay là `framing.py`), `chat.py`, `discovery.py`, `filetransfer.py`. Các file này **chỉ nằm trên máy Vũ** (đã thêm vào `.git/info/exclude`), **không đẩy lên GitHub** để tránh trùng với module thật của Khánh/Tuấn. Khi module thật được merge, xóa stub là chương trình chạy y nguyên — miễn giữ đúng hợp đồng hàm ở mục 4.
>
> **Bản giao việc (đã commit):** [skeleton/](../skeleton/README.md) chứa 5 file cùng tên, chỉ có docstring + chữ ký hàm + `# code-here` / `TODO(owner)` — copy ra thư mục gốc rồi điền, không có logic.

## 1. File nào của ai

| File | Owner | Trạng thái 17/11 |
| :--- | :--- | :--- |
| `lanchat.py` | Vũ | ✅ xong (đọc tham số, khởi động thread, vòng lặp nhập) |
| `UI/ui.py` | Vũ | ✅ xong (banner, prompt, panel, tiến độ, `show()` có lock) |
| `UI/commands.py` | Vũ | ✅ xong (`/list /chat /send /leave /status /help /quit`) |
| `UI/tui.py` | Vũ | ✅ xong — layout full-screen: header, cột online, chat bong bóng, ô nhập, modal /help |
| `config.py` | Vũ | ✅ xong — **file mới** gom hằng số, xem mục 2 |
| `state.py` | Khánh | stub local → Khánh thay |
| `framing.py` (cũ: `protocol.py`) | Khánh | stub local (nền `framing.py` của M1) → Khánh thay |
| `chat.py` | Khánh | stub local → Khánh thay |
| `discovery.py` | Tuấn | stub local → Tuấn thay |
| `filetransfer.py` | Tuấn | stub local → Tuấn thay |

## 2. HOST, PORT và hằng số (`config.py`)

Mọi giá trị "ma thuật" nằm ở một chỗ; đổi ở đây là đổi cho toàn chương trình. Đây là file **bổ sung** so với đặc tả mục 4 (đặc tả chỉ liệt kê 8 file) — nhóm thống nhất thì giữ.

| Hằng số | Giá trị | Ý nghĩa |
| :--- | :--- | :--- |
| `HOST` | `""` | địa chỉ bind TCP: rỗng = mọi interface, LAN thấy được |
| `BROADCAST_ADDR` | `255.255.255.255` | broadcast giới hạn trong LAN |
| `BROADCAST_LOOPBACK` | `127.255.255.255` | dùng khi test nhiều bản trên 1 máy (`--bcast`) |
| `UDP_PORT` | `9999` | cổng discovery, cố định cho cả nhóm |
| `TCP_PORT` | `5000` | cổng TCP mặc định, đổi bằng `--port` |
| `BROADCAST_INTERVAL` | `3.0` s | chu kỳ phát `HELLO` |
| `PEER_TIMEOUT` | `10.0` s | im lặng quá 10 s → coi như offline (~3 chu kỳ) |
| `REAPER_INTERVAL` | `1.0` s | chu kỳ thread dọn peer |
| `CONNECT_TIMEOUT` | `5.0` s | timeout của `connect()` khi `/chat` |
| `CHUNK_SIZE` | `64 * 1024` | đọc/ghi file theo khối 64 KB |
| `HEADER_MAX` | `1024` | header dài hơn → lỗi giao thức, đóng kết nối |
| `NAME_MAX` | `32` | tên tối đa 32 ký tự, không chứa `\|` |
| `DOWNLOADS_DIR` | `downloads` | nơi lưu file nhận được (đã có trong `.gitignore`) |
| `SEND_BYEUDP` | `True` | `[cần chốt]` — gửi `BYEUDP` khi `/quit` để xóa peer ngay |

Tham số dòng lệnh: `--name` (bắt buộc), `--port` (5000), `--bcast` (255.255.255.255), `--udp-port` (9999).

## 3. Thread và luồng dữ liệu

```
main thread ── ui.run_prompt() ── commands.handle_line()
      │                                   ├── discovery.find_peer/list_peers
      │                                   ├── chat.open_chat/send_message/leave
      │                                   └── filetransfer.send_file
      │
udp-broadcaster ── mỗi 3s: HELLO|<name>|<tcp_port>|<status> ──> 255.255.255.255:9999
udp-listener    ── recvfrom() ──> state.peers   (bỏ gói của chính mình)
peer-reaper     ── mỗi 1s: xóa peer có last_seen > 10s ──> "went offline"
tcp-acceptor    ── accept() ──> thread tcp-receiver cho mỗi kết nối
tcp-receiver    ── đọc HI -> chat hoặc file; MSG -> hiện/chờ; BYE -> đóng
file-sender     ── mỗi lần /send: kết nối TCP MỚI, gửi FILE + 64KB/lần
```

Mọi truy cập `state.peers/connections/history/unread/current` nằm trong `with state.lock:`; **không** gọi `send()/recv()/ui.show()` khi đang giữ lock. `ui.show()` có lock riêng nên hai thread không chen chữ.

## 4. Hợp đồng hàm giữa các module

Giữ đúng chữ ký này thì thay module không phải sửa file khác. **Gán `current` phải dùng `state.current = key`** (không `from state import current`).

```python
# state.py — Khánh
lock: threading.Lock; shutdown: threading.Event
me: dict          # name, port, udp_port, bcast, status
peers: dict       # (ip, tcp_port) -> {name, status, last_seen}
connections: dict # (ip, tcp_port) -> {sock, name}
history: dict     # (ip, tcp_port) -> ["[Tên] nội dung", ...]
unread: dict      # (ip, tcp_port) -> int
current           # (ip, tcp_port) | None

# framing.py — Khánh (đặc tả ban đầu gọi là protocol.py)
class ConnectionClosed(Exception)
send_frame(sock, header: str, payload: bytes = b"") -> None
recv_line(sock) -> str
recv_exact(sock, n: int) -> bytes

# chat.py — Khánh
start_acceptor(port: int) -> None      # bind lỗi -> ném OSError (lanchat bắt, exit 1)
open_chat(peer_key) -> None            # /chat: tái sử dụng kết nối nếu đã có
send_message(text: str) -> None        # gửi cho state.current
leave_chat() -> None                   # gửi BYE, đóng, về prompt
close_all() -> None                    # /quit: BYE mọi kết nối + đóng acceptor

# discovery.py — Tuấn
start_discovery() -> None
send_presence_now() -> None            # gọi ngay sau /status
stop() -> None                         # đóng socket khi thoát
announce_quit() -> None                # BYEUDP
list_peers() -> list[(key, info)]      # đã sắp theo tên, info là bản copy
find_peer(name_or_number: str)         # -> key | None

# filetransfer.py — Tuấn
send_file(peer_key, path: str) -> None # kiểm tra file, tạo thread, trả về ngay
receive_file(sock, header: str, sender_name: str) -> None
                                       # chat.py gọi khi đọc được HI|...|file
                                       # rồi đọc frame FILE rồi mới gọi

# UI/ui.py — Vũ
show(text, key="") / notice() / warn() / error()
chat_line(name, text, mine=False)
progress(name, done, total) / progress_reset(name) / human_size(n)
peers_panel(rows, current_key) / help_panel() / banner(me) / goodbye(me)
run_prompt(on_line) -> None            # tty: prompt_toolkit; pipe: input()

# UI/commands.py — Vũ
handle_line(line: str) -> None
```

**Phụ thuộc một chiều, không vòng:** `lanchat → {chat, discovery, state, UI.commands, UI.ui}`; `UI.commands → {chat, discovery, filetransfer, state, UI.ui}`; `{chat, discovery, filetransfer} → {framing, state, UI.ui, config}`; `UI.ui → {state, config}`. Vì vậy `chat.py` **import trễ** `filetransfer` ở trong hàm (tránh `chat ↔ filetransfer`).

## 5. Luồng giao diện (UI flow)

Giao diện mặc định là **full-screen TUI** (`src/UI/tui.py`, prompt_toolkit `Application`, không cần thư viện mới). Khi stdin/stdout bị pipe (test tự động, log) `ui.py` tự chuyển sang chế độ **plain** in từng dòng, nên script test vẫn chạy như trước.

### 5.1 Bố cục

```
┌───| LAN CHAT · peer-to-peer |───────────────────────────────────┐
│ Vu ● online   ·   TCP :5000   ·   UDP :9999                     │
│ /list · /chat <tên|số> · /send <file> · /leave · /help · /quit  │
└─────────────────────────────────────────────────────────────────┘
┌────| Online peers (2) |────┐┌────────| Chat với Tuấn |───────────┐
│▸ 1. Tuấn                   ││ ╭─ Tuấn · 21:02 ───────────────╮  │
│     ● online 10.33.89.8:5000││ │ alo ông                     │  │
│ 2. Đức                     ││ ╰─────────────────────────────╯  │
│     ● away 10.0.0.9:5001   ││      ╭─ Vũ · 21:02 ──────────╮    │
│                            ││      │ ừ, thấy rồi           │    │
│                            ││      ╰───────────────────────╯    │
└────────────────────────────┘└───────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│[Tuấn] > gõ tin nhắn...                                          │
└─────────────────────────────────────────────────────────────────┘
```

- **Header:** tên, `● online/away`, cổng TCP/UDP, dãy lệnh nhanh.
- **Cột trái `Online peers`:** mỗi peer 2 dòng (tên + `● status` + `ip:port`), `▸` = peer đang chat, `(n)` = tin chưa đọc. Đọc thẳng `state.peers`/`state.unread` nên tự cập nhật realtime.
- **Khung phải (2 chế độ — xem 5.2):** tin đến = bong bóng **trái** (viền xám, nhãn cyan); tin của mình = bong bóng **phải** (viền xanh lá). Mỗi bong bóng có `Tên · giờ`. Thông báo hệ thống một dòng `· 21:03 …`; tiến độ file một dòng `⇅ tên [████░░░░] 40%`.
- **Ô nhập cố định đáy:** prompt `[Tên peer] > ` khi đang chat, `> ` khi chưa chọn. Enter gửi và **xóa ô nhập** — không echo text thô vào lịch sử.
- Chỉ khung chat cuộn (PageUp/PageDown), viền và các panel đứng yên.

### 5.2 Khung phải: System Logs ↔ Chat với peer

`ChatModel` (trong `src/UI/tui.py`) giữ **hai kho riêng**: `chat_histories[peer_key]` (bong bóng của từng peer) và `system_logs` (thông báo chung: `Đang nghe TCP…`, `Tuấn đã online`, `Đã rời cuộc chat`, lỗi gửi/nhận file). Riêng `transfers` (tiến độ file) hiện ở đáy khung phải trong cả hai chế độ.

| Trạng thái | Tiêu đề khung phải | Nội dung |
| :--- | :--- | :--- |
| Chưa chat / sau `/leave` | `System Logs · Chưa chọn ai (/chat <tên hoặc số>)` | chỉ `system_logs`; bong bóng của cuộc chat cũ bị ẩn nhưng **vẫn giữ** trong `chat_histories` |
| Đang chat | `Chat với <Tên Peer>` | chỉ bong bóng của peer đó (nạp lại từ `chat_histories`), ẩn `system_logs`; lịch sử trống thì hiện gợi ý mờ `Bắt đầu cuộc trò chuyện với <Tên>…` |

- Tin đến khi cuộc chat **chưa mở**: backend vẫn ghi `state.history[key]` dạng `"[Tên] nội dung"` và tăng `unread`; `ui._sync_chat_histories()` đọc rồi chuyển vào `chat_histories[key]` (chạy khi có sự kiện và mỗi lần render) nên mở lại `/chat` là thấy đủ, không in trùng.
- Tin từ peer khác đến khi đang chat: vẫn vào `chat_histories[sender]`, thêm một dòng `system_logs` (xem lại khi rời chat) và badge sidebar `(<n> tin nhắn mới)`; `unread` được xoá khi mở chat với peer đó.
- `/leave` ghi dòng log mới nhất `Đã rời cuộc chat` rồi đổi tiêu đề về System Logs.

### 5.3 `/help` = modal

`/help` (hoặc `/`) mở hộp thoại giữa màn hình chứa 7 lệnh + dòng "Nhấn phím bất kỳ để quay lại chat…". Mọi phím đóng modal và trả focus về ô nhập; lịch sử chat **không** bị ghi thêm dòng help. Ctrl+C đặt `state.shutdown` rồi thoát êm.

### 5.4 Gõ phím không bị vỡ

Không còn `patch_stdout`/ANSI thô: mọi thread gọi `ui.notice/warn/error/chat_line/progress`, các hàm này đẩy sự kiện vào `ChatModel` (có lock) rồi `app.invalidate()` (schedule vào event loop). Renderer tự vẽ lại nên dòng đang gõ không bị đụng — **không ai được `print()` trực tiếp**.

### 5.5 Bản dịch hiển thị

Wire protocol giữ nguyên tiếng Anh; `ui._vi()` dịch các mẫu quen thuộc trước khi hiển thị: `New message from X (n unread)` → `Tin nhắn mới từ X (n chưa đọc)`, `X is online` → `X đã online`, `Listening on TCP port 5000` → `Đang nghe TCP cổng 5000`, `Left the chat` → `Đã rời cuộc chat`, `Sent f` → `Đã gửi f`, … Lỗi cú pháp lệnh nằm trong `UI/commands.py` nên viết tiếng Việt trực tiếp.

### 5.6 Trạng thái hiển thị

| Tình huống | Hiển thị |
| :--- | :--- |
| Peer mới | `· Tuấn đã online` (cyan) |
| Peer đổi status | `· Tuấn đã chuyển sang away` |
| Peer mất tích / thoát | `· Tuấn đã offline` / `· Tuấn đã rời mạng` |
| Tin của mình | bong bóng phải, nhãn xanh `Vũ · 21:02` |
| Tin người khác | bong bóng trái, nhãn cyan `Tuấn · 21:02` |
| Tin từ người không phải current | lưu vào `chat_histories[peer]`; `· Tin nhắn mới từ Tuấn (2 chưa đọc)` ở system log; badge `(2 tin nhắn mới)` ở cột trái; mở `/chat` peer đó thì xoá badge và hiện lại các bong bóng cũ |
| Lỗi người dùng | `! …` (đỏ) — không crash: `Chưa chọn người để chat. Gõ /chat <tên> trước`, `Không có ai tên “X”`, `Không tìm thấy file: …` |
| Cảnh báo | `! …` (vàng): mất kết nối, cổng trùng |
| Gửi/nhận file | dòng tiến độ `⇅ f [████████░░] 80%` ghim ở đáy khung phải (cả 2 chế độ); kết thúc là một dòng system log `· Đã gửi f` / `· Đã nhận f từ Tuấn` |

### 5.7 Bỏ qua lỗi khi tự `/leave`

`UI/commands.py` gọi `ui.suppress_disconnect(tên_peer)` ngay trước khi backend đóng socket. Trong ~1.5 giây sau đó UI bỏ qua thông báo `X disconnected: [WinError 10053] …` do chính mình chủ động đóng. Cách đóng socket của backend **không đổi** — chỉ không in lỗi vô nghĩa.

## 6. Design tokens (terminal)

Bảng màu lấy từ design system `ui-ux-pro-max` (OLED dark, accent green), khai báo một lần trong `src/UI/tui.py` bằng `Style.from_dict(...)` rồi dùng theo class. prompt_toolkit tự chuyển sang màu console (Windows console API) nên **không còn mã ANSI thô trong text** — đây chính là lỗi cũ làm màn hình hiện `?[38;5;117m…`.

| Token | Hex | Dùng cho |
| :--- | :--- | :--- |
| accent | `#22C55E` | tên mình, prompt, viền bong bóng của mình, online, lệnh trong /help |
| notice | `#38BDF8` | nhãn tin của peer, thông báo hệ thống |
| destructive | `#EF4444` | lỗi |
| warning | `#F59E0B` | `away`, cảnh báo, badge chưa đọc |
| muted | `#94A3B8` | tên peer, mô tả, footer modal |
| dim | `#64748B` | viền khung, giờ, `ip:port`, gợi ý |
| dialog | bg `#0F172A` | nền modal /help |

Chế độ plain (pipe) không màu để log test sạch.

## 7. Cách chạy & test

```bash
pip install -r requirements.txt
py src/lanchat.py --name Vũ                 # chạy trong LAN
py src/lanchat.py --name Vũ --port 5001     # nhiều bản 1 máy: mỗi bản 1 cổng
```

- 2 máy: cả hai chạy lệnh đầu, cho Python qua Windows Firewall, dùng hotspot điện thoại nếu Wi-Fi trường chặn broadcast.
- 1 máy: mỗi bản một `--port` khác nhau. Discovery broadcast theo từng interface (psutil) nên hai bản trên cùng một máy có thể không thấy nhau tuỳ máy — muốn test chat/file ngay trên 1 máy thì dùng peer giả hoặc 2 máy/hotspot.

### Checklist checkpoint 1 (T5 19/11, sau 15:30)

| Việc | Cách kiểm |
| :--- | :--- |
| 2 máy thấy nhau | cả hai gõ `/list`, thấy tên nhau trong ~3 giây |
| online/offline đúng | `/quit` máy B → máy A báo `left (BYEUDP)`; tắt ngang → ~10 giây sau báo `went offline` |
| status | B `/status away` → A thấy `Khánh is now away` trong ≤3 giây |
| chat 2 chiều | A `/chat Khánh`, B `/chat Vũ`, gõ tiếng Việt cả hai chiều |
| gõ không vỡ | B gửi tin liên tục trong lúc A đang gõ dở — dòng đang gõ phải giữ nguyên |

## 8. Ba lỗi thật đã gặp khi ráp thử — Khánh/Tuấn đừng lặp lại

1. **WinError 10054 khi gửi file**: stub cho bên nhận trả `HI` trên *kết nối file*; bên gửi không đọc → đóng socket lúc còn dữ liệu chưa đọc → Windows gửi `RST` thay vì `FIN` → bên nhận mất file. Sửa: kết nối `purpose=file` **không trả HI**.
2. **Kết nối file xóa nhầm kết nối chat**: receiver của file dùng chung `key=(ip, tcp_port)` với peer, nếu `finally` xóa `connections[key]` thì bảng chat mất socket. Sửa: chỉ dọn khi receiver đã **đăng ký** kết nối chat.
3. **Bind trùng cổng trên Windows**: `SO_REUSEADDR` trên Windows cho phép hai tiến trình cùng bind một cổng (khác Linux). Sửa: TCP listener dùng `SO_EXCLUSIVEADDRUSE` trên Windows, `SO_REUSEADDR` trên Linux/macOS. UDP listener thì vẫn cần `SO_REUSEADDR` để nhiều bản cùng nghe 9999.
4. ~~**Màu in ra thành `?[38;5;117m...`**~~ (đã thay bằng TUI full-screen ở mục 5, không còn ANSI thô): `patch_stdout` mặc định (`raw=False`) chạy `Vt100_Output.write()` → `data.replace("\x1b", "?")` để "an toàn", nên mã màu ANSI của `ui.py` bị phá. Sửa: `patch_stdout(raw=True)` trong `lanchat.py` — dùng chung đường `write_raw` với renderer của prompt_toolkit (màu console do prompt_toolkit dịch).

## 9. Kết quả test thật (17/11/2026, Windows 11, Python 3.13.7, 2 instance 1 máy)

| Kịch bản | Kết quả |
| :--- | :--- |
| Discovery 2 bản | ✅ thấy nhau sau ~3 s, bỏ đúng gói của chính mình |
| `/list` | ✅ số thứ tự, tên, IP:port, status |
| Chat 2 chiều tiếng Việt | ✅ nhận đủ, đúng font, unread + switch + in tin cũ |
| `/status away` → máy kia | ✅ `Khánh is now away` ngay (không chờ 3 s) |
| Gửi file 348 000 byte | ✅ 10 mốc tiến độ, lưu `downloads/`, **SHA-256 hai bên giống nhau** |
| Chat trong lúc nhận file | ✅ kết nối chat không bị ảnh hưởng |
| Tắt ngang (kill) | ✅ báo mất kết nối, peer offline sau 10 s, chương trình không crash |
| BYEUDP khi `/quit` | ✅ máy kia xóa ngay, không chờ timeout |
| Cổng TCP trùng | ✅ báo lỗi + gợi ý `--port`, exit code 1 |
| Lệnh sai / thiếu tham số | ✅ 7 lỗi đều ra thông báo đúng, không crash |

### 9.1 Giao diện full-screen (23/11/2026, test headless bằng pipe input + Vt100 output)

| Kịch bản | Kết quả |
| :--- | :--- |
| Khung 26×100 hiển thị đúng 4 khung (header / online / chat / input), không tràn | ✅ |
| Bong bóng: tin đến canh trái, tin của mình canh phải | ✅ |
| `/help` mở modal giữa màn hình; phím bất kỳ đóng, focus về ô nhập | ✅ |
| Tin đến khi đang gõ không phá nội dung ô nhập (event qua ChatModel) | ✅ |
| Chat 2 chiều + gửi file 234 000 byte với peer giả (TCP/UDP thật) | ✅ hash khớp |
| `/leave` không hiện `WinError 10053`; peer chủ động ngắt vẫn báo | ✅ |
| System Logs: chưa chat/sau `/leave` chỉ hiện log, không còn bong bóng | ✅ |
| `/chat` peer: tiêu đề đổi đúng, nạp lại lịch sử riêng của peer đó; lịch sử trống hiện gợi ý mờ | ✅ |
| Tin từ peer khác khi đang chat: vào `chat_histories[peer]` + system log + badge sidebar | ✅ |
| Chế độ plain (pipe) giữ nguyên định dạng log cũ | ✅ |

## 10. Việc còn lại theo owner

- **Khánh:** thay `state.py`, `framing.py`, `chat.py`; xử lý 2 người `/chat` nhau cùng lúc (giữ kết nối mới nhất — stub đã làm); kiểm tra header quá 1024 byte.
- **Tuấn:** thay `discovery.py`, `filetransfer.py`; chụp Wireshark; thử file lớn (> 100 MB) và mạng mất giữa chừng.
- **Vũ:** review PR `warmup/khanh` + `warmup/tuan`; thêm cột ý kiến cho 10 quyết định kick-off; viết README cuối + ghép báo cáo.

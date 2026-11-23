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

### 5.1 Khởi động

```
╭─ LAN CHAT · peer-to-peer ────────────────────────────────────╮
│ TCP chat + file · UDP discovery · không server trung tâm     │
│ Vũ · TCP :5000 · UDP :9999 · broadcast 255.255.255.255       │
│                                                              │
│ /help xem lệnh · /list xem ai online · Ctrl+C để thoát       │
╰──────────────────────────────────────────────────────────────╯
[*] Listening on TCP port 5000
[*] Broadcasting presence on UDP port 9999
[*] Presence interval 3s, timeout 10s
```

Thứ tự cố định: banner → cổng TCP → discovery. Cổng bận thì in `[!] Cannot listen on TCP port 5000 ...` + gợi ý `--port` và **thoát với mã 1**, không chạy nửa vời.

### 5.2 Prompt và thanh trạng thái

- Chưa chat: prompt `> `.
- Đang chat: prompt `[Tên peer] > `.
- Dòng cuối màn hình là thanh trạng thái: ` Vũ  online  online: 1  chat: Khánh  /help `. Đổi status sang `away` thì badge chuyển vàng.

### 5.3 Tin đến khi đang gõ

`lanchat.py` bọc vòng lặp trong `patch_stdout()` (chỉ khi `stdout` là console thật). Khi thread khác gọi `ui.show()`, prompt_toolkit tự xóa dòng đang gõ → in tin → vẽ lại prompt + phần đã gõ. Vì vậy **không ai được `print()` trực tiếp**.

### 5.4 Các trạng thái hiển thị

| Tình huống | Hiển thị |
| :--- | :--- |
| Peer mới | `[*] Khánh is online` (cyan) |
| Peer đổi status | `[*] Khánh is now away` |
| Peer mất tích / thoát | `[*] Khánh went offline` / `[*] Khánh left (BYEUDP)` |
| Tin của mình | `[Vũ] nội dung` (nhãn xanh accent) |
| Tin người khác | `[Khánh] nội dung` (nhãn cyan) |
| Tin từ người không phải current | `[*] New message from Khánh (2 unread)`; khi `/chat` sang người đó thì in `[*] 2 unread message(s) from Khánh:` + các dòng cũ |
| Lỗi người dùng | `[!] ...` (đỏ) — **không** crash: `Use /chat <name> first`, `No such user: X. Type /list`, `File not found: ...`, `Usage: /send <file>` |
| Cảnh báo | `[!] ...` (vàng): mất kết nối, cổng trùng |
| Gửi/nhận file | `[*] Sending ...`, mỗi 10%: `[*] file  [####----]  40%  1.0/2.4 MB`, xong: `Done.` / `Received ... -> downloads/...` |

### 5.5 `/list`

```
╭─ Online (1) ─────────────────────────────────────────────────╮
│    1. Khánh          127.0.0.1:5002        online            │
╰──────────────────────────────────────────────────────────────╯
```

Số thứ tự dùng được cho `/chat 1`. Peer đang chat có dấu `▸`. Danh sách rỗng thì in gợi ý kiểm tra Wi-Fi/Firewall.

### 5.6 `/help`

Cột lệnh + mô tả, đúng 7 lệnh của đề. Mọi lệnh sai → `[!] Unknown command: /xyz. Type /help for the command list`.

## 6. Design tokens (terminal)

Bảng màu lấy từ design system `ui-ux-pro-max` (OLED dark, accent green), quy đổi sang ANSI 256 cho terminal; chữ/khung dùng font mono mặc định của terminal (JetBrains Mono nếu người dùng cài).

| Token | Hex | ANSI | Dùng cho |
| :--- | :--- | :--- | :--- |
| accent | `#22C55E` | `38;5;41` | tin của mình, lệnh trong /help, `▸`, `Done.` |
| notice (info) | `#38BDF8` | `38;5;117` | `[*]`, tin của peer khác |
| destructive | `#EF4444` | `38;5;203` | lỗi `[!]` |
| warning | `#F59E0B` | `38;5;214` | status `away`, cảnh báo |
| muted | `#94A3B8` | `38;5;109` | IP:port, mô tả, gợi ý |
| border | `#475569` | `38;5;240` | viền khung |

Khi `stdout` bị pipe/redirect (test tự động, log), `ui` tự tắt màu để log sạch. Khung tự chuyển sang ASCII (`+-|`) nếu console không phải UTF-8.

## 7. Cách chạy & test

```bash
pip install -r requirements.txt
py src/lanchat.py --name Vũ                       # 2 máy cùng LAN
py src/lanchat.py --name Vũ --port 5001 --bcast 127.255.255.255   # nhiều bản 1 máy
```

- 2 máy: cả hai chạy lệnh đầu, cho Python qua Windows Firewall, dùng hotspot điện thoại nếu Wi-Fi trường chặn broadcast.
- 1 máy: mỗi bản một `--port` khác nhau, **bắt buộc** `--bcast 127.255.255.255`.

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
4. **Màu in ra thành `?[38;5;117m...`**: `patch_stdout` mặc định (`raw=False`) chạy `Vt100_Output.write()` → `data.replace("\x1b", "?")` để "an toàn", nên mã màu ANSI của `ui.py` bị phá. Sửa: `patch_stdout(raw=True)` trong `lanchat.py` — dùng chung đường `write_raw` với renderer của prompt_toolkit (màu console do prompt_toolkit dịch).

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

## 10. Việc còn lại theo owner

- **Khánh:** thay `state.py`, `framing.py`, `chat.py`; xử lý 2 người `/chat` nhau cùng lúc (giữ kết nối mới nhất — stub đã làm); kiểm tra header quá 1024 byte.
- **Tuấn:** thay `discovery.py`, `filetransfer.py`; chụp Wireshark; thử file lớn (> 100 MB) và mạng mất giữa chừng.
- **Vũ:** review PR `warmup/khanh` + `warmup/tuan`; thêm cột ý kiến cho 10 quyết định kick-off; viết README cuối + ghép báo cáo.

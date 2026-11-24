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
┌──────────────────| LAN CHAT · peer-to-peer |─────────────────────────────────┐
│  1. Chat    2. History    ⚙ Settings   F1/F2/F3 · Ctrl+J: file · Ctrl+P: cài đặt │
│ Vũ ● online · TCP :5000 · UDP :9999 │ Firewall: N/A │ Signal: Idle │ Broadcast: Active (3s) │
└──────────────────────────────────────────────────────────────────────────────┘
┌────| Online peers (3) · chọn 2 |────┐┌────| Multi-Peer · Tuấn, Khánh |────────┐
│ [✓] 1. Khánh                        ││                      ╭─ Vũ · 21:04 ──╮│
│    ● away · 10.0.0.9:5000           ││                      │ họp lúc 8 nhé ││
│    Bạn: họp lúc 8 nhé               ││                      ╰───────────────╯│
│▸[✓] 2. Tuấn    [2]                  ││  ╭─ Tuấn · 21:02 ──╮                   │
│    ● online · 10.33.89.8:5000       ││  │ alo ông          │                   │
│    Tuấn: alo ông ơi…                ││  ╰──────────────────╯                   │
└─────────────────────────────────────┘└────────────────────────────────────────┘
 ⇅ ↓ report.pdf [██████░░░░░░░░] 40% · Tuấn  [▼ (+1)]
┌──────────────────────────────────────────────────────────────────────────────┐
│[Tuấn],[Khánh] > gõ tin nhắn…                                                 │
└──────────────────────────────────────────────────────────────────────────────┘
```

- **Header (3 dòng khung):** dòng 1 là **thanh tab** `[ 1. Chat ]  [ 2. History ]  [ ⚙ Settings ]`
  (click chuột hoặc F1/F2/F3); dòng 2 là **thanh trạng thái** chia 4 khối: tên + `● online/away`
  + cổng TCP/UDP · `Firewall` (chỉ Windows, kiểm tra `netsh` ở thread nền; nơi khác `N/A`) ·
  `Signal` (`Strong (4ms)` = RTT tới peer đang chat, chưa chat = `Idle`) · `Broadcast`
  (`Active (3s)` = số giây từ lần gói UDP quảng bá gần nhất). **Không còn gợi ý lệnh trên
  header** — chỉ `/help` mới liệt kê lệnh.
- **Cột trái `Online peers`:** mỗi peer một **khối 3 dòng** — `[✓] n. Tên` (+ badge `[2]` khi có
  tin chưa đọc), `● status · ip:tcp_port`, và dòng xem trước tin cuối (`Bạn: …` / `Tuấn: …`).
  `▸` = peer đang chat. ↑↓ di chuyển, `Enter` mở chat 1-1, `Space` hoặc click vào ô `[✓]` để tick
  nhiều peer, click vào tên để chọn. Khung tự cuộn theo con trỏ và luôn cắt đầu ở **ranh giới
  một khối peer** (không để dòng "đuôi" của peer phía trên).
- **Khung phải:** xem 5.2. Bong bóng **trái** = tin peer (nhãn cyan), bong bóng **phải** = tin
  mình (nhãn xanh lá); khung `rounded` vẽ `╭─ Tuấn · 21:02 ─╮`, kiểu `minimal` chỉ in tên + giờ
  rồi nội dung (Settings đổi được). Cuộn bằng PageUp/PageDown, `Alt+↑/↓` hoặc lăn chuột; tin mới
  tự cuộn xuống đáy.
- **Thanh file ghim:** chỉ **một** dòng ngay trên ô nhập, hiện file đang truyền của cả phiên,
  `[▼ (+N)]` bên phải mở popup danh sách mọi file (Ctrl+J mở `/downloads` đầy đủ).
- **Ô nhập cố định đáy:** `[Tên] > ` khi chat 1-1, `[Tuấn],[Khánh] > ` khi tick nhiều peer,
  `[History] > ` / `[Settings] > ` khi ở tab tương ứng, `> ` khi chưa chọn ai.

### 5.2 Khung phải: System Logs ↔ Chat với peer ↔ Multi-Peer

`ChatModel` (trong `src/UI/tui.py`) giữ **hai kho riêng**: `chat_histories[peer_key]` (bong bóng
từng peer) và `system_logs` (thông báo chung: `Đang nghe TCP…`, `Tuấn đã online`,
`Đã rời cuộc chat`, lỗi gửi/nhận file). Riêng tiến độ file hiện ở thanh ghim đáy khung phải
trong mọi chế độ.

| Trạng thái | Tiêu đề khung phải | Nội dung |
| :--- | :--- | :--- |
| Chưa chat / sau `/leave` | `System Logs · Chưa chọn ai (/chat <tên hoặc số>)` | chỉ `system_logs`; bong bóng của cuộc chat cũ bị ẩn nhưng **vẫn giữ** trong `chat_histories` |
| Đang chat 1-1 | `Chat với <Tên Peer>` | chỉ bong bóng của peer đó (nạp lại đủ lịch sử từ `chat_histories`), ẩn `system_logs` |
| Tick ≥2 peer | `Multi-Peer · Tuấn, Khánh  (Space bỏ tick)` | gộp bong bóng của các peer **đã tick**, sắp theo thời gian; tiêu đề luôn có gợi ý bỏ tick |
| Tab History | `Peers · n trong lịch sử` (cột trái) + danh sách peer offline | peer chọn được xem lịch sử dù đã offline |
| Tab Settings | `⚙ Settings — .chat_data/config.json` | danh sách mục cài đặt (5.4) |

- **Multi-Peer không phải phòng chat:** không có gói tin mới ở tầng mạng. Mỗi lần Enter, UI gọi
  `chat.send_message()` **một lần cho mỗi peer** đã tick, nên trên dây là N gói `MSG` riêng biệt;
  bong bóng được ghi vào `chat_histories` của **từng peer** và lịch sử trên đĩa của từng peer.
  Bỏ tick / `/leave` thì thôi gửi, lịch sử cũ vẫn còn.
- Tin đến khi cuộc chat **chưa mở**: backend vẫn ghi `state.history[key]` dạng `"[Tên] nội dung"`
  và tăng `unread`; `ui._sync_chat_histories()` đọc rồi chuyển vào `chat_histories[key]` (chạy khi
  có sự kiện và mỗi lần render) nên mở lại `/chat` là thấy đủ, không in trùng.
- Tin từ peer khác đến khi đang chat: vẫn vào `chat_histories[sender]`, cộng badge `[n]` ở sidebar,
  và toast góc trên phải (`💬 Tuấn: …`) nếu Settings cho phép.
- `/leave` ghi dòng log mới nhất `Đã rời cuộc chat` rồi đổi tiêu đề về System Logs.

### 5.3 Modal: `/help`, Settings, `/downloads`

Mọi modal đều là `Float` giữa màn hình: nền `backdrop` mờ phủ toàn bộ (z_index 9), hộp thoại
z_index 10, toast vẫn nổi trên cùng ở góc phải (z_index 8, không đè modal). Esc đóng modal.

- `/help` (hoặc `/`) — danh sách **đầy đủ** lệnh; **mọi phím** đóng và trả focus về ô nhập,
  lịch sử chat không bị ghi thêm dòng help.
- `/setting` = `/config` (Ctrl+P / F3) — bảng cài đặt cuộn được, `Enter` mở/đổi giá trị,
  áp dụng **ngay** (theme, kiểu bong bóng, giờ, xem trước) và ghi `config.json`.
- `/downloads [tên_peer]` (Ctrl+J) — danh sách file `↑` gửi / `↓` nhận, `Tab` đổi bộ lọc
  (`All Files` ↔ từng thư mục peer), `Enter` mở thư mục trong OS, `O` mở file.
- `/history` (Ctrl+H / F2) — chuyển sang tab `[ 2. History ]`, liệt kê **mọi** peer kể cả offline.

### 5.4 Cài đặt & lưu trữ cục bộ

`config.json` (`.chat_data/`), ghi ngay khi đổi, đọc lúc khởi động (`src/settings.py`):

| Nhóm | Mục |
| :--- | :--- |
| Hiển thị | tên hiển thị, bảng màu (Dark Green / Cyan Blue / Dracula / Monochrome), kiểu bong bóng (bo góc / tối giản), dấu thời gian, xem trước tin ở sidebar |
| Thông báo | toast trong app, âm báo (beep), peer online/offline, thông báo desktop OS (chỉ khi cửa sổ không focus) |
| Lưu trữ & file | thư mục tải về, thư mục con theo peer, tự động lưu lịch sử, **Xóa toàn bộ lịch sử cục bộ**, mở thư mục tải về |
| Phím tắt | Ctrl+J (downloads), Ctrl+P (settings), Ctrl+H (history) |

Lịch sử (`history.json`) và danh sách file (`transfers.json`) nằm cùng `.chat_data/`.
**Khóa nhận diện peer** là `ip|tcp_port|udp_port[#peer_id]` — **không** dùng tên, nên đổi tên
hiển thị vẫn giữ nguyên lịch sử và hiển thị `Tuấn Dev (phiên trước: Tuấn)`; peer đổi IP/cổng
được coi là peer mới. `.gitignore` được `bootstrap.py` tự thêm `.chat_data/`, `downloads/`,
`*.db`, `history.json`, `config.json`.

### 5.5 Gõ phím không bị vỡ

### 5.6 Bản dịch hiển thị

Wire protocol giữ nguyên tiếng Anh; `ui._vi()` dịch các mẫu quen thuộc trước khi hiển thị: `New message from X (n unread)` → `Tin nhắn mới từ X (n chưa đọc)`, `X is online` → `X đã online`, `Listening on TCP port 5000` → `Đang nghe TCP cổng 5000`, `Left the chat` → `Đã rời cuộc chat`, `Sent f` → `Đã gửi f`, … Lỗi cú pháp lệnh nằm trong `UI/commands.py` nên viết tiếng Việt trực tiếp.

### 5.7 Trạng thái hiển thị

| Tình huống | Hiển thị |
| :--- | :--- |
| Peer mới | `· Tuấn đã online` (cyan) |
| Peer đổi status | `· Tuấn đã chuyển sang away` |
| Peer mất tích / thoát | `· Tuấn đã offline` / `· Tuấn đã rời mạng` |
| Tin của mình | bong bóng phải, nhãn xanh `Vũ · 21:02` |
| Tin người khác | bong bóng trái, nhãn cyan `Tuấn · 21:02` |
| Tin từ người không phải current | lưu vào `chat_histories[peer]`; `· Tin nhắn mới từ Tuấn (2 chưa đọc)` ở system log; badge `[2]` ở cột trái + toast `💬 Tuấn: …` góc trên phải; mở `/chat` peer đó thì xoá badge và hiện lại các bong bóng cũ |
| Lỗi người dùng | `! …` (đỏ) — không crash: `Chưa chọn người để chat. Gõ /chat <tên> trước`, `Không có ai tên “X”`, `Không tìm thấy file: …` |
| Cảnh báo | `! …` (vàng): mất kết nối, cổng trùng |
| Gửi/nhận file | thanh ghim `⇅ ↓ f [████████░░] 80% · Tuấn` ngay trên ô nhập (mọi chế độ) + `[▼ (+N)]`; kết thúc là một dòng system log `· Đã gửi f` / `· Đã nhận f từ Tuấn` |

### 5.8 Bỏ qua lỗi khi tự `/leave`

`UI/commands.py` gọi `ui.suppress_disconnect(tên_peer)` ngay trước khi backend đóng socket. Trong ~1.5 giây sau đó UI bỏ qua thông báo `X disconnected: [WinError 10053] …` do chính mình chủ động đóng. Cách đóng socket của backend **không đổi** — chỉ không in lỗi vô nghĩa.

## 6. Design tokens (terminal)

Bảng màu nằm **tách riêng** trong `src/UI/theme.py` (thuần dữ liệu: không import
prompt_toolkit, không đọc state). `TuiApp` dựng `Style.from_dict(theme.style_dict(...))`; mỗi
lần render so `(theme, bubble_style)` với lần trước và thay `app.style` nếu đổi — nên chọn theme
trong Settings là **đổi ngay**, không cần khởi động lại. Tên class giữ nguyên giữa các theme,
phần vẽ trong `tui.py` không biết theme nào đang bật.

Bốn theme (đều là OLED dark): `dark-green` (mặc định), `cyan-blue`, `dracula`, `monochrome`.
Mỗi theme cùng bộ token:

| Token | dark-green | Dùng cho |
| :--- | :--- | :--- |
| accent | `#22C55E` | tên mình, prompt, viền bong bóng của mình, online, lệnh trong /help |
| notice | `#38BDF8` | nhãn tin của peer, thông báo hệ thống |
| error | `#EF4444` | lỗi |
| warn | `#F59E0B` | `away`, cảnh báo, badge chưa đọc |
| muted | `#94A3B8` | tên peer, mô tả, footer modal |
| dim | `#64748B` | viền khung, giờ, `ip:port`, gợi ý, nền `backdrop` |
| dialog_bg | `#0F172A` | nền modal /help / Settings / downloads |
| toast_bg | `#0F2A1D` | nền toast thông báo |
| tab_active_bg | `#14532D` | tab đang chọn |

Chế độ plain (pipe) không màu để log test sạch.

## 7. Cách chạy & test

```bash
pip install -r requirements.txt
py src/lanchat.py --name Vũ                 # chạy trong LAN
py src/lanchat.py --name Vũ --port 5001     # nhiều bản 1 máy: mỗi bản 1 cổng
```

- 2 máy: cả hai chạy lệnh đầu, cho Python qua Windows Firewall, dùng hotspot điện thoại nếu Wi-Fi trường chặn broadcast.
- 1 máy: mỗi bản một `--port` khác nhau. Discovery broadcast theo từng interface (psutil) nên hai bản trên cùng một máy có thể không thấy nhau tuỳ máy — muốn test chat/file ngay trên 1 máy thì dùng peer giả hoặc 2 máy/hotspot.

### 7.1 Ba bộ test tự động

| File | Kiểm tra | Lệnh |
| :--- | :--- | :--- |
| `tests/smoke_tui.py` | bơm chuỗi phím (↑↓, Space, F1-F3, Ctrl+P/J, PageUp/Down, Esc) rồi **soát từng ô ký tự** màn hình bằng VT emulator 32×112: đủ 4 góc khung, 3 tab, thanh trạng thái, prompt `[Tuấn] >` / `[Tuấn],[Khánh] >`, tiêu đề `Chat với …` / `Multi-Peer …` / `System Logs …`, bong bóng + giờ, thanh file ghim, modal Settings/help/downloads; kiểm cả `.chat_data/*.json` | `py tests/smoke_tui.py` |
| `tests/e2e_multi.py` | Multi-Peer: 1 tin → đúng 1 gói/peer, lịch sử riêng từng peer, prompt, bỏ tick, `/leave` | `py tests/e2e_multi.py` |
| `tests/e2e_network.py` | 2 tiến trình thật trên loopback: UDP discovery, `HI`, chat 2 chiều (tiếng Việt), gửi file (so byte), lưu lịch sử, `/status`, `/reload`, `/help` | `py tests/e2e_network.py` |

Cả ba chạy bằng pipe input + output giả (không cần terminal thật, không cần LAN), in `ok …` cho
từng mục và kết thúc bằng `TẤT CẢ KIỂM TRA ĐỀU ĐẠT`; exit code khác 0 nếu có mục FAIL.

`smoke_tui.py` mang theo một **VT emulator tối giản** (class `VT` + `ScreenOutput`) xử lý đúng
cờ "chờ xuống dòng" ở cột cuối — điểm mà `pyte` và các harness split-theo-`\r\n` đều làm sai,
khiến viền khung trông như bị lệch dù thực tế đúng. Nhờ vậy test bắt được lỗi bố cục thật
(khung chat cao 1 dòng, Settings "Window too small", tiêu đề Frame bị cắt).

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
- **Vũ:** review PR `warmup/khanh` + `warmup/tuan`; thêm cột ý kiến cho 10 quyết định kick-off; viết README cuối + ghép báo cáo; chụp ảnh 4 theme cho báo cáo.

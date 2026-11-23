# LAN Chat — Đặc tả giao thức + interface (bản nháp)

Bản nháp để cả nhóm thảo luận và chốt trong buổi kick-off CN 15/11. Chỗ nào ghi **\[cần chốt\]** là đề xuất, chưa phải quyết định.

## 1. Kiến trúc

Mỗi peer chạy cùng một chương trình, không có server. Bên trái là phần UDP (tìm nhau), bên phải là phần TCP (chat + file); tất cả gặp nhau ở `state.py`.

![kiến trúc một peer · 6 loại thread + dữ liệu dùng chung](img/architecture.png)

Ngoài `state.lock`, việc in ra màn hình cũng có khóa riêng trong `ui.show()`: mọi thread chỉ in qua hàm này, không gọi `print()` trực tiếp.

## 2. Giao thức UDP (discovery + status)

Mỗi peer gửi một datagram text UTF-8 lên cổng UDP 9999 mỗi 3 giây, đến địa chỉ broadcast `255.255.255.255` (test offline trên một máy: `127.255.255.255`).

```
HELLO|<name>|<tcp_port>|<status>
ví dụ: HELLO|Khánh|5000|online
```

| Trường | Ý nghĩa | Ràng buộc |
| --- | --- | --- |
| `name` | Tên hiển thị | Không chứa `\|` |
| `tcp_port` | Cổng TCP peer đang lắng nghe | Mặc định 5000, đổi bằng `--port` |
| `status` | `online` hoặc `away` | Đổi bằng `/status`, gửi ngay không chờ 3 giây **\[cần chốt\]** |

**Bên nhận:**

- Peer được định danh bằng cặp `(ip, tcp_port)`, không phải bằng tên, vì hai máy có thể trùng tên và nhiều bản chạy trên một máy có cùng IP **\[cần chốt\]**.
- Bỏ qua gói của chính mình: so sánh `(ip, tcp_port)` với địa chỉ của mình (chỉ so tên như file mẫu thì lỗi khi trùng tên).
- Mỗi lần nhận `HELLO`: cập nhật `last_seen = time.time()`, tên và status. Peer mới → in `[*] <name> is online`.
- Thread kiểm tra mỗi 1 giây: peer có `now - last_seen > 10` → xóa và in `[*] <name> went offline`.
- Gói sai định dạng → bỏ qua, không crash.
- **Tùy chọn:** khi `/quit` gửi thêm `BYEUDP|<name>|<tcp_port>` để người khác xóa ngay, không phải chờ 10 giây **\[cần chốt\]**.

**Socket UDP:** bật `SO_REUSEADDR` (và `SO_REUSEPORT` nếu có) **trước** `bind(("", 9999))`, bật `SO_BROADCAST`. Làm theo `udp_broadcast_demo.py` của thầy.

## 3. Giao thức TCP (chat + gửi file)

Mỗi frame gồm **một dòng header kết thúc bằng `\n`**, theo sau (nếu có) là **đúng N byte payload**. Header là text UTF-8, các trường cách nhau bằng `|`, dài tối đa 1024 byte; quá dài thì coi là lỗi giao thức và đóng kết nối.

| Frame | Header | Payload | Khi nào gửi |
| --- | --- | --- | --- |
| Chào | `HI\|<name>\|<tcp_port>` |  |  |
| Tin nhắn | `MSG\|<len>` | `len` byte UTF-8 của nội dung |  |
| File | `FILE\|<size>\|<filename>` |  |  |
| Kết thúc | `BYE` | không có | `/leave` hoặc `/quit` |

`<len>` và `<size>` luôn tính bằng **byte**: `data = text.encode("utf-8")` rồi `len(data)`. `filename` là trường cuối, nên tách header bằng `split("|", 2)`; bên gửi chỉ gửi tên file (`os.path.basename`), không gửi đường dẫn.

### Đọc frame

- `recv_line(sock)`: đọc từng byte đến khi gặp `\n` (header ngắn nên chậm không đáng kể, và không bị đọc lố sang payload).
- `recv_exact(sock, n)`: gọi `recv()` lặp lại, nối các mảnh, đến khi đủ `n` byte. `recv()` trả về `b""` nghĩa là bên kia đã đóng → ném lỗi `ConnectionClosed`.
- **\[cần chốt\]** Cách thay thế: `sock.makefile("rb")` có sẵn `readline()` và `read(n)`. Gọn hơn, nhưng vấn đáp có thể hỏi "tại sao cần lặp `recv()`", nên nhóm vẫn nên tự viết `recv_exact`.

### Luồng chat

1. A gõ `/chat B`. Nếu đã có kết nối chat với B (B gọi tới trước) thì chỉ chuyển sang B và in tin chưa đọc, không mở kết nối mới.
2. Chưa có: A kết nối tới `(ip, tcp_port)` của B, timeout 5 giây, rồi gửi `HI|A|5000|chat`.
3. Thread acceptor của B nhận kết nối, tạo một thread receiver. Receiver đọc `HI`, ghi kết nối vào bảng `connections[(ip_A, 5000)]`.
4. Hai bên gửi `MSG` qua lại. Tin từ người đang chat thì in ngay; tin từ người khác thì lưu vào lịch sử, `unread += 1`, in thông báo.
5. `/leave`: gửi `BYE`, đóng socket, xóa khỏi bảng. Bên kia nhận `BYE` (hoặc `b""`) thì in thông báo và cũng xóa.

**\[cần chốt\]** Mỗi cặp peer chỉ có một kết nối chat. Nếu A và B cùng `/chat` nhau đúng một lúc thì có thể thành hai kết nối; cách đơn giản: giữ kết nối mới nhất, đóng kết nối cũ.

### Luồng gửi file

1. A gõ `/send report.pdf`. Kiểm tra file tồn tại trước (không có → báo lỗi, dừng).
2. Tạo thread file sender: mở **kết nối TCP mới** tới B, gửi `HI|A|5000|file`, rồi `FILE|<size>|report.pdf`, rồi đọc file theo khối 64 KB và `sendall()` từng khối, cập nhật % tiến độ.
3. Receiver bên B thấy `purpose=file`: đọc `FILE`, ghi vào `downloads/report.pdf.part`, đọc đúng `size` byte, cập nhật %. Đủ byte → đổi tên bỏ `.part`, in `[*] Received report.pdf from A`.
4. Gửi xong, đóng kết nối file. Kết nối chat không bị ảnh hưởng.

**\[cần chốt\]** Tên file trùng trong `downloads/` → thêm hậu tố `  (1) `, `  (2) `. Tiến độ in mỗi 10% hoặc cập nhật cùng một dòng.

## 4. Cấu trúc code và interface

Mọi file dưới đây nằm trong `src/` (chạy bằng `py src/lanchat.py`). Mỗi file có một owner. Các module chỉ gọi nhau qua những hàm dưới đây, nên 3 người code song song được; ai muốn đổi chữ ký hàm thì báo cả nhóm trước.

| File | Owner | Chứa gì |
| --- | --- | --- |
| `lanchat.py` | Vũ | Đọc tham số `--name`, `--port`, khởi động các thread, chạy vòng lặp nhập lệnh |
| `state.py` | Khánh | Dữ liệu dùng chung + một `Lock` duy nhất |
| `framing.py` | Khánh | Đóng gói và đọc frame (`recv_line`, `recv_exact`) |
| `chat.py` | Khánh | Acceptor, receiver, mở/đóng kết nối chat, gửi tin |
| `discovery.py` | Tuấn | UDP broadcaster, listener, thread xóa peer quá 10 giây |
| `filetransfer.py` | Tuấn | Gửi file (thread riêng), nhận file vào `downloads/` |
| `UI/ui.py` | Vũ | `prompt_toolkit`, hàm `show()` có khóa |
| `UI/commands.py` | Vũ | Phân tích `/list`, `/chat`, `/send`... và gọi đúng module |

### Dữ liệu dùng chung (`state.py`)

```python
lock = threading.Lock()          # mọi đọc/ghi bên dưới phải nằm trong `with lock:`
me = {"name": str, "port": int, "status": "online"}
peers = {}         # (ip, tcp_port) -> {"name", "status", "last_seen"}
connections = {}   # (ip, tcp_port) -> socket chat đang mở
history = {}       # (ip, tcp_port) -> list các dòng "[name] text"
unread = {}        # (ip, tcp_port) -> int
current = None     # (ip, tcp_port) của người đang chat, hoặc None
```

Quy tắc: giữ lock thật ngắn, **không** gọi `send()`/`recv()` hay `ui.show()` khi đang giữ lock (tránh treo cả chương trình). Copy dữ liệu cần dùng ra ngoài, nhả lock, rồi mới gửi hoặc in.

### Hàm giao tiếp giữa module

```python
# framing.py — Khánh (đặc tả ban đầu gọi là protocol.py)
def send_frame(sock, header: str, payload: bytes = b"") -> None
def recv_line(sock) -> str                 # đọc header đến '\n'
def recv_exact(sock, n: int) -> bytes      # lặp recv() đến đủ n byte
class ConnectionClosed(Exception): ...

# chat.py — Khánh
def start_acceptor(port: int) -> None      # thread chờ kết nối TCP
def open_chat(peer_key) -> None            # /chat
def send_message(text: str) -> None        # gửi cho state.current
def leave_chat() -> None                   # /leave
def close_all() -> None                    # /quit

# discovery.py — Tuấn
def start_discovery() -> None              # broadcaster + listener + reaper
def send_presence_now() -> None            # gọi ngay sau /status
def find_peer(name_or_number: str)         # -> peer_key hoặc None, dùng cho /chat
def list_peers() -> list                   # dùng cho /list, thứ tự cố định

# filetransfer.py — Tuấn
def send_file(peer_key, path: str) -> None # tạo thread, trả về ngay
def receive_file(sock, header: str, sender_name: str) -> None  # chat.py gọi khi gặp FILE

# UI/ui.py — Vũ
def show(text: str) -> None                # MỌI thread in ra màn hình qua hàm này
def run_prompt(on_line) -> None            # vòng lặp nhập, gọi on_line(text) mỗi dòng
```

Để code song song trước khi module khác xong, mỗi người tạo bản giả (stub) của hàm mình cần, ví dụ `ui.show = print` hoặc `find_peer` trả về một peer cố định.

## 5. Xử lý lỗi

Nguyên tắc chung: lỗi ở một kết nối chỉ được làm chết thread của kết nối đó, không bao giờ làm crash cả chương trình. Mọi thread bọc vòng lặp chính trong `try/except` và báo qua `ui.show()`.

| Tình huống | Dấu hiệu trong code | Chương trình làm gì | Owner |
| --- | --- | --- | --- |
| Peer tắt ngang / crash | `recv()` trả `b""`, hoặc `ConnectionResetError` | In `[*] <name> disconnected`, xóa khỏi `connections`; nếu là người đang chat thì `current = None`, về prompt | Khánh |
| `/chat` tới người đã offline | `connect()` timeout hoặc `ConnectionRefusedError` | In lỗi, không đổi `current` | Khánh |
| `/chat` tên không có trong danh sách | `find_peer()` trả `None` | In `No such user. Type /list` | Vũ |
| Gửi tin khi chưa chọn ai | `current is None` | In `Use /chat <name> first` | Vũ |
| Header sai định dạng | Parse lỗi, hoặc header quá 1024 byte | In cảnh báo, đóng kết nối đó | Khánh |
| `/send` file không tồn tại | `os.path.isfile()` sai | In lỗi, không mở kết nối | Tuấn |
| Gửi file bị đứt giữa chừng | Lỗi socket khi gửi; bên nhận nhận chưa đủ `size` byte | Bên gửi báo lỗi; bên nhận báo lỗi và **xóa file `.part`** | Tuấn |
| Gói UDP lạ | Không đúng 4 trường hoặc không bắt đầu bằng `HELLO` | Bỏ qua im lặng | Tuấn |
| Cổng TCP đã có người dùng | `bind()` ném `OSError` | In lỗi gợi ý dùng `--port` khác, thoát | Khánh |
| Lệnh sai | Bắt đầu bằng `/` nhưng không khớp lệnh nào | In help ngắn | Vũ |
| `/quit` hoặc Ctrl+C | — | Gửi `BYE` tới mọi kết nối, đóng socket, dừng thread (thread đặt `daemon=True`) | Vũ + Khánh |

## 6. Cần chốt ở buổi kick-off (CN 15/11)

Tick từng mục khi cả nhóm đã thống nhất, rồi sửa các chỗ **\[cần chốt\]** ở trên thành quyết định chính thức.

- [ ] Định danh peer bằng `(ip, tcp_port)` thay vì tên
- [ ] Giới hạn độ dài tên; tên có ký tự `|` thì xử lý thế nào
- [ ] `/status` gửi `HELLO` ngay hay chờ chu kỳ 3 giây
- [ ] Có gửi `BYEUDP` khi `/quit` không
- [ ] Header kết thúc bằng `\n` + payload N byte (giữ nguyên) hay đổi sang định dạng khác
- [ ] Tự viết `recv_exact` hay dùng `makefile()`
- [ ] Xử lý khi hai người `/chat` nhau cùng lúc
- [ ] Đặt tên file trùng trong `downloads/` và cách hiển thị % tiến độ
- [ ] Chữ ký các hàm ở mục 4: ai cần thêm hoặc đổi hàm nào
- [ ] Phiên bản Python tối thiểu (đề xuất 3.10+) và hệ điều hành mỗi người dùng để test

"""
Lớp giao diện — owner: Vũ.

Đây là cửa duy nhất mà các module khác dùng để nói chuyện với người dùng:
`notice()`, `warn()`, `error()`, `chat_line()`, `progress()`... Backend không
biết gì về cách hiển thị, nên thay giao diện không phải sửa một dòng socket nào.

Hai chế độ:
* **Full-screen TUI** (`UI/tui.py`) khi chạy trong terminal thật: header, cột
  online, khung chat bong bóng, ô nhập cố định, modal /help.
* **Plain** khi stdin/stdout bị pipe (test tự động, log): in từng dòng như cũ.

Mọi thread được phép gọi các hàm ở đây. TUI nhận sự kiện qua ChatModel (có lock)
và tự redraw; plain in trực tiếp.

File này chỉ đọc `state` để hiển thị (peers/current/unread/me) và dọn
`state.history` trong `show_history()` — không mở socket, không sửa dữ liệu mạng.
"""

from __future__ import annotations

import sys
import threading
import time

# Hai cách import: `python -m src.lanchat` (package) và `py src/lanchat.py`
# (src/ nằm trên sys.path -> UI là package top-level, không có `..`).
try:
    from . import tui as _tui_mod
except ImportError:  # pragma: no cover
    import tui as _tui_mod  # type: ignore[no-redef]

try:
    from .. import state
except ImportError:  # pragma: no cover
    import state  # type: ignore[no-redef]

# ---------------------------------------------------------------- Trạng thái ----
_app: "_tui_mod.TuiApp | None" = None      # TUI đang chạy (None = plain)
_pending: list = []                        # sự kiện chờ tới khi TUI bật
_tui_enabled: bool | None = None           # None = chưa kiểm tra
_progress_last: dict[str, int] = {}         # plain mode: mốc 10% đã in
_suppress_until = 0.0                       # cửa sổ bỏ qua "disconnected"
_suppress_name: str | None = None
_lock = threading.Lock()

# ------------------------------------------------------- Bản dịch hiển thị ----
# Backend gửi thông báo tiếng Anh (wire protocol giữ nguyên); UI đổi sang tiếng
# Việt ở đây. Chỉ thay chữ hiển thị, không đổi gói tin.
_RULES = [
    (r"^New message from (.+?) \((\d+) unread\)$", r"Tin nhắn mới từ \1 (\2 chưa đọc)"),
    (r"^(.+) is online$", r"\1 đã online"),
    (r"^(.+) is now online$", r"\1 đã online trở lại"),
    (r"^(.+) is now away$", r"\1 đã chuyển sang away"),
    (r"^(.+) left \(BYEUDP\)$", r"\1 đã rời mạng"),
    (r"^(.+) went offline$", r"\1 đã offline"),
    (r"^Listening on TCP port (\d+)$", r"Đang nghe TCP cổng \1"),
    (r"^Broadcasting presence on UDP port (\d+)$", r"Đang phát hiện diện UDP cổng \1"),
    (r"^Presence interval ([\d.]+)s, timeout ([\d.]+)s$", r"Chu kỳ \1 giây, timeout \2 giây"),
    (r"^Chatting with (.+)$", r"Đang chat với \1"),
    (r"^Connected to (.+)$", r"Đã kết nối tới \1"),
    (r"^Left the chat$", "Đã rời cuộc chat"),
    (r"^Sent (.+)$", r"Đã gửi \1"),
    (r"^Received (.+) from (.+)$", r"Đã nhận \1 từ \2"),
    (r"^(.+) disconnected: (.+)$", r"\1 đã ngắt kết nối: \2"),
    (r"^Message failed: (.+)$", r"Gửi tin thất bại: \1"),
    (r"^Cannot chat with (.+?): (.+)$", r"Không chat được với \1: \2"),
    (r"^Use /chat <name> first$", "Chưa chọn người để chat. Gõ /chat <tên> trước"),
    (r"^File not found: (.+)$", r"Không tìm thấy file: \1"),
    (r"^File send failed: (.+)$", r"Gửi file thất bại: \1"),
    (r"^File receive failed: (.+)$", r"Nhận file thất bại: \1"),
    (r"^Port already in use\?.*$", "Cổng đã có người dùng, thử --port khác"),
    (r"^Cannot listen on TCP port (\d+): (.+)$", r"Không nghe được cổng TCP \1: \2"),
    (r"^Cannot open UDP port (\d+): (.+)$", r"Không mở được cổng UDP \1: \2"),
]


def _vi(text: str) -> str:
    """Đổi các câu thông báo quen thuộc của backend sang tiếng Việt."""
    import re

    for pattern, replacement in _RULES:
        if re.match(pattern, text):
            return re.sub(pattern, replacement, text)
    return text


# --------------------------------------------------------------- Tiện ích ----
def human_size(nbytes: int) -> str:
    """1048576 -> '1.0 MB' cho dòng tiến độ."""
    if nbytes < 1024:
        return f"{nbytes} B"
    size = float(nbytes)
    for unit in ("KB", "MB"):
        size /= 1024
        if size < 1024:
            return f"{size:.1f} {unit}"
    return f"{size / 1024:.1f} GB"


def _plain(line: str = "") -> None:
    try:
        print(line, flush=True)
    except (OSError, ValueError):
        pass


def _tui_ready() -> bool:
    global _tui_enabled
    if _tui_enabled is None:
        try:
            _tui_enabled = bool(sys.stdin.isatty() and sys.stdout.isatty())
        except (OSError, ValueError):
            _tui_enabled = False
    return _tui_enabled


def _emit(kind: str, text: str, **meta) -> None:
    """Đưa sự kiện vào đúng kho: tin chat theo peer, còn lại vào system log."""
    _sync_chat_histories()                    # nạp tin backend đã lưu trước đó
    entry = _tui_mod.Entry(kind, time.strftime("%H:%M"), text=text, **meta)
    if not _tui_ready():
        if kind == "msg":                     # plain mode: "HH:MM [Tên] ..."
            _plain(f'{entry.ts} [{meta.get("name", "?")}] {text}')
        else:
            _emit_plain(kind, text)
        return
    with _lock:
        app = _app
        if app is None:
            _pending.append(entry)
            # Lỗi trước khi TUI kịp bật (vd. cổng bận) vẫn phải nhìn thấy được.
            if kind in ("error", "warn"):
                _plain("[!] " + text)
            return
    if kind == "msg":
        with state.lock:
            key = state.current
        if key is None:                       # hiếm: peer vừa đổi trạng thái
            key = ("?", meta.get("name", "?"))
        app.model.add_chat(key, entry)
    else:
        app.model.add_log(entry)


def _emit_plain(kind: str, text: str) -> None:
    marker = {"error": "[!]", "warn": "[!]", "notice": "[*]", "history": "   "}.get(
        kind, "[*]"
    )
    _plain(f"{marker} {text}")


def _split_history_line(line: str) -> tuple[str, str]:
    """state.history lưu dạng "[Tên] nội dung" -> (Tên, nội dung)."""
    if line.startswith("[") and "] " in line:
        name, _, text = line[1:].partition("] ")
        return name, text
    return "peer", line


def _sync_chat_histories() -> None:
    """Chuyển tin backend đã lưu (state.history) vào lịch sử riêng từng peer.

    Backend ghi "[Tên] nội dung" vào `state.history[key]` khi tin đến lúc cuộc
    chat chưa mở. UI đọc rồi xoá để hiển thị lại nguyên vẹn trong
    `chat_histories[key]`, và để commands.show_history không in trùng.
    """
    with _lock:
        app = _app
    if app is None:
        return                                # plain mode: để show_history in
    with state.lock:
        current = state.current
        pending = [(key, list(lines)) for key, lines in state.history.items() if lines]
        state.history.clear()
    for key, lines in pending:
        for line in lines:
            name, text = _split_history_line(line)
            app.model.add_chat(
                key,
                _tui_mod.Entry("msg", "", text=text, name=name, mine=False),
                pin=(key == current),
            )


# ------------------------------------------------------------ API hiển thị ----
def show(text: str = "", key: str = "") -> None:
    """Một dòng bất kỳ; giữ cho tương thích với code cũ."""
    kind = {"error": "error", "warn": "warn"}.get(key, "notice")
    _emit(kind, text)


def notice(text: str) -> None:
    """Dòng hệ thống: online/offline, đã kết nối, tin mới..."""
    _emit("notice", _vi(text))


def warn(text: str) -> None:
    """Cảnh báo không chặn chương trình."""
    if _is_suppressed(text):
        return
    _emit("warn", _vi(text))


def error(text: str) -> None:
    """Lỗi người dùng thấy được — chương trình vẫn chạy tiếp."""
    _emit("error", _vi(text))


def chat_line(name: str, text: str, mine: bool = False) -> None:
    """Một tin nhắn; TUI vẽ bong bóng trái (peer) / phải (mình)."""
    _emit("msg", text, name=name, mine=mine)


def show_history(key) -> None:
    """Nạp lịch sử tin nhắn của peer `key` (TUI: giữ trong chat_histories).

    Không in gì thêm để khung chat chỉ có bong bóng; unread được xoá để badge
    ở sidebar biến mất khi đã mở cuộc chat.
    """
    if not _tui_ready():
        with state.lock:
            lines = state.history.pop(key, [])
            state.unread.pop(key, None)
        if not lines:
            return
        _plain(f"[*] {len(lines)} tin nhắn chưa đọc")
        for line in lines:
            _plain(f"   {line}")
        return
    _sync_chat_histories()
    with state.lock:
        state.unread.pop(key, None)


def progress(name: str, done: int, total: int) -> None:
    """Tiến độ truyền file, một dòng cập nhật tại chỗ."""
    total = max(total, 1)
    done = min(done, total)
    if _tui_ready():
        with _lock:
            app = _app
        if app is not None:
            app.model.add_progress(name, done, total)
            return
    step = min(10, done * 10 // total)
    if _progress_last.get(name) == step and done < total:
        return
    _progress_last[name] = step
    if done >= total:
        _progress_last.pop(name, None)
    bar = "█" * step + "░" * (10 - step)
    _plain(f"[*] {name}  [{bar}] {step * 10:3d}%  {human_size(done)}/{human_size(total)}")


def progress_reset(name: str) -> None:
    _progress_last.pop(name, None)


def peers_panel(rows: list[tuple], current_key) -> None:
    """TUI: cột online luôn hiển thị nên chỉ cần nhắc redraw."""
    if _tui_ready():
        with _lock:
            app = _app
        if app is not None:
            app._invalidate()
            return
    _plain("")
    _plain(f"Online ({len(rows)}):")
    if not rows:
        _plain("  Chưa thấy ai online.")
    for index, (key, name, ip, port, status) in enumerate(rows, start=1):
        active = "▸" if current_key is not None and key == current_key else " "
        _plain(f" {active}{index:>2}. {name:<14} {ip}:{port}  {status}")
    _plain("")


def help_panel(rows: list[tuple[str, str]]) -> None:
    """TUI: mở modal giữa màn hình; plain: in bảng lệnh như cũ."""
    if _tui_ready():
        with _lock:
            app = _app
        if app is not None:
            app.show_help(rows)
            return
    _plain("")
    _plain("Commands")
    for usage, description in rows:
        _plain(f"  {usage:<24} {description}")
    _plain("")
    _plain("  Gõ chữ thường (không có /) để gửi tin cho người đang chat.")
    _plain("")


def banner(me: dict) -> None:
    """TUI: không in gì (header lấy từ state.me); plain: khung chào."""
    if _tui_ready():
        return
    _plain("")
    _plain("┌─ LAN CHAT · peer-to-peer ─────────────────────────────┐")
    _plain(f"│ {me['name']} · TCP :{me['port']} · UDP :{me['udp_port']}")
    _plain("│ /help xem lệnh · /list xem ai online · Ctrl+C để thoát")
    _plain("└────────────────────────────────────────────────────────┘")


def goodbye(me: dict) -> None:
    _plain("")
    _plain(f"[*] {me.get('name', '')} đã thoát. Hẹn gặp lại!")


# ------------------------------------------------ Bỏ qua lỗi khi tự /leave ----
def suppress_disconnect(name: str | None = None, seconds: float = 1.5) -> None:
    """Bỏ qua thông báo '<peer> disconnected: ...' ngay sau khi tự /leave.

    Không đổi cách đóng socket: backend vẫn báo y như cũ, chỉ UI không hiển thị
    lỗi WinError 10053 do chính mình vừa chủ động đóng kết nối.
    """
    global _suppress_until, _suppress_name
    _suppress_until = time.monotonic() + max(0.0, seconds)
    _suppress_name = name


def _is_suppressed(text: str) -> bool:
    if time.monotonic() > _suppress_until:
        return False
    if "disconnected" not in text:
        return False
    if _suppress_name is not None and _suppress_name not in text:
        return False
    return True


# ------------------------------------------------------------ Vòng lặp nhập ----
def run_prompt(on_line, input=None, output=None) -> None:
    """Đưa bàn phím cho người dùng. TUI nếu có terminal thật, ngược lại plain."""
    global _app, _tui_enabled
    if not _tui_ready():
        _run_plain(on_line)
        return

    try:
        app = _tui_mod.TuiApp(on_line, sync_state=_sync_chat_histories)
    except Exception as exc:  # prompt_toolkit không dựng được -> dùng plain
        _tui_enabled = False
        _plain(f"[!] Không mở được giao diện full-screen ({exc}). Chạy chế độ thường.")
        _run_plain(on_line)
        return

    with _lock:
        _app = app
        pending = list(_pending)
        _pending.clear()
    for entry in pending:
        if entry.kind == "msg":
            app.model.add_chat(("?", "?"), entry)
        elif entry.kind == "progress":
            app.model.add_progress(entry.name, entry.done, entry.total)
        else:
            app.model.add_log(entry)

    try:
        app.run(input=input, output=output)
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        _tui_enabled = False
        _plain(f"[!] Giao diện full-screen lỗi ({exc}). Chạy chế độ thường.")
        _run_plain(on_line)
    finally:
        with _lock:
            _app = None


def _run_plain(on_line) -> None:
    """Chế độ ống/không console: đọc stdin, in từng dòng như trước đây."""
    for raw in sys.stdin:
        on_line(raw.rstrip("\n"))
        if state.shutdown.is_set():
            return

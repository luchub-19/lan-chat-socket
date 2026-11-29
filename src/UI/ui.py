"""
Lớp giao diện — owner: Vũ.

Đây là cửa duy nhất mà các module khác dùng để nói chuyện với người dùng:
`notice()`, `warn()`, `error()`, `chat_line()`, `message_received()`,
`progress()`, `file_received()`... Backend không biết gì về cách hiển thị, nên
thay giao diện không phải sửa một dòng socket nào.

Hai chế độ:
* **Full-screen TUI** (`UI/tui.py`) khi chạy trong terminal thật: header tab,
  top status bar, sidebar (chọn nhiều người nhận), khung chat bong bóng,
  thanh truyền file ghim đáy, toast, modal /help · Settings · /downloads.
* **Plain** khi stdin/stdout bị pipe (test tự động, log): in từng dòng như cũ.

Mọi thread được phép gọi các hàm ở đây. TUI nhận sự kiện qua ChatModel (có lock)
và tự redraw; plain in trực tiếp.

File này chỉ đọc `state` để hiển thị (peers/current/unread/multi/me), ghi lịch
sử qua `storage` và cấu hình qua `settings` — không mở socket, không sửa dữ
liệu mạng.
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
    from .. import discovery, notify, settings, state, storage
    from . import systeminfo
except ImportError:  # pragma: no cover
    import discovery  # type: ignore[no-redef]
    import notify  # type: ignore[no-redef]
    import settings  # type: ignore[no-redef]
    import state  # type: ignore[no-redef]
    import storage  # type: ignore[no-redef]
    from UI import systeminfo  # type: ignore[no-redef]

# ---------------------------------------------------------------- Trạng thái ----
_app: "_tui_mod.TuiApp | None" = None      # TUI đang chạy (None = plain)
_pending: list = []                        # sự kiện chờ tới khi TUI bật
_tui_enabled: bool | None = None           # None = chưa kiểm tra
_progress_last: dict = {}                  # plain mode: mốc % đã in
_suppress_until = 0.0                      # cửa sổ bỏ qua "disconnected"
_suppress_name: str | None = None
_lock = threading.Lock()
_last_peer_event: dict = {}                # chống toast trùng khi peer đổi IP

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
    (r"^(.+) left the chat$", r"\1 đã rời cuộc chat"),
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
    try:
        nbytes = int(nbytes)
    except (TypeError, ValueError):
        nbytes = 0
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


def _current_app():
    with _lock:
        return _app


def _run_in_background(callback, *args) -> None:
    threading.Thread(
        target=_guard, args=(callback, args), daemon=True, name="ui-task"
    ).start()


def _guard(callback, args) -> None:
    try:
        callback(*args)
    except Exception as exc:  # một hành động UI lỗi không được làm chết app
        _emit("error", f"Lỗi giao diện: {exc}")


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
        key = meta.get("key")
        if key is None:
            with state.lock:
                key = state.current
        if key is None:                       # hiếm: peer vừa đổi trạng thái
            key = ("?", meta.get("name", "?"))
        if entry.peer is None:
            entry.peer = key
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
    chat chưa mở. UI đọc rồi xoá để hiển thị lại nguyên vẹn trong ChatModel và
    lưu vào `.chat_data/history.json`, đồng thời giữ cho badge chưa đọc đúng.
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
            stamp = time.strftime("%H:%M")
            bubble = _tui_mod.Entry(
                "msg", stamp, text=text, name=name, mine=False, peer=key
            )
            bubble.msg_id = _persist(key, name, text, mine=False)
            app.model.add_chat(key, bubble, pin=(key == current))


def _persist(key, name: str, text: str, *, mine: bool) -> str:
    """Ghi một tin vào lịch sử cục bộ (theo đúng khóa ip|cổng|udp của peer).

    Trả id của tin vừa lưu (rỗng nếu lỗi) để Entry đang hiện có thể mang cùng
    id, tránh nạp trùng khi mở lại chat.
    """
    if key is None:
        return ""
    try:
        storage_key = storage.key_for(key)
        storage.register(storage_key, name or "")
        return storage.append_message(storage_key, name or "", text, mine) or ""
    except Exception:  # lỗi file không được làm mất tin nhắn trên màn hình
        return ""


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


def chat_line(name: str, text: str, mine: bool = False, key=None, multi: bool = False) -> None:
    """Một tin nhắn; TUI vẽ bong bóng trái (peer) / phải (mình).

    Lịch sử được ghi ở CẢ hai chế độ (plain lẫn TUI) — đây là hành vi mới của
    `/history`, không phải thay đổi gì ở tầng mạng.
    """
    entry = _tui_mod.Entry(
        "msg", time.strftime("%H:%M"), text=text, name=name, mine=mine,
        multi=multi, peer=key,
    )
    if not _tui_ready():
        _plain(f'{entry.ts} [{"Bạn" if mine else name}] {text}')
        with state.lock:
            target = key or state.current
        if target is not None:
            _persist(
                target, (settings.get("name") or name) if mine else name, text, mine=mine
            )
        return
    _app_ref = _current_app()
    if _app_ref is None:
        with _lock:
            _pending.append(entry)
        return
    if multi:
        # Tin gửi nhiều người: một bong bóng ở mỗi cuộc chat nhận (lịch sử riêng
        # của từng người vẫn đúng), khung Multi-Peer gộp lại theo thời điểm.
        with state.lock:
            targets = [target for target in state.multi if target in state.connections]
        for target in targets:
            bubble = _tui_mod.Entry(
                "msg", entry.ts, text=text, name=name, mine=True,
                multi=True, peer=target,
            )
            bubble.msg_id = _persist(
                target, settings.get("name") or name, text, mine=True
            )
            _app_ref.model.add_chat(target, bubble)
        if not targets:
            _app_ref.model.add_log(entry)
        return
    if key is None:
        with state.lock:
            key = state.current
    if key is None:
        _app_ref.model.add_log(entry)
        return
    entry.msg_id = _persist(
        key, (settings.get("name") or name) if mine else name, text, mine=mine
    )
    _app_ref.model.add_chat(key, entry)


def message_received(key, name: str, text: str, unread: int) -> None:
    """Tin đến từ peer **không phải** cuộc chat đang mở.

    Backend đã tăng `state.unread` + ghi `state.history`; ở đây chỉ lo hiển thị:
    lưu lịch sử, thêm dòng system log, badge chưa đọc và toast/bíp/OS notify.
    """
    # Tin này đã nằm trong state.history (chat._deliver ghi trước khi gọi hàm
    # này). _sync_chat_histories() chuyển nó vào khung chat và lưu đúng MỘT
    # lần, nên dưới đây không thêm bong bóng hay ghi lịch sử lần nữa.
    _sync_chat_histories()
    storage_key = storage.key_for(key)
    storage.register(storage_key, name)

    if not _tui_ready():
        # Plain: chỉ báo số tin chưa đọc (như đề mẫu); nội dung in ra khi /chat
        # tới người đó (show_history lấy từ state.history).
        _plain(f"[*] Tin nhắn mới từ {name} ({unread} chưa đọc)")
        _persist(key, name, text, mine=False)
        return
    app = _current_app()
    with state.lock:
        current = state.current
        selected = set(state.multi)
        away = state.me.get("status") == "away"
    if app is not None:
        app.model.add_log(
            _tui_mod.Entry(
                "notice", time.strftime("%H:%M"),
                text=f"Tin nhắn mới từ {name} ({unread} chưa đọc)",
            )
        )
        focused = (current == key) or (key in selected)
        decision = notify.wants(kind="msg", focused_chat=focused, away=away)
        if decision["toast"] or decision["sound"] or decision["desktop"]:
            app.push_toast(
                f"{name}: {_snippet(text)}",
                icon="💬",
                sound=decision["sound"],
                desktop=decision["desktop"],
            )
    else:
        _persist(key, name, text, mine=False)


def file_received(sender_name: str, filename: str, path, peer_key=None) -> None:
    """File mới: toast + (tuỳ Settings) thông báo OS. Không chặn luồng nhận."""
    if not _tui_ready():
        return
    app = _current_app()
    if app is None:
        return
    with state.lock:
        away = state.me.get("status") == "away"
        focused = peer_key is not None and state.current == peer_key
    decision = notify.wants(kind="file", focused_chat=focused, away=away)
    if decision["toast"] or decision["desktop"]:
        app.push_toast(
            f"{sender_name} đã gửi file: {filename}",
            icon="📥",
            sound=decision["sound"],
            desktop=decision["desktop"],
        )


def _snippet(text: str, width: int = 42) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= width else text[: width - 1] + "…"


def show_history(key) -> None:
    """Nạp lịch sử tin nhắn của peer `key` (TUI: giữ trong ChatModel).

    Không in gì thêm để khung chat chỉ có bong bóng; unread được xoá để badge
    ở sidebar biến mất khi đã mở cuộc chat.
    """
    if not _tui_ready():
        with state.lock:
            lines = state.history.pop(key, [])
            state.unread.pop(key, None)
        if lines:
            _plain(f"[*] {len(lines)} tin nhắn chưa đọc")
            for line in lines:
                _plain(f"   {line}")
            return
        # Không có tin đang chờ -> in lịch sử đã lưu (vd. sau khi mở lại app).
        stored = storage.history_for(storage.key_for(key), limit=20)
        for message in stored:
            who = "Bạn" if message.get("mine") else message.get("name", "?")
            stamp = time.strftime("%H:%M", time.localtime(message.get("ts", 0) or 0))
            _plain(f"   {stamp} [{who}] {message.get('text', '')}")
        return
    _sync_chat_histories()
    with state.lock:
        state.unread.pop(key, None)
    app = _current_app()
    if app is not None:
        _restore_history_into_model(app, key)


def _restore_history_into_model(app, key) -> None:
    if key is None:
        return
    stored = storage.history_for(_as_storage_key(key))
    if not stored:
        return
    live = [entry for entry in app.model.chat_for(key) if entry.kind == "msg"]
    known_ids = {entry.msg_id for entry in live if getattr(entry, "msg_id", "")}
    restored = []
    for message in stored:
        mid = message.get("id", "")
        if mid and mid in known_ids:
            continue
        restored.append(
            _tui_mod.Entry(
                "msg",
                time.strftime("%H:%M", time.localtime(message.get("ts", 0) or 0)),
                text=message.get("text", ""),
                name=message.get("name", ""),
                mine=bool(message.get("mine")),
                peer=key,
                stamp=float(message.get("ts") or 0),
                msg_id=mid,
            )
        )
    merged = sorted(live + restored, key=lambda entry: entry.stamp)
    with app.model._lock:
        app.model._chats[key] = merged
    if app.model.on_change is not None:
        app.model.on_change(True)


def progress(name: str, done: int, total: int, **meta) -> None:
    """Tiến độ truyền file, ghim ở đáy khung chat (một dòng cập nhật tại chỗ)."""
    total = max(total, 1)
    done = max(0, min(done, total))
    if _tui_ready():
        app = _current_app()
        if app is not None:
            app.model.add_progress(name, done, total, **meta)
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
        app = _current_app()
        if app is not None:
            app.refresh_rows()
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


def help_panel(rows: list[tuple[str, str]], title: str = "Commands") -> None:
    """TUI: mở modal giữa màn hình; plain: in bảng lệnh như cũ."""
    if _tui_ready():
        app = _current_app()
        if app is not None:
            app.show_help(rows, title)
            return
    _plain("")
    _plain(title)
    for usage, description in rows:
        _plain(f"  {usage:<28} {description}")
    _plain("")
    _plain("  Gõ chữ thường (không có /) để gửi tin cho người đang chat.")
    _plain("")


def enter_multi_mode() -> None:
    """Vào chế độ /multi: bật nav mode để ↑↓/Space dùng được ngay."""
    app = _current_app()
    if app is not None:
        # Lệnh chạy ở thread riêng -> đổi UI phải qua UI thread.
        app._post(lambda: app.set_nav_mode(True))


def drop_history(keys) -> None:
    """Bỏ các cuộc chat vừa xoá khỏi bộ nhớ hiển thị (TUI)."""
    app = _current_app()
    if app is None:
        return

    def apply() -> None:
        for key in keys:
            app.model.drop_chat(key)
        app.refresh_rows()
        app._invalidate()

    app._post(apply)


def show_logs() -> None:
    """Về khung System Logs (nơi ghi log khởi động + sự kiện mạng)."""
    app = _current_app()
    if app is not None:
        app.show_logs()
        return
    _plain("[*] Log hệ thống nằm ở khung System Logs của giao diện full-screen.")


def banner(me: dict) -> None:
    """TUI: không in gì (header lấy từ state.me); plain: khung chào."""
    if _tui_ready():
        return
    _plain("")
    _plain("┌─ LAN CHAT · peer-to-peer ─────────────────────────────┐")
    _plain(f"│ {me['name']} · TCP :{me['port']} · UDP :{me['udp_port']}")
    _plain("│ /help xem lệnh · /reload quét lại · Ctrl+C để thoát")
    _plain("└────────────────────────────────────────────────────────┘")


def goodbye(me: dict) -> None:
    _plain("")
    _plain(f"[*] {me.get('name', '')} đã thoát. Hẹn gặp lại!")


# ------------------------------------------------ Hành động từ TUI (chuột/phím) ----
def handle_action(action: str, arg=None) -> None:
    """Callback cho TuiApp.on_action: nối một hành động giao diện tới logic.

    `open` (mở chat 1-1), `connect_multi` (tick một peer chưa có kết nối),
    `focus_multi` (bật chế độ Multi-Peer), `open_history`, `rename`.
    """
    import chat  # import trễ: chat.py cũng import ui (tránh vòng)

    if action == "open":
        key = arg
        with state.lock:
            name = state.peers.get(key, {}).get("name") or storage.known_name(
                storage.key_for(key)
            )
        if _peer_online(key):
            chat.open_chat(key)
            with state.lock:
                opened = state.current == key
            if not opened:
                return
        else:
            with state.lock:
                state.current = key
            notice(f"{name or key} đang offline — đang xem lịch sử đã lưu")
        storage.register(storage.key_for(key), name or "")
        show_history(key)
        _restore_into_tui(key)
        return

    if action == "connect_multi":
        key = arg
        if not _peer_online(key):
            error("Peer này đã offline, không mở được kết nối")
            return
        chat.open_chat(key)
        with state.lock:
            connected = key in state.connections
            if connected:
                state.multi.add(key)
        if connected:
            notice(f"Đã thêm {_peer_name(key)} vào người nhận Multi-Peer")
        return

    if action == "focus_multi":
        count = len([key for key in _selected() if _peer_online(key)])
        if count >= 2:
            notice(f"Multi-Peer: đang chọn {count} người nhận")
        return

    if action == "open_history":
        key = arg
        s_key = _as_storage_key(key)
        name = storage.known_name(s_key) or _peer_name(key)
        with state.lock:
            state.current = key
            state.multi.clear()
        notice(f"Đang xem lịch sử với {name or key}")
        show_history(key)
        _restore_into_tui(key)
        return

    if action == "rename":
        new_name = str(arg or "").strip()
        if not new_name:
            return
        with state.lock:
            old = state.me.get("name")
            state.me["name"] = new_name
        try:
            discovery.send_presence_now()      # báo tên mới ngay bằng HELLO
        except OSError:
            pass
        notice(f"Đã đổi tên hiển thị: {old} → {new_name}")
        return

    if action == "reload":
        reload_now()
        return

    if action == "show_downloads":
        app = _current_app()
        if app is not None:
            app.open_downloads(str(arg or ""))
        return


def _peer_online(key) -> bool:
    with state.lock:
        return key in state.peers or key in state.connections


def _peer_name(key) -> str:
    with state.lock:
        info = state.peers.get(key)
        if info:
            return info.get("name", "?")
        entry = state.connections.get(key)
        if entry:
            return entry.get("name", "?")
    return storage.known_name(storage.key_for(key)) or f"{key[0]}:{key[1]}"


def _selected() -> list:
    with state.lock:
        return list(state.multi)


def _restore_into_tui(key) -> None:
    app = _current_app()
    if app is not None:
        _restore_history_into_model(app, key)


# ------------------------------------------------------- Lệnh giao diện (TUI) ----
def open_settings_pane() -> None:
    """Mở tab Settings + modal cấu hình (dùng cho `/setting` / `/config`)."""
    app = _current_app()
    if app is not None:
        app.set_tab(_tui_mod.view.TAB_SETTINGS)
        return
    _plain("")
    _plain("Settings (chế độ thường — không có modal):")
    snapshot = settings.snapshot()
    for key in settings.PERSISTED:
        _plain(f"  {key:<20} {snapshot.get(key)}")
    _plain(f"  File: {settings.CONFIG_PATH}")
    _plain("")


def open_history_pane() -> None:
    app = _current_app()
    if app is not None:
        app.set_tab(_tui_mod.view.TAB_HISTORY)
        return
    rows = storage.all_peers()
    _plain("")
    _plain(f"Lịch sử ({len(rows)} peer):")
    for key, record in rows:
        names = record.get("names") or []
        name = storage.display_name(key, names[-1] if names else "?")
        _plain(f"  {name:<24} {record.get('messages', 0):>4} tin  ({key})")
        for message in storage.history_for(key, limit=6):
            who = "Bạn" if message.get("mine") else message.get("name", "?")
            stamp = time.strftime("%H:%M", time.localtime(message.get("ts", 0) or 0))
            _plain(f"      {stamp} [{who}] {message.get('text', '')}")
    _plain("")


def open_downloads_pane(peer: str = "") -> None:
    app = _current_app()
    if app is not None:
        app.open_downloads(peer)
        return
    rows = storage.transfers()
    _plain("")
    _plain(f"File đã gửi/nhận ({len(rows)}):")
    for item in reversed(rows):
        arrow = "↓" if item.get("direction") == "in" else "↑"
        _plain(
            f"  {arrow} {item.get('file', '?'):<28} {human_size(item.get('size', 0)):>9}"
            f"  {item.get('peer_name') or item.get('peer') or '?'}  {item.get('status', '')}"
        )
    _plain(f"  Thư mục: {settings.downloads_dir()}")
    _plain("")


def reload_now() -> None:
    """`/reload`: gửi HELLO ngay + làm mới Firewall/Signal/Broadcast trong UI."""
    try:
        discovery.send_presence_now()
    except (OSError, NameError):
        pass
    systeminfo.refresh_firewall(force=True)
    with state.lock:
        current = state.current
        selected = list(state.multi)
    systeminfo.refresh_signal(selected[0] if selected else current, force=True)
    app = _current_app()
    if app is not None:
        app.broadcast.started = time.monotonic()
        app.refresh_rows()
        app._invalidate()
    notice("Đã quét lại UDP discovery và làm mới Firewall / Signal / Broadcast")


def theme_changed() -> None:
    """Áp bảng màu mới ngay (dùng sau khi /setting theme đã ghi config)."""
    app = _current_app()
    if app is not None:
        app.apply_preview_settings()


def toggle_theme() -> None:
    """Đổi nhanh theme rồi ghi vào config.json (dùng trong /setting)."""
    order = list(_tui_mod.theme.THEMES)
    current = settings.get("theme")
    try:
        index = order.index(current)
    except ValueError:
        index = 0
    new_theme = order[(index + 1) % len(order)]
    settings.set("theme", new_theme)
    settings.save()
    app = _current_app()
    if app is not None:
        app.apply_preview_settings()
    notice(f"Bảng màu: {_tui_mod.theme.label(new_theme)}")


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
        app = _tui_mod.TuiApp(on_line, sync_state=_sync_chat_histories, on_action=handle_action)
    except Exception as exc:  # prompt_toolkit không dựng được -> dùng plain
        _tui_enabled = False
        _plain(f"[!] Không mở được giao diện full-screen ({exc}). Chạy chế độ thường.")
        _run_plain(on_line)
        return

    with _lock:
        _app = app
        pending = list(_pending)
        _pending.clear()
    try:
        _replay_pending(app, pending)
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


def _replay_pending(app, pending) -> None:
    """Đưa các sự kiện xảy ra trước khi TUI bật vào đúng chỗ."""
    with state.lock:
        current = state.current
    for entry in pending:
        try:
            if entry.kind == "msg":
                app.model.add_chat(entry.peer or current or ("?", "?"), entry)
            elif entry.kind == "progress":
                app.model.add_progress(entry.name, entry.done, entry.total)
            else:
                app.model.add_log(entry)
        except Exception:  # một sự kiện cũ hỏng không được chặn các sự kiện khác
            continue
    if current is not None:
        _restore_history_into_model(app, current)


def _run_plain(on_line) -> None:
    """Chế độ ống/không console: đọc stdin, in từng dòng như trước đây."""
    for raw in sys.stdin:
        on_line(raw.rstrip("\n"))
        if state.shutdown.is_set():
            return

def _as_storage_key(key) -> str:
    return key if isinstance(key, str) else storage.key_for(key)
"""
Bộ phân tích lệnh — owner: Vũ.

Mọi dòng người dùng gõ đi qua `handle_line()`. Chữ thường = tin nhắn; bắt đầu
bằng '/' = lệnh. File này chỉ phân tích cú pháp rồi gọi đúng module, không tự
đụng socket, không tự in — mọi thứ đi qua ui.*.

Thêm lệnh mới = viết một hàm `_cmd_xxx(argument)` rồi thêm một dòng vào bảng
COMMANDS ở cuối file; /help tự cập nhật theo bảng đó.
"""

try:
    from .. import chat, config, discovery, filetransfer, protocol, settings, state, storage
    from . import ui
except ImportError:
    import chat
    import config
    import discovery
    import filetransfer
    import protocol
    import settings
    import state
    import storage
    from UI import ui


def handle_line(line: str) -> None:
    """Điều tuyến một dòng nhập: chữ thường -> tin nhắn, '/word' -> lệnh."""
    line = line.strip()
    if not line:
        return
    if line == "/":                                # "/" một mình = mở trợ giúp
        _cmd_help("")
        return
    if not line.startswith("/"):
        try:
            chat.send_message(line)
        finally:
            # Multi-Peer là gửi một lần: luôn tự tắt, kể cả khi gửi lỗi.
            _exit_multi_after_send()
        return

    word, _, argument = line.partition(" ")
    entry = COMMANDS.get(word.lower())
    if entry is None:
        import difflib
        cmd_word = word.lower()
        matches = difflib.get_close_matches(cmd_word, list(COMMANDS.keys()), n=2, cutoff=0.5)
        hint = f" (gợi ý: {', '.join(matches)})" if matches else ""
        ui.warn(f"Lệnh không hợp lệ: {cmd_word}{hint}. Gõ /help hoặc nhấn F1 để xem danh sách lệnh")
        return
    entry[2](argument.strip())


# ---------------------------------------------------------------- Commands ----
def _cmd_help(argument: str = "") -> None:
    help_rows = [(usage, description) for usage, description, _ in COMMANDS.values()]
    if argument.strip().lower() in ("history", "setting", "settings", "config"):
        commands = [row for row in help_rows if argument.lower()[:4] in row[0]]
        ui.help_panel(commands or help_rows, title=f"Commands · /{argument.strip()}")
        return
    ui.help_panel(help_rows)


def _cmd_reload(_argument: str) -> None:
    """Thay /list: quét lại UDP discovery + làm mới Firewall/Signal/Broadcast."""
    ui.reload_now()


def _cmd_list(_argument: str) -> None:
    """Vẫn giữ /list cho quen tay (in bảng peer như cũ)."""
    with state.lock:
        current = state.current
    rows = [
        (key, info["name"], key[0], key[1], info["status"])
        for key, info in discovery.list_peers()
    ]
    ui.peers_panel(rows, current)


def _cmd_chat(argument: str) -> None:
    if not argument:
        ui.error("Cách dùng: /chat <tên|số>. Gõ /reload để xem ai đang online")
        return
    key = discovery.find_peer(argument)
    if key is None:
        key = _find_known(argument)
    if key is None:
        ui.error(f"Không có ai tên “{argument}”. Gõ /reload để xem ai đang online")
        return
    if not _online(key):
        name = storage.known_name(storage.key_for(key)) or argument
        with state.lock:
            state.multi.clear()
            state.current = key
        ui.notice(f"Đang xem lịch sử với {name} (peer đang offline)")
        ui.show_history(key)
        return
    with state.lock:
        state.multi.clear()
    chat.open_chat(key)
    with state.lock:
        opened = state.current == key
    if opened:
        storage.register(storage.key_for(key), _name_of(key))
        ui.show_history(key)


def _cmd_send(argument: str) -> None:
    if not argument:
        ui.error("Cách dùng: /send <file>")
        return
    with state.lock:
        selected = [key for key in state.multi if key in state.connections]
        current = state.current
    targets = selected or ([current] if current is not None else [])
    if not targets:
        ui.error("Chưa chọn người để chat. Gõ /chat <tên> trước")
        return
    for key in targets:
        filetransfer.send_file(key, argument)


def _cmd_leave(_argument: str) -> None:
    with state.lock:
        key = state.current
        selected = list(state.multi)
        peer = state.peers.get(key, {}).get("name") if key is not None else None
    if key is None and not selected:
        ui.notice("Bạn chưa ở trong cuộc chat nào")
        return
    # Backend báo "{peer} disconnected: [WinError 10053]" khi chính mình đóng
    # socket — UI bỏ qua thông báo đó vì đây là hành động chủ động.
    ui.suppress_disconnect(peer)
    with state.lock:
        state.multi.clear()
        state.multi_mode = False
    chat.leave_chat()


def _cmd_multi(argument: str) -> None:
    """`/multi`: bật/tắt chế độ chọn nhiều peer.

    Space chỉ tick được khi đang ở chế độ này (không còn tick nhầm khi chat).
    Chọn xong bấm Enter (hoặc gửi tin) là tự thoát chế độ.
    """
    word = argument.strip().lower()
    disable = word in ("off", "tat", "tắt", "huy", "huỷ", "clear", "xoa", "xóa")
    with state.lock:
        if state.multi_mode or disable:
            state.multi_mode = False
            state.multi.clear()
            turn_on = False
        else:
            state.multi_mode = True
            turn_on = True
    if not turn_on:
        ui.notice("Đã tắt chọn nhiều peer")
        return
    ui.enter_multi_mode()
    ui.notice("Chọn nhiều: ↑↓ chọn peer, Space tick, Enter xong, /multi huỷ (Ctrl+B để gõ lại)")


def _cmd_del(argument: str) -> None:
    """`/del [tên|số]`: xoá lịch sử của peer (mặc định: peer đang chọn/tick)."""
    argument = argument.strip()
    with state.lock:
        selected = set(state.multi)
        current = state.current
    if argument:
        key = discovery.find_peer(argument) or _find_known(argument)
        if key is None:
            ui.error(f"Không có lịch sử của “{argument}”")
            return
        targets = {key}
    elif selected:
        targets = selected
    elif current is not None:
        targets = {current}
    else:
        ui.error("Cách dùng: /del <tên|số> (hoặc mở chat rồi /del)")
        return
    removed = sum(storage.delete_peer(storage.key_for(key)) for key in targets)
    with state.lock:
        for key in targets:
            state.unread.pop(key, None)
            state.multi.discard(key)
            if state.current == key:
                state.current = None
        state.multi_mode = False
    ui.drop_history(targets)
    ui.notice(f"Đã xoá lịch sử {len(targets)} peer — {removed} tin")


def _cmd_logs(_argument: str) -> None:
    """`/logs`: về System Logs (log console: khởi động, lỗi, sự kiện mạng)."""
    with state.lock:
        state.multi.clear()
        state.current = None
    ui.show_logs()


def _cmd_status(argument: str) -> None:
    status = argument.lower()
    if status not in ("online", "away"):
        ui.error("Cách dùng: /status online|away")
        return
    with state.lock:
        state.me["status"] = status
    discovery.send_presence_now()                     # gửi ngay, không chờ 3 giây
    if status == "away":
        ui.notice("Đã đổi trạng thái: away (tạm tắt toast/bíp cho tin mới)")
    else:
        ui.notice("Đã đổi trạng thái: online")


def _cmd_history(argument: str) -> None:
    """Mở tab History: xem lại lịch sử của mọi peer (kể cả đã offline)."""
    if argument:
        key = discovery.find_peer(argument) or _find_known(argument)
        if key is None:
            ui.error(f"Không có lịch sử của “{argument}”")
            return
        with state.lock:
            state.current = key
            state.multi.clear()
        ui.open_history_pane()
        ui.show_history(key)
        return
    ui.open_history_pane()


def _cmd_setting(argument: str) -> None:
    """`/setting` / `/config`: mở tab Settings + modal cấu hình."""
    argument = argument.strip()
    if not argument:
        ui.open_settings_pane()
        return
    word, _, value = argument.partition(" ")
    word, value = word.lower(), value.strip()
    if word in ("theme", "mau", "màu"):
        if not value:
            current = settings.get("theme")
            ui.notice(f"Bảng màu hiện tại: {current}. Có: {', '.join(_theme_names())}")
            return
        if value not in _theme_names():
            ui.error(f"Không có bảng màu “{value}”. Chọn: {', '.join(_theme_names())}")
            return
        settings.set("theme", value)
        settings.save()
        ui.theme_changed()
        ui.notice(f"Đã đổi bảng màu: {value}")
        return
    if word in ("name", "ten", "tên"):
        if not value:
            ui.error("Cách dùng: /setting name <tên mới>")
            return
        if not protocol.valid_name(value):
            ui.error(f"Tên tối đa {config.NAME_MAX} ký tự và không chứa '|'")
            return
        ui.handle_action("rename", value)
        ui.open_settings_pane()
        return
    if word in ("downloads", "download", "dir"):
        if not value:
            ui.notice(f"Thư mục tải về: {settings.get('downloads_dir')}")
            return
        settings.set("downloads_dir", value)
        settings.save()
        ui.notice(f"Đã đổi thư mục tải về: {value}")
        return
    if word in ("save", "luu", "lưu"):
        settings.save()
        storage.flush()
        ui.notice(f"Đã lưu cấu hình vào {settings.CONFIG_PATH}")
        return
    if word in ("show", "xem"):
        snapshot = settings.snapshot()
        for key in settings.PERSISTED:
            ui.notice(f"  {key} = {snapshot.get(key)}")
        return
    ui.error("Cách dùng: /setting [theme|name|downloads|save|show] [giá trị]")


def _cmd_config(argument: str) -> None:
    _cmd_setting(argument)


def _cmd_downloads(argument: str) -> None:
    """`/downloads [tên_peer]`: popup quản lý file đã gửi / đã nhận."""
    argument = argument.strip()
    if not argument:
        ui.open_downloads_pane()
        return
    key = discovery.find_peer(argument) or _find_known(argument)
    name = _name_of(key) if key is not None else argument
    ui.open_downloads_pane(name)


def _cmd_quit(_argument: str) -> None:
    ui.notice("Tạm biệt…")
    state.shutdown.set()


# ---------------------------------------------------------------- Helpers ----
def _exit_multi_after_send() -> None:
    """Multi-Peer là chế độ gửi MỘT lần: gửi xong tự tắt để không dính sang chat sau."""
    with state.lock:
        if not state.multi:
            return
        names = []
        for key in state.multi:
            info = state.peers.get(key) or state.connections.get(key) or {}
            names.append(
                info.get("name")
                or storage.known_name(storage.key_for(key))
                or (f"{key[0]}:{key[1]}" if key else "?")
            )
        state.multi.clear()
        state.multi_mode = False
    ui.notice(f"Đã gửi tới {len(names)} peer ({', '.join(names)}) — tự thoát Multi-Peer")


def _online(key) -> bool:
    with state.lock:
        return key in state.peers or key in state.connections


def _name_of(key) -> str:
    with state.lock:
        info = state.peers.get(key)
        if info:
            return info.get("name", "?")
        entry = state.connections.get(key)
        if entry:
            return entry.get("name", "?")
    return storage.known_name(storage.key_for(key)) or (f"{key[0]}:{key[1]}" if key else "?")


def _theme_names() -> list:
    try:
        from . import theme
    except ImportError:
        from UI import theme  # type: ignore[no-redef]
    return list(theme.THEMES)


def _find_known(name_or_number: str):
    """Tìm peer trong lịch sử cục bộ (peer offline) theo số thứ tự hoặc tên."""
    rows = storage.all_peers()
    try:
        index = int(name_or_number) - 1
    except ValueError:
        index = -1
    if 0 <= index < len(rows):
        return rows[index][0]
    wanted = name_or_number.casefold()
    for key, record in rows:
        names = [name.casefold() for name in record.get("names") or []]
        if wanted in names:
            return key
    return None


# "/word": (usage shown in /help, description, handler). Order = /help order.
COMMANDS = {
    "/chat": ("/chat <tên|số>", "Mở chat 1-1 với peer (TCP)", _cmd_chat),
    "/reload": ("/reload", "Quét lại UDP discovery + Firewall/Signal/Broadcast", _cmd_reload),
    "/send": ("/send <file>", "Gửi file cho người đang chat (hoặc mọi người đã chọn)", _cmd_send),
    "/leave": ("/leave", "Đóng cuộc chat hiện tại, về System Logs", _cmd_leave),
    "/logs": ("/logs", "Về System Logs (log khởi động + sự kiện mạng)", _cmd_logs),
    "/multi": ("/multi", "Chọn nhiều peer để gửi chung (Space tick, Enter xong)", _cmd_multi),
    "/del": ("/del [tên|số]", "Xoá lịch sử của peer (mặc định peer đang chọn)", _cmd_del),
    "/history": ("/history [tên|số]", "Lịch sử mọi peer, kể cả đã offline", _cmd_history),
    "/downloads": ("/downloads [tên_peer]", "File đã gửi (↑) / đã nhận (↓)", _cmd_downloads),
    "/setting": ("/setting", "Mở bảng cài đặt (theme, âm báo, lưu trữ…)", _cmd_setting),
    "/config": ("/config", "Như /setting (mở cấu hình)", _cmd_config),
    "/status": ("/status online|away", "Đổi trạng thái của bạn (UDP)", _cmd_status),
    "/list": ("/list", "Bảng peer đang online (giữ để tương thích)", _cmd_list),
    "/help": ("/help", "Hiện danh sách lệnh", _cmd_help),
    "/quit": ("/quit", "Thoát chương trình", _cmd_quit),
}

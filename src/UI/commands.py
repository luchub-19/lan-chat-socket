"""
Bộ phân tích lệnh — owner: Vũ.

Mọi dòng người dùng gõ đi qua `handle_line()`. Chữ thường = tin nhắn; bắt đầu
bằng '/' = lệnh. File này chỉ phân tích cú pháp rồi gọi đúng module, không tự
đụng socket, không tự in — mọi thứ đi qua ui.*.

Thêm lệnh mới = viết một hàm `_cmd_xxx(argument)` rồi thêm một dòng vào bảng
COMMANDS ở cuối file; /help tự cập nhật theo bảng đó.
"""

try:
    from .. import chat, discovery, filetransfer, state
    from . import ui
except ImportError:
    import chat
    import discovery
    import filetransfer
    import state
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
        chat.send_message(line)
        return

    word, _, argument = line.partition(" ")
    entry = COMMANDS.get(word.lower())
    if entry is None:
        ui.warn(f"Lệnh không hợp lệ: {word.lower()}. Gõ /help để xem danh sách lệnh")
        return
    entry[2](argument.strip())


# ---------------------------------------------------------------- Commands ----
def _cmd_help(_argument: str) -> None:
    ui.help_panel([(usage, description) for usage, description, _ in COMMANDS.values()])


def _cmd_list(_argument: str) -> None:
    with state.lock:
        current = state.current
    rows = [
        (key, info["name"], key[0], key[1], info["status"])
        for key, info in discovery.list_peers()
    ]
    ui.peers_panel(rows, current)


def _cmd_chat(argument: str) -> None:
    if not argument:
        ui.error("Cách dùng: /chat <tên|số>. Gõ /list để xem ai đang online")
        return
    key = discovery.find_peer(argument)
    if key is None:
        ui.error(f"Không có ai tên “{argument}”. Gõ /list để xem ai đang online")
        return
    chat.open_chat(key)
    with state.lock:
        opened = state.current == key
    if opened:
        ui.show_history(key)


def _cmd_send(argument: str) -> None:
    if not argument:
        ui.error("Cách dùng: /send <file>")
        return
    with state.lock:
        key = state.current
    if key is None:
        ui.error("Chưa chọn người để chat. Gõ /chat <tên> trước")
        return
    filetransfer.send_file(key, argument)


def _cmd_leave(_argument: str) -> None:
    with state.lock:
        key = state.current
        peer = state.peers.get(key, {}).get("name") if key is not None else None
    if key is None:
        ui.notice("Bạn chưa ở trong cuộc chat nào")
        return
    # Backend báo "{peer} disconnected: [WinError 10053]" khi chính mình đóng
    # socket — UI bỏ qua thông báo đó vì đây là hành động chủ động.
    ui.suppress_disconnect(peer)
    chat.leave_chat()


def _cmd_status(argument: str) -> None:
    status = argument.lower()
    if status not in ("online", "away"):
        ui.error("Cách dùng: /status online|away")
        return
    with state.lock:
        state.me["status"] = status
    discovery.send_presence_now()                     # gửi ngay, không chờ 3 giây
    ui.notice(f"Đã đổi trạng thái: {status}")


def _cmd_quit(_argument: str) -> None:
    state.shutdown.set()


# "/word": (usage shown in /help, description, handler). Order = /help order.
COMMANDS = {
    "/list": ("/list", "Ai đang online (tên, IP, trạng thái)", _cmd_list),
    "/chat": ("/chat <tên|số>", "Mở chat với peer (TCP)", _cmd_chat),
    "/send": ("/send <file>", "Gửi file cho người đang chat", _cmd_send),
    "/leave": ("/leave", "Đóng cuộc chat hiện tại", _cmd_leave),
    "/status": ("/status online|away", "Đổi trạng thái của bạn (UDP)", _cmd_status),
    "/help": ("/help", "Hiện danh sách lệnh", _cmd_help),
    "/quit": ("/quit", "Thoát chương trình", _cmd_quit),
}

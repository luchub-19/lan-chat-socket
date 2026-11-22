"""
Bộ phân tích lệnh — owner: Vũ.

Mọi dòng người dùng gõ đi qua `handle_line()`. Chữ thường = tin nhắn; bắt đầu
bằng '/' = lệnh. File này chỉ phân tích cú pháp rồi gọi đúng module, không tự
đụng socket, không tự in — mọi thứ đi qua ui.*.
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

_HELP = "Type /help for the command list"


def handle_line(line: str) -> None:
    line = line.strip()
    if not line:
        return
    if not line.startswith("/"):
        chat.send_message(line)                       # chữ thường = chat
        return

    parts = line.split(maxsplit=1)
    command = parts[0].lower()
    argument = parts[1].strip() if len(parts) > 1 else ""

    if command == "/help":
        ui.help_panel()
    elif command == "/list":
        _list()
    elif command == "/chat":
        _chat(argument)
    elif command == "/send":
        _send(argument)
    elif command == "/leave":
        chat.leave_chat()
    elif command == "/status":
        _status(argument)
    elif command == "/quit":
        state.shutdown.set()
    else:
        ui.warn(f"Unknown command: {command}. {_HELP}")


def _list() -> None:
    items = discovery.list_peers()
    with state.lock:
        current = state.current
    rows = [(key, info["name"], key[0], key[1], info["status"]) for key, info in items]
    ui.peers_panel(rows, current)


def _chat(argument: str) -> None:
    if not argument:
        ui.error("Usage: /chat <name|number>. Type /list to see who is online")
        return
    key = discovery.find_peer(argument)
    if key is None:
        ui.error(f"No such user: {argument}. Type /list")
        return
    chat.open_chat(key)


def _send(argument: str) -> None:
    if not argument:
        ui.error("Usage: /send <file>")
        return
    with state.lock:
        key = state.current
    if key is None:
        ui.error("You are not in a chat. Use /chat <name> first")
        return
    filetransfer.send_file(key, argument)


def _status(argument: str) -> None:
    status = argument.lower()
    if status not in ("online", "away"):
        ui.error("Usage: /status online|away")
        return
    with state.lock:
        state.me["status"] = status
    discovery.send_presence_now()                     # gửi ngay, không chờ 3 giây
    ui.notice(f"Your status is now {status}")

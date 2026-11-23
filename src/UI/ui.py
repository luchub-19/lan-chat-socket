"""
Giao diện terminal — owner: Vũ.

Nguyên tắc:
1. MỌI thread in ra màn hình qua `show()`; không ai gọi `print()` trực tiếp.
   `show()` có lock riêng nên hai thread không chen chữ vào nhau.
2. `lanchat.py` bọc vòng lặp nhập trong `patch_stdout()` của prompt_toolkit:
   khi thread khác in, prompt_toolkit tự xóa dòng đang gõ, in tin lên trên rồi
   vẽ lại prompt + phần đã gõ. Nhờ vậy gõ phím không bị vỡ.
3. Không màu khi stdout bị pipe/redirect (log test sạch, không lẫn mã ANSI).

Bảng màu lấy từ design system ui-ux-pro-max (OLED dark, accent green) và được
quy đổi sang 256-color cho terminal — xem docs/khung-ung-dung.md mục 6.

File này chỉ HIỂN THỊ: nó đọc `state` nhưng không bao giờ sửa `state` ngoài
việc dọn tin chưa đọc trong show_history().
"""

import re
import shutil
import sys
import threading
import time
from typing import NamedTuple

from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.styles import Style

try:
    from .. import state
except ImportError:
    import state

# ------------------------------------------------------- Design tokens ----
# prompt_toolkit styles (prompt + bottom toolbar).
STYLE = Style.from_dict(
    {
        "prompt": "bold #22c55e",       # accent
        "hint": "#64748b",              # muted dim
        "toolbar": "bg:#1b2336 #94a3b8",
        "toolbar-accent": "bg:#1b2336 #22c55e",
        "toolbar-warn": "bg:#1b2336 #f59e0b",
    }
)

# Raw ANSI colours for lines printed by show(); unused when not a terminal.
_COLOR = sys.stdout.isatty()
_UNICODE = "utf" in (getattr(sys.stdout, "encoding", "") or "").lower()
_RESET = "\033[0m"
_C = {
    "accent": "\033[38;5;41m",     # #22C55E
    "error": "\033[38;5;203m",     # #EF4444
    "notice": "\033[38;5;117m",    # #38BDF8 (info token, mở rộng của palette)
    "muted": "\033[38;5;109m",     # #94A3B8
    "warn": "\033[38;5;214m",      # #F59E0B
    "dim": "\033[38;5;240m",       # #475569
}
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

# Lock của riêng phần in. KHÔNG dùng chung với state.lock để tránh treo chéo:
# nếu một thread vừa giữ state.lock vừa chờ in, thread khác in xong chờ
# state.lock sẽ deadlock.
_ui_lock = threading.Lock()

# File name -> last progress step (0..10) printed, so each 10% prints once.
_progress_last = {}


def _paint(text: str, key: str = "") -> str:
    if not _COLOR or not key:
        return text
    code = _C.get(key, "")
    return f"{code}{text}{_RESET}" if code else text


def show(text: str = "", key: str = "") -> None:
    """In một dòng — hàm duy nhất mà mọi thread được phép dùng."""
    with _ui_lock:
        print(_paint(text, key), flush=True)


# ------------------------------------------------------------ Thông báo ----
def notice(text: str) -> None:
    """Dòng hệ thống: online/offline, đã kết nối, tin mới..."""
    show(f"[*] {text}", "notice")


def warn(text: str) -> None:
    """Cảnh báo không chặn chương trình."""
    show(f"[!] {text}", "warn")


def error(text: str) -> None:
    """Lỗi người dùng thấy được — chương trình vẫn chạy tiếp."""
    show(f"[!] {text}", "error")


# ------------------------------------------------------------- Hội thoại ----
def chat_line(name: str, text: str, mine: bool = False) -> None:
    """Một dòng chat: HH:MM [Tên] nội dung. Của mình = xanh, của người khác = cyan."""
    stamp = _paint(time.strftime("%H:%M"), "dim")
    label = _paint(f"[{name}]", "accent" if mine else "notice")
    show(f"{stamp} {label} {text}")


def show_history(key) -> None:
    """Print (once) the messages that arrived while this chat was not open."""
    with state.lock:
        lines = state.history.pop(key, [])
        state.unread.pop(key, None)
    if not lines:
        return
    show(_paint(f"── {len(lines)} tin nhắn chưa đọc ──", "dim"))
    for line in lines:
        show(line)
    show(_paint("──", "dim"))


# ---------------------------------------------------------------- Khung ----
def _width() -> int:
    """Panel width follows the terminal (clamped), so narrow windows don't wrap."""
    cols = shutil.get_terminal_size((80, 24)).columns
    return max(44, min(cols - 2, 78))


def _visible_len(text: str) -> int:
    """Độ dài khi hiển thị (bỏ mã màu ANSI) để canh khung cho đúng."""
    return len(_ANSI_RE.sub("", text))


def _clip(text: str, width: int) -> str:
    """Cắt bớt nếu dài hơn width; cắt thì bỏ màu để khỏi lẫn mã ANSI."""
    if _visible_len(text) <= width:
        return text
    plain = _ANSI_RE.sub("", text)
    return plain[: width - 1] + ("…" if _UNICODE else "~")


def _panel(title: str, lines: list[str]) -> None:
    """In khung có tiêu đề: tiêu đề gắn vào đường viền trên."""
    width = _width()
    if _UNICODE:
        head = "╭─ " + title + " " + "─" * max(0, width - len(title) - 3) + "╮"
        bottom = "╰" + "─" * width + "╯"
        bar = "│"
    else:
        head = "+- " + title + " " + "-" * max(0, width - len(title) - 3) + "+"
        bottom = "+" + "-" * width + "+"
        bar = "|"
    show(_paint(head, "dim"))
    for line in lines:
        line = _clip(line, width - 1)
        pad = " " * max(0, width - 1 - _visible_len(line))
        show(f"{_paint(bar, 'dim')} {line}{pad}{_paint(bar, 'dim')}")
    show(_paint(bottom, "dim"))


# --------------------------------------------------------------- Banner ----
def banner(me: dict) -> None:
    """Màn hình chào: tên, cổng, cách dùng nhanh."""
    lines = [
        _paint("TCP chat + file · UDP discovery · không server trung tâm", "muted"),
        f"{_paint(me['name'], 'accent')} {_paint('·', 'dim')} "
        f"TCP :{me['port']} {_paint('·', 'dim')} "
        f"UDP :{me['udp_port']}",
        "",
        f"{_paint('/help', 'accent')} xem lệnh {_paint('·', 'dim')} "
        f"{_paint('/list', 'accent')} xem ai online {_paint('·', 'dim')} "
        f"Ctrl+C để thoát",
    ]
    _panel("LAN CHAT · peer-to-peer", lines)


def goodbye(me: dict) -> None:
    _panel("BYE", [f"{_paint(me['name'], 'accent')} đã thoát. Hẹn gặp lại!"])


# ------------------------------------------------------------ Danh sách ----
def peers_panel(rows: list[tuple], current_key) -> None:
    """rows: [(key, name, ip, port, status), ...] đã sắp thứ tự."""
    with state.lock:
        unread = dict(state.unread)
    lines = []
    if not rows:
        lines.append(_paint("Chưa thấy ai online. Chờ 3 giây hoặc kiểm tra Wi-Fi/Firewall.", "muted"))
    for index, (key, name, ip, port, status) in enumerate(rows, start=1):
        mark = _paint("▸" if _UNICODE else ">", "accent") if key == current_key else " "
        status_key = "accent" if status == "online" else "warn"
        addr = f"{ip}:{port}"
        pad = " " * max(0, 21 - len(addr))
        count = unread.get(key, 0)
        badge = _paint(f"  ({count} mới)", "warn") if count else ""
        lines.append(
            f"{mark} {index:>2}. {name[:14]:<14} {addr}{pad} "
            f"{_paint(status, status_key)}{badge}"
        )
    _panel(f"Online ({len(rows)})", lines)
    if current_key is not None:
        show(f"  {_paint('▸', 'accent')} đang chat với peer đánh dấu ▸", "muted")


def help_panel(rows: list[tuple[str, str]]) -> None:
    """rows: [(usage, description), ...] — supplied by commands.py (its single table)."""
    lines = []
    for usage, description in rows:
        gap = " " * max(2, 22 - len(usage))
        lines.append(f"  {_paint(usage, 'accent')}{gap}{description}")
    lines.append("")
    lines.append(_paint("Gõ chữ thường (không có /) để gửi tin cho người đang chat.", "muted"))
    _panel("Commands", lines)


# -------------------------------------------------------------- Tiến độ ----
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


def progress(name: str, done: int, total: int) -> None:
    """In % tiến độ, mỗi 10% một lần (theo đặc tả) để màn hình không bị loạn."""
    total = max(total, 1)
    finished = done >= total
    step = min(10, done * 10 // total)
    if _progress_last.get(name) == step and not finished:
        return
    _progress_last[name] = step
    filled = step * 2                                  # 20 ô cho 10 mức
    bar = "#" * filled + "-" * (20 - filled)
    line = f"[*] {name}  [{bar}] {step * 10:3d}%  {human_size(done)}/{human_size(total)}"
    if finished:
        line += "  " + _paint("Done.", "accent")
        _progress_last.pop(name, None)                 # allow the same name again
    show(line)


# ------------------------------------------------------- Vòng lặp nhập ----
class _Snapshot(NamedTuple):
    name: str
    status: str
    online: int                 # distinct peers (not distinct IPs)
    chat_with: str | None       # display name of the open chat, if any


def _snapshot() -> _Snapshot:
    """One consistent read of everything the prompt and toolbar show."""
    with state.lock:
        current = state.current
        online = len({state.peer_identity(k, i) for k, i in state.peers.items()})
        chat_with = None
        if current is not None:
            chat_with = state.peers.get(current, {}).get("name") or state.connections.get(
                current, {}
            ).get("name")
        return _Snapshot(state.me["name"], state.me["status"], online, chat_with)


def _prompt_message():
    chat_with = _snapshot().chat_with
    if chat_with:
        return FormattedText([("class:prompt", f"[{chat_with}] "), ("class:hint", "> ")])
    return FormattedText([("class:hint", "> ")])


def _toolbar():
    snap = _snapshot()
    status_style = "class:toolbar-accent" if snap.status == "online" else "class:toolbar-warn"
    chat_part = f"chat: {snap.chat_with}" if snap.chat_with else "chat: —"
    return FormattedText(
        [
            ("class:toolbar", f" {snap.name} "),
            (status_style, f" {snap.status} "),
            ("class:toolbar", f" online: {snap.online}  {chat_part}  /help "),
        ]
    )


def run_prompt(on_line) -> None:
    """Vòng lặp nhập. `on_line(text)` xử lý từng dòng (commands.handle_line)."""
    if not sys.stdin.isatty():
        # Chế độ ống/không tương tác (test tự động, CI): đọc stdin thường.
        for raw in sys.stdin:
            on_line(raw.rstrip("\n"))
            if state.shutdown.is_set():
                return
        return

    session = PromptSession(style=STYLE, bottom_toolbar=_toolbar)
    while not state.shutdown.is_set():
        try:
            line = session.prompt(_prompt_message)
        except (EOFError, KeyboardInterrupt):
            return
        on_line(line)

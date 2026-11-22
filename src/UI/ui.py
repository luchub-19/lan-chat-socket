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
"""

import re
import sys
import threading

from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.styles import Style

try:
    from .. import config, state
except ImportError:
    import config
    import state

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

# ------------------------------------------------------- Design tokens ----
STYLE = Style.from_dict(
    {
        "prompt": "bold #22c55e",       # accent
        "hint": "#64748b",              # muted dim
        "toolbar": "bg:#1b2336 #94a3b8",
        "toolbar-accent": "bg:#1b2336 #22c55e",
        "toolbar-warn": "bg:#1b2336 #f59e0b",
    }
)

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
    "bold": "\033[1m",
}

# Lock của riêng phần in. KHÔNG dùng chung với state.lock để tránh treo chéo:
# nếu một thread vừa giữ state.lock vừa chờ in, thread khác in xong chờ
# state.lock sẽ deadlock.
_ui_lock = threading.Lock()

_panel_width = 62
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
    """Một dòng chat: [Tên] nội dung. Của mình = xanh, của người khác = cyan."""
    label = _paint(f"[{name}]", "accent" if mine else "notice")
    show(f"{label} {text}")


# ---------------------------------------------------------------- Khung ----
def _edge(left: str, fill: str, right: str) -> str:
    if _UNICODE:
        return left + fill * _panel_width + right
    return "+" + fill * _panel_width + "+"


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
    if _UNICODE:
        head = "╭─ " + title + " " + "─" * max(0, _panel_width - len(title) - 3) + "╮"
        bottom = "╰" + "─" * _panel_width + "╯"
        bar = "│"
    else:
        head = "+- " + title + " " + "-" * max(0, _panel_width - len(title) - 3) + "+"
        bottom = "+" + "-" * _panel_width + "+"
        bar = "|"
    show(_paint(head, "dim"))
    for line in lines:
        line = _clip(line, _panel_width - 1)
        pad = " " * max(0, _panel_width - 1 - _visible_len(line))
        show(f"{_paint(bar, 'dim')} {line}{pad}{_paint(bar, 'dim')}")
    show(_paint(bottom, "dim"))


# --------------------------------------------------------------- Banner ----
def banner(me: dict) -> None:
    """Màn hình chào: tên, cổng, cách dùng nhanh."""
    title = "LAN CHAT · peer-to-peer"
    lines = [
        _paint("TCP chat + file · UDP discovery · không server trung tâm", "muted"),
        f"{_paint(me['name'], 'accent')} {_paint('·', 'dim')} "
        f"TCP :{me['port']} {_paint('·', 'dim')} "
        f"UDP :{me['udp_port']} {_paint('·', 'dim')} "
        f"broadcast {me['bcast']}",
        "",
        f"{_paint('/help', 'accent')} xem lệnh {_paint('·', 'dim')} "
        f"{_paint('/list', 'accent')} xem ai online {_paint('·', 'dim')} "
        f"Ctrl+C để thoát",
    ]
    _panel(title, lines)


def goodbye(me: dict) -> None:
    _panel("BYE", [f"{_paint(me['name'], 'accent')} đã thoát. Hẹn gặp lại!"])


# ------------------------------------------------------------ Danh sách ----
def peers_panel(rows: list[tuple], current_key) -> None:
    """rows: [(key, name, ip, port, status), ...] đã sắp thứ tự."""
    lines = []
    if not rows:
        lines.append(_paint("Chưa thấy ai online. Chờ 3 giây hoặc kiểm tra Wi-Fi/Firewall.", "muted"))
    for index, (key, name, ip, port, status) in enumerate(rows, start=1):
        mark = _paint("▸" if _UNICODE else ">", "accent") if key == current_key else " "
        status_key = "accent" if status == "online" else "warn"
        addr = f"{ip}:{port}"
        pad = " " * max(0, 21 - len(addr))
        lines.append(
            f"{mark} {index:>2}. {name[:14]:<14} {addr}{pad} {_paint(status, status_key)}"
        )
    _panel(f"Online ({len(rows)})", lines)
    if current_key is not None:
        show(f"  {_paint('▸', 'accent')} đang chat với peer đánh dấu ▸", "muted")


def help_panel() -> None:
    commands = [
        ("/list", "Ai đang online (tên, IP, trạng thái)"),
        ("/chat <tên|số>", "Mở chat với peer (TCP)"),
        ("/send <file>", "Gửi file cho người đang chat"),
        ("/leave", "Đóng cuộc chat hiện tại"),
        ("/status online|away", "Đổi trạng thái của bạn (UDP)"),
        ("/help", "Hiện danh sách này"),
        ("/quit", "Thoát chương trình"),
    ]
    lines = []
    for cmd, desc in commands:
        gap = " " * max(2, 22 - len(cmd))
        lines.append(f"  {_paint(cmd, 'accent')}{gap}{desc}")
    lines.append("")
    lines.append(_paint("Gõ chữ thường (không có /) để gửi tin cho người đang chat.", "muted"))
    _panel("Commands", lines)


# -------------------------------------------------------------- Tiến độ ----
def human_size(nbytes: int) -> str:
    """1 048 576 -> '1.0 MB' cho dòng tiến độ."""
    for unit in ("B", "KB", "MB", "GB"):
        if nbytes < 1024 or unit == "GB":
            return f"{nbytes:.1f} {unit}" if unit != "B" else f"{nbytes} B"
        nbytes /= 1024.0
    return f"{nbytes:.1f} GG"


def progress(name: str, done: int, total: int) -> None:
    """In % tiến độ, mỗi 10% một lần (theo đặc tả) để màn hình không bị loạn."""
    total = max(total, 1)
    step = min(10, int(done * 10 // total))
    if _progress_last.get(name) == step and done < total:
        return
    _progress_last[name] = step
    filled = step * 2                                  # 20 ô cho 10 mức
    bar = "#" * filled + "-" * (20 - filled)
    line = f"[*] {name}  [{bar}] {step * 10:3d}%  {human_size(done)}/{human_size(total)}"
    if done >= total:
        line += "  " + _paint("Done.", "accent")
    show(line)


def progress_reset(name: str) -> None:
    _progress_last.pop(name, None)


# ------------------------------------------------------- Vòng lặp nhập ----
def _status_snapshot() -> tuple:
    with state.lock:
        cur = state.current
        count = len(state.peers)
        name = state.me["name"]
        status = state.me["status"]
        peer_name = None
        if cur is not None:
            peer_name = state.peers.get(cur, {}).get("name") or state.connections.get(
                cur, {}
            ).get("name")
    return name, status, count, peer_name


def _prompt_message():
    name, status, _, peer_name = _status_snapshot()
    if peer_name:
        return FormattedText([("class:prompt", f"[{peer_name}] "), ("class:hint", "> ")])
    return FormattedText([("class:hint", "> ")])


def _toolbar():
    name, status, count, peer_name = _status_snapshot()
    status_style = "class:toolbar-accent" if status == "online" else "class:toolbar-warn"
    chat_part = f"chat: {peer_name}" if peer_name else "chat: —"
    return FormattedText(
        [
            ("class:toolbar", f" {name} "),
            (status_style, f" {status} "),
            ("class:toolbar", f" online: {count}  {chat_part}  /help "),
        ]
    )


def run_prompt(on_line) -> None:
    """Vòng lặp nhập. `on_line(text)` xử lý từng dòng (commands.handle_line)."""
    if not sys.stdin.isatty():
        # Chế độ ống/không tương tác (test tự động, CI): dùng input() thường.
        for raw in sys.stdin:
            on_line(raw.rstrip("\n"))
            if state.shutdown.is_set():
                return
        return

    session = PromptSession(style=STYLE, bottom_toolbar=_toolbar)
    while not state.shutdown.is_set():
        try:
            line = session.prompt(_prompt_message, style=STYLE)
        except (EOFError, KeyboardInterrupt):
            return
        on_line(line)

"""
Smoke test cho TUI mới — chạy không cần terminal thật:

    python tests/smoke_tui.py

Tạo 2 peer giả trong `state`, đẩy vài tin nhắn qua lớp `ui`, rồi bơm chuỗi
phím (↑↓, Space, Enter, F2, F3, Ctrl+J, …) vào prompt_toolkit bằng
`create_pipe_input()` + `DummyOutput()`. Mục đích: bắt lỗi runtime của layout,
key binding và modal — không kiểm pixel.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

# Dùng thư mục dữ liệu tạm để không đụng .chat_data thật của máy đang test.
_TMP = tempfile.mkdtemp(prefix="lanchat-smoke-")
os.chdir(_TMP)

from prompt_toolkit.data_structures import Size  # noqa: E402
from prompt_toolkit.input import create_pipe_input  # noqa: E402
from prompt_toolkit.output import DummyOutput  # noqa: E402

import settings  # noqa: E402
import state  # noqa: E402
import storage  # noqa: E402
from UI import commands, theme, ui, view  # noqa: E402

FAILURES = []

ROWS, COLS = 32, 112       # kích thước màn hình giả để soát bố cục

# --------------------------------------------------------------------------
# VT emulator tối giản nhưng ĐÚNG luật "chờ wrap ở cột cuối".
#
# Vì sao không dùng pyte: prompt_toolkit vẽ ký tự ở cột cuối rồi mới xuống
# dòng; pyte (và mọi harness split theo "\r\n") wrap ngay, nên viền khung
# trông như bị lệch dù thực tế đúng. Emulator dưới đây giữ cờ `wrap_pending`
# giống terminal thật, nên soát được từng ô ký tự.
# --------------------------------------------------------------------------
class VT:
    def __init__(self, rows: int, cols: int) -> None:
        self.rows, self.cols = rows, cols
        self.grid = [[" "] * cols for _ in range(rows)]
        self.row = self.col = 0
        self.wrap_pending = False

    def feed(self, text: str) -> None:
        import re

        index = 0
        while index < len(text):
            char = text[index]
            if char == "\x1b":
                match = re.match(r"\x1b\[([0-9;?]*)([A-Za-z])", text[index:])
                if not match:
                    return
                self._csi(match.group(1), match.group(2))
                index += match.end()
                continue
            if char == "\r":
                self.col = 0
                self.wrap_pending = False
            elif char == "\n":
                self.wrap_pending = False
                self.row = min(self.rows - 1, self.row + 1)
            elif char == "\b":
                self.col = max(0, self.col - 1)
                self.wrap_pending = False
            elif char >= " ":
                if self.wrap_pending:
                    self.wrap_pending = False
                    self.col = 0
                    self.row = min(self.rows - 1, self.row + 1)
                self.grid[self.row][self.col] = char
                if self.col == self.cols - 1:
                    self.wrap_pending = True
                else:
                    self.col += 1
            index += 1

    def _csi(self, params: str, command: str) -> None:
        nums = [int(part) for part in params.split(";") if part.isdigit()] if params else []
        self.wrap_pending = False
        if command in "Hf":
            self.row = (nums[0] - 1) if nums else 0
            self.col = (nums[1] - 1) if len(nums) > 1 else 0
        elif command == "A":
            self.row = max(0, self.row - (nums[0] if nums else 1))
        elif command == "B":
            self.row = min(self.rows - 1, self.row + (nums[0] if nums else 1))
        elif command == "C":
            self.col = min(self.cols - 1, self.col + (nums[0] if nums else 1))
        elif command == "D":
            self.col = max(0, self.col - (nums[0] if nums else 1))
        elif command == "G":
            self.col = (nums[0] if nums else 1) - 1
        elif command == "J":
            if not nums or nums[0] == 2:
                self.grid = [[" "] * self.cols for _ in range(self.rows)]
        elif command == "K":
            for column in range(self.col, self.cols):
                self.grid[self.row][column] = " "

    def text(self) -> str:
        return "\n".join("".join(row).rstrip() for row in self.grid)


class ScreenOutput(DummyOutput):
    """Output giả ghi vào VT ở kích thước thật (DummyOutput luôn báo 80x40)."""

    def __init__(self, rows: int = ROWS, cols: int = COLS) -> None:
        self.screen = VT(rows, cols)

    def get_size(self) -> Size:
        return Size(rows=self.screen.rows, columns=self.screen.cols)

    def write(self, data: str) -> None:
        self.screen.feed(data)

    def write_raw(self, data: str) -> None:
        self.screen.feed(data)

    def flush(self) -> None:
        pass


def render(app, delay: float = 0.45) -> str:
    """Vẽ app một lần rồi trả về toàn bộ màn hình dạng text.

    Mỗi lần gọi phải là một `TuiApp` MỚI (một `Application` mới): renderer của
    prompt_toolkit chỉ đảm bảo vẽ đủ khung hình ở lần chạy đầu tiên. Bộ đếm
    thời gian chạy ở thread riêng vì sleep trong `pre_run` sẽ chặn event loop.
    """
    from prompt_toolkit.input import create_pipe_input as _pipe

    output = ScreenOutput()
    with _pipe() as fake_input:
        application = app.create_application(input=fake_input, output=output)
        app._app = application
        application.layout.focus(app.input)
        threading.Thread(
            target=lambda: (time.sleep(delay), application.exit()), daemon=True
        ).start()
        try:
            application.run(set_exception_handler=False)
        finally:
            app._app = None
    return output.screen.text()


def check(label: str, condition: bool, detail: str = "") -> None:
    print(("  ok   " if condition else "  FAIL ") + label + (f"  ({detail})" if detail else ""))
    if not condition:
        FAILURES.append(label)


def setup_state() -> None:
    settings.load()
    with state.lock:
        state.me.update(name="Vũ", port=5000, udp_port=9999, status="online")
        state.peers.update(
            {
                ("10.0.0.5", 5000): {"name": "Tuấn", "status": "online", "last_seen": time.time()},
                ("10.0.0.9", 5000): {"name": "Khánh", "status": "away", "last_seen": time.time()},
                ("10.0.0.12", 5001): {"name": "Đức", "status": "online", "last_seen": time.time()},
            }
        )


def fake_peers() -> None:
    """Giả lập `chat.open_chat` đã mở kết nối TCP cho Tuấn + Khánh."""
    with state.lock:
        for key in (("10.0.0.5", 5000), ("10.0.0.9", 5000)):
            state.connections[key] = {"sock": None, "name": state.peers[key]["name"]}


def drive(app, steps, delay: float = 0.12) -> None:
    """Chạy app, bơm từng bước phím rồi thoát."""
    with create_pipe_input() as fake_input:
        application = app.create_application(input=fake_input, output=DummyOutput())
        app._app = application
        application.layout.focus(app.input)

        def feed() -> None:
            try:
                time.sleep(delay)
                for chunk in steps:
                    fake_input.send_text(chunk)
                    time.sleep(delay)
                time.sleep(delay)
            finally:
                application.exit()

        # Thread riêng: `pre_run` chạy trong event loop, sleep ở đó sẽ chặn
        # việc xử lý phím (probe nhỏ đã xác nhận điều này).
        feeder = threading.Thread(target=feed, daemon=True)
        try:
            application.run(pre_run=feeder.start, set_exception_handler=False)
        finally:
            app._app = None


def main() -> int:
    setup_state()
    commands.handle_line("/help")                 # sinh modal help (state nội bộ)
    with state.lock:
        state.current = ("10.0.0.5", 5000)

    def on_line(line: str) -> None:
        commands.handle_line(line)

    from UI.tui import SidebarControl, TuiApp

    app = TuiApp(on_line, sync_state=ui._sync_chat_histories, on_action=ui.handle_action)

    app.model.add_chat(
        ("10.0.0.5", 5000),
        ui._tui_mod.Entry("msg", "21:02", text="alo ông", name="Tuấn", mine=False),
    )
    app.model.add_chat(
        ("10.0.0.5", 5000),
        ui._tui_mod.Entry("msg", "21:02", text="ừ, thấy rồi", name="Vũ", mine=True),
    )
    app.model.add_log(ui._tui_mod.Entry("notice", "21:00", text="Tuấn đã online"))
    app.model.add_progress("report.pdf", 40, 100, peer_name="Tuấn", direction="in")

    steps = [
        "\x02",              # Ctrl+B -> nav mode (chỉ Ctrl+B bật/tắt)
        "\x1b[B",            # ↓ chuyển cursor peer
        "\x1b[B",            # ↓ (peer thứ 3)
        "\x1b[A",            # ↑ về peer thứ 2
        "\x1bOP",            # F1 -> Chat
        "\x1bOR",            # F2/F3 -> đổi tab
        "\x1b[B",            # ↓ trong history/settings
        "\x1bOS",            # F3/F4 -> đổi tab
        "\x1b[B\x1b[B\r",    # ↓↓ + Enter đổi một mục Settings
        "\x1b",              # Esc trong Settings -> lưu + về Chat
        "\x10",              # Ctrl+P -> Settings
        "\x1bOP",            # F1 -> Chat
        "\x0a",              # Ctrl+J -> /downloads
        "\t",                # Tab đổi bộ lọc (đang ở nav mode)
        "\x1b",              # Esc trong Downloads -> về Chat
        "\x1b[6~",           # PageDown
        "\x1b[5~",           # PageUp
        "\x02",              # Ctrl+B -> tắt nav mode để gõ chữ
        "/help\r",           # gõ lệnh trong ô nhập
        "\x1b[B",            # phím bất kỳ đóng help
        "\x03",              # Ctrl+C thoát
    ]
    drive(app, steps)
    check("TUI sống sót qua chuỗi phím", True)
    check("không crash khi render", app._app is None)

    # ---- kiểm tra hiệu ứng -----------------------------------------------
    with state.lock:
        multi_end = set(state.multi)
    check("Ctrl+C / Enter không để lại modal", app.modal == "", app.modal)
    check("Enter mở chat 1-1 -> bỏ chọn Multi-Peer", multi_end == set(), str(multi_end))
    print(f"  info  current = {state.current}")

    totals = storage.totals()
    print(f"  info  storage totals = {totals}")

    # ---- chạy các lệnh mới ở chế độ plain (stdout bị pipe) ----------------
    os.environ.setdefault("LANCHAT_SMOKE", "1")
    commands.handle_line("/setting")
    commands.handle_line("/setting theme dracula")
    check("theme Dracula đã lưu", settings.get("theme") == "dracula", settings.get("theme"))
    commands.handle_line("/setting theme dark-green")
    commands.handle_line("/history")
    commands.handle_line("/downloads")
    commands.handle_line("/reload")
    commands.handle_line("/status away")
    check("status away", state.me["status"] == "away")
    commands.handle_line("/status online")
    commands.handle_line("/help")

    storage.flush()
    check("history.json được tạo", settings.HISTORY_PATH.exists(), str(settings.HISTORY_PATH))
    check("config.json được tạo", settings.CONFIG_PATH.exists(), str(settings.CONFIG_PATH))

    # ---- soát bố cục vẽ ra (VT emulator ở 32x112) -------------------------
    # Mỗi màn hình là một TuiApp mới: prompt_toolkit chỉ vẽ đủ khung ở lần run
    # đầu tiên của một Application, nên không tái sử dụng app giữa các lần render.
    # Chuỗi phím ở trên kết thúc bằng Ctrl+C -> đặt cờ shutdown, phải tắt lại.
    state.shutdown.clear()
    with state.lock:
        state.current = ("10.0.0.5", 5000)
        for peer_key, peer_name in ((("10.0.0.5", 5000), "Tuấn"), (("10.0.0.9", 5000), "Khánh")):
            state.connections.setdefault(peer_key, {"sock": None, "name": peer_name})

    def fresh_app(populate: bool = False, tab: str = "chat") -> "TuiApp":
        created = TuiApp(on_line, sync_state=ui._sync_chat_histories, on_action=ui.handle_action)
        ui._app = created
        ui._tui_enabled = True
        if populate:
            created.model.add_chat(
                ("10.0.0.5", 5000),
                ui._tui_mod.Entry("msg", "21:02", text="alo ông", name="Tuấn", mine=False),
            )
            created.model.add_chat(
                ("10.0.0.5", 5000),
                ui._tui_mod.Entry("msg", "21:03", text="ừ, thấy rồi", name="Vũ", mine=True),
            )
            created.model.add_progress("report.pdf", 40, 100, peer_name="Tuấn", direction="in")
        if tab != "chat":
            created.set_tab(tab)
        return created

    chat_screen = render(fresh_app(populate=True))
    check("khung chat vẽ đủ 4 góc", all(corner in chat_screen for corner in "┌┐└┘"))
    check("không có lỗi 'Window too small'", "too small" not in chat_screen.lower())
    check("title khung phải đúng peer", "Chat với Tuấn" in chat_screen)
    check("header có 3 tab", all(t in chat_screen for t in ("1. Chat", "2. History", "Settings")))
    check(
        "thanh trạng thái có TCP/UDP/Firewall/Signal/Broadcast",
        all(t in chat_screen for t in ("TCP :5000", "UDP :9999", "Firewall", "Signal", "Broadcast")),
    )
    check("header KHÔNG còn gợi ý lệnh", "/chat <tên|số>" not in chat_screen)
    check("sidebar có ô tick [ ]", "[ ]" in chat_screen)
    # Ô tick chỉ hiện ở dòng đang chọn/hover/đã tick -> bớt ngoặc thừa mọi peer.
    check("chỉ peer đang chọn mới hiện ô tick", chat_screen.count("[ ]") == 1,
          str(chat_screen.count("[ ]")))
    check("bong bóng chat có nhãn giờ", "Tuấn · 21:02" in chat_screen)
    check("thanh file ghim ở đáy khung chat", "report.pdf" in chat_screen and "40%" in chat_screen,
          repr(chat_screen[-200:]))
    check("ô nhập có prompt [Tuấn]", "[Tuấn] >" in chat_screen)
    check("sidebar có dòng xem trước tin", "Bạn: ừ, thấy rồi" in chat_screen)
    sidebar_blocks = view.sidebar_blocks(fresh_app().sidebar_rows, show_preview=True)
    check("sidebar luôn 3 dòng/peer (không nhảy layout)",
          bool(sidebar_blocks) and all(len(block) == 3 for _row, block in sidebar_blocks),
          str([len(block) for _row, block in sidebar_blocks]))

    # Gợi ý lệnh khi bắt đầu gõ "/"
    suggest_app = fresh_app()
    suggest_app.input.text = "/mu"
    suggest_screen = render(suggest_app)
    check("gợi ý lệnh khi gõ '/'", "/multi" in suggest_screen and "Chọn nhiều" in suggest_screen)
    check("không gợi ý khi chưa gõ '/'", "↳" not in render(fresh_app()))
    check("không lặp 'Chưa có tin nhắn' mỗi peer", "Chưa có tin nhắn" not in chat_screen)

    # Thanh truyền file ẩn khi không có file -> trả lại 1 dòng cho khung chat.
    empty_bar_screen = render(fresh_app())
    check("ẩn thanh truyền file khi rỗng", "chưa có file nào" not in empty_bar_screen)

    # Chữ phụ (dim: giờ, địa chỉ, gợi ý, tab không chọn) phải đạt 4.5:1.
    def _lum(color: str) -> float:
        def channel(value: int) -> float:
            value = value / 255
            return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
        text = color.lstrip("#")
        red, green, blue = (int(text[i:i + 2], 16) for i in (0, 2, 4))
        return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)

    def _contrast(color: str) -> float:
        hi, lo = sorted((_lum(color), _lum("#0f172a")), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    worst = min(_contrast(palette["dim"]) for palette in theme.THEMES.values())
    check("theme: chữ phụ (dim) đạt tương phản >= 4.5:1", worst >= 4.5,
          f"{worst:.2f}:1")

    # Multi-Peer: tick 2 peer -> prompt gộp + tiêu đề gộp
    with state.lock:
        state.multi.update({("10.0.0.5", 5000), ("10.0.0.9", 5000)})
    multi_screen = render(fresh_app(populate=True))
    check("Multi-Peer: prompt gộp tên", "[Tuấn],[Khánh] >" in multi_screen)
    check("Multi-Peer: tiêu đề có 2 tên", "Multi-Peer" in multi_screen and "Khánh" in multi_screen)
    with state.lock:
        state.multi.clear()

    # Chưa chọn ai -> System Logs
    with state.lock:
        state.current = None
    logs_screen = render(fresh_app())
    check("chưa chọn ai -> title System Logs", "System Logs" in logs_screen)
    check("System Logs có gợi ý /chat", "Chưa chọn ai" in logs_screen)
    check("System Logs: không vẽ bong bóng", "Tuấn · 21:02" not in logs_screen)

    # Settings modal
    settings_screen = render(fresh_app(tab="settings"))
    check("Settings pane vẽ ra", "Settings —" in settings_screen)
    check("không còn bánh răng ⚙", "⚙" not in settings_screen)
    check("Settings: không lỗi 'Window too small'", "too small" not in settings_screen.lower())
    check(
        "Settings: có đủ 4 nhóm mục",
        all(t in settings_screen for t in ("Hiển thị", "Thông báo", "Lưu trữ", "Phím tắt")),
    )
    check("Settings: giá trị dài không bị cắt", "Dark Green (mặc định)" in settings_screen)
    # Settings chia trang (← / →): phím tắt nằm ở trang cuối "Phím tắt & Broadcast".
    keys_app = fresh_app(tab="settings")
    keys_app.settings_page = len(keys_app.settings_pages()) - 1
    keys_screen = render(keys_app)
    check("Settings: hiện phím tắt", "c-j" in keys_screen and "c-p" in keys_screen)

    # History tab
    history_screen = render(fresh_app(tab="history"))
    check("History tab vẽ ra", "trong lịch sử" in history_screen)
    check("History tab có peer", any(n in history_screen for n in ("Tuấn", "Khánh", "Đức")))

    # /help modal
    help_app = fresh_app()
    help_app.show_help(
        [("/chat <tên|số>", "Mở chat 1-1"), ("/downloads", "File đã gửi/nhận"),
         ("/setting", "Mở bảng cài đặt"), ("/reload", "Quét lại UDP")],
        title="Commands",
    )
    help_screen = render(help_app)
    check("help modal vẽ ra", "Commands" in help_screen and "/chat" in help_screen)
    check("help modal có footer đóng", "Nhấn phím bất kỳ" in help_screen)
    # Không backdrop: nội dung phía sau (tab bar) vẫn hiện -> popup trong suốt.
    check("help là popup trong suốt (thấy nền phía sau)",
          "Commands" in help_screen and "1. Chat" in help_screen)

    # /downloads -> pane trong bảng chính (không còn modal toàn màn hình)
    storage.transfer_upsert(
        id="smoke-1", file="report.pdf", direction="in", peer_name="Tuấn",
        size=2048, done=2048, status="received", path=os.path.abspath("downloads/Tuấn/report.pdf"),
    )
    downloads_app = fresh_app()
    downloads_app.open_downloads()
    downloads_screen = render(downloads_app)
    # Khung trên (tiêu đề + tab + trạng thái) vẫn hiện, pane nằm trong bảng chính.
    check("downloads: header vẫn hiện cùng pane",
          "LAN CHAT · peer-to-peer" in downloads_screen and "1. Chat" in downloads_screen)
    check("downloads pane vẽ ra", "Downloads · file đã gửi / đã nhận" in downloads_screen)
    check("downloads: có file đã nhận", "report.pdf" in downloads_screen)
    check("downloads: có bộ lọc + gợi ý phím",
          "/downloads ·" in downloads_screen and "↑↓" in downloads_screen)
    downloads_app.close_modal()
    ui._app = None

    # == hồi quy: ô nhập luôn gửi được, pane điều hướng được ================
    # 1) Enter trong ô nhập phải GỬI, kể cả khi đang ở tab Settings/Downloads.
    sent: list = []
    for pane in ("downloads", "settings"):
        send_app = TuiApp(lambda line: sent.append(line),
                          sync_state=ui._sync_chat_histories, on_action=ui.handle_action)
        ui._app = send_app
        ui._tui_enabled = True
        send_app.set_tab(pane)
        drive(send_app, ["hello there", "\r"])
        check(f"Enter gửi tin khi ở tab {pane}", sent[-1:] == ["hello there"], str(sent))
    sent.clear()

    # 2) Mặc định là chế độ GÕ: Space/↑↓/Tab ở ô nhập rỗng vẫn thuộc ô nhập,
    #    không bị sidebar "nuốt" (bug cũ: phím đầu tiên của tin nhắn bị mất).
    tick_app = fresh_app()
    with state.lock:
        state.multi.clear()
        state.connections.setdefault(("10.0.0.5", 5000), {"sock": None, "name": "Tuấn"})
    tick_app.sidebar_cursor = ("10.0.0.5", 5000)
    drive(tick_app, [" "])
    with state.lock:
        ticked = set(state.multi)
    check("Space ở chế độ gõ -> ký tự trắng, KHÔNG tick peer",
          tick_app.input.text == " " and ticked == set(), repr(tick_app.input.text))
    with state.lock:
        state.multi.clear()

    # 3) Nav mode: CHỈ Ctrl+B bật/tắt, và "dính" — gõ phím không tắt.
    nav_app = fresh_app()
    drive(nav_app, ["\x02"])
    check("Ctrl+B bật nav mode", nav_app.nav_mode is True, str(nav_app.nav_mode))
    drive(nav_app, ["a"])
    check("Gõ chữ KHÔNG tắt nav mode", nav_app.nav_mode is True, str(nav_app.nav_mode))
    check("Ký tự vẫn vào được ô nhập", nav_app.input.text == "a", repr(nav_app.input.text))
    drive(nav_app, ["\x02"])
    check("Ctrl+B lần nữa tắt nav mode", nav_app.nav_mode is False, str(nav_app.nav_mode))

    # Đổi tab cũng KHÔNG tắt nav mode (chỉ Ctrl+B).
    tab_nav = fresh_app()
    drive(tab_nav, ["\x02", "\x1bOQ"])          # Ctrl+B -> nav, F2 -> History
    check("Đổi tab không tắt nav mode", tab_nav.nav_mode is True, str(tab_nav.nav_mode))
    drive(tab_nav, ["\x02"])
    check("Ctrl+B tắt sau khi đổi tab", tab_nav.nav_mode is False, str(tab_nav.nav_mode))

    # Tab / Esc / F6 không còn bật nav mode.
    no_toggle = fresh_app()
    drive(no_toggle, ["\t", "\x1b", "\x1b[17~"], delay=0.35)
    check("Tab/Esc/F6 không bật nav mode", no_toggle.nav_mode is False,
          str(no_toggle.nav_mode))

    # Chế độ "auto" (cấu hình cũ): quyết định quyền điều hướng theo ô nhập rỗng.
    settings.set("nav_mode", "auto")
    auto_app = fresh_app()
    auto_empty = auto_app._nav_allowed()
    auto_app.input.text = "x"            # gán thẳng buffer, không cần event loop
    auto_typing = auto_app._nav_allowed()
    check("nav_mode=auto: ô nhập rỗng -> cho phép điều hướng", auto_empty is True)
    check("nav_mode=auto: đang gõ -> không cho điều hướng", auto_typing is False)
    settings.set("nav_mode", "ctrl_b")
    with state.lock:
        state.multi.clear()

    # 3b) Đã bỏ chuột-click: sidebar không còn mouse_handler; bánh răng đã gỡ.
    check("bỏ click chuột ở sidebar", "mouse_handler" not in SidebarControl.__dict__)
    check("không còn bánh răng ⚙ trên header", "⚙" not in chat_screen)

    # 3c) F7 mở/đóng popup danh sách file (thay cho click `[▼]`).
    popup_app = fresh_app()
    drive(popup_app, ["\x1b[18~"])           # F7
    check("F7 mở popup danh sách file", popup_app.modal == "transfer", popup_app.modal)
    drive(popup_app, ["\x1b"])               # Esc đóng popup
    check("Esc đóng popup file", popup_app.modal == "", popup_app.modal)

    # 3d') Multi-Peer là gửi một lần: gửi xong phải tự tắt.
    multi_send = fresh_app()
    with state.lock:
        state.connections[("10.0.0.5", 5000)] = {"sock": None, "name": "Tuấn"}
        state.connections[("10.0.0.9", 5000)] = {"sock": None, "name": "Khánh"}
        state.multi.update({("10.0.0.5", 5000), ("10.0.0.9", 5000)})
    drive(multi_send, ["hello\r"])
    with state.lock:
        left_multi = set(state.multi)
    check("Multi-Peer tự tắt sau khi gửi tin", left_multi == set(), str(left_multi))

    # 3d) /multi: Space chỉ tick khi đang ở chế độ chọn nhiều.
    no_multi_app = fresh_app()
    no_multi_app.sidebar_cursor = ("10.0.0.5", 5000)
    drive(no_multi_app, ["\x02", " "])           # nav mode + Space (không /multi)
    with state.lock:
        no_tick = set(state.multi)
    check("Space ngoài /multi không tick peer", no_tick == set(), str(no_tick))

    multi_app = fresh_app()
    with state.lock:
        state.connections[("10.0.0.5", 5000)] = {"sock": None, "name": "Tuấn"}
        state.multi.clear()
    multi_app.sidebar_cursor = ("10.0.0.5", 5000)
    commands.handle_line("/multi")
    with state.lock:
        mode_on = state.multi_mode
    drive(multi_app, [" "])
    with state.lock:
        ticked_multi = set(state.multi)
    check("/multi bật chế độ chọn nhiều", mode_on is True)
    check("/multi: Space tick peer", ("10.0.0.5", 5000) in ticked_multi, str(ticked_multi))
    drive(multi_app, ["\r"])                     # Enter = xong chọn
    with state.lock:
        mode_after = state.multi_mode
    check("Enter thoát chế độ /multi", mode_after is False)

    # 3e) /del xoá lịch sử peer; phím Delete cũng xoá được.
    del_key = storage.key_for(("10.0.0.5", 5000))
    storage.append_message(del_key, "Tuấn", "tin cũ 1", mine=False)
    storage.append_message(del_key, "Tuấn", "tin cũ 2", mine=True)
    check("chuẩn bị lịch sử để xoá", storage.message_count(del_key) >= 2,
          str(storage.message_count(del_key)))
    commands.handle_line("/del Tuấn")
    check("/del xoá lịch sử peer", storage.message_count(del_key) == 0,
          str(storage.message_count(del_key)))
    storage.append_message(del_key, "Tuấn", "tin cũ 3", mine=False)
    with state.lock:
        state.current = ("10.0.0.5", 5000)
    del_app = fresh_app()
    drive(del_app, ["\x02", "\x1b[3~"])         # nav mode (Ctrl+B) rồi Delete
    check("phím Delete xoá lịch sử chat hiện tại", storage.message_count(del_key) == 0,
          str(storage.message_count(del_key)))

    # 3d') Prompt hiện nhãn NAV khi nav mode bật.
    check("Prompt có nhãn NAV", view.prompt_text(tab=view.TAB_CHAT, nav_mode=True).startswith("NAV "))
    check("Prompt có nhãn MULTI",
          view.prompt_text(tab=view.TAB_CHAT, nav_mode=True, multi_mode=True).startswith("MULTI "))
    # settings_items() chỉ trả trang đang mở -> duyệt mọi trang.
    check("Settings có mục chọn chế độ điều hướng",
          any(item.get("key") == "nav_mode"
              for _, items in fresh_app().settings_pages() for item in items))

    # 4) Pane Settings/Downloads nhận ↓ sau khi bật nav mode.
    pane_app = fresh_app()
    pane_app.set_tab("settings")
    pane_app.settings_cursor = 0
    drive(pane_app, ["\x02", "\x1b[B"])
    check("Settings pane: ↓ di chuyển con trỏ", pane_app.settings_cursor == 1,
          str(pane_app.settings_cursor))

    # Cần >= 2 file để ↓ có chỗ đi (một file thì con trỏ đứng yên là đúng).
    storage.transfer_upsert(
        id="smoke-2", file="anh.png", direction="out", peer_name="Khánh",
        size=1024, done=1024, status="sent", path=os.path.abspath("downloads/anh.png"),
    )
    dl_app = fresh_app()
    dl_app.open_downloads()          # bộ lọc "all", con trỏ về 0
    dl_app.downloads_cursor = 0
    row_count = len(dl_app.downloads_rows)
    drive(dl_app, ["\x02", "\x1b[B"])
    check("Downloads pane: ↓ di chuyển con trỏ", dl_app.downloads_cursor >= 1,
          f"{dl_app.downloads_cursor} / {row_count} dòng")

    filter_app = fresh_app()
    filter_app.open_downloads()
    before_filter = filter_app.downloads_filter
    # Tab chỉ đổi bộ lọc khi đang nav mode -> Ctrl+B trước.
    drive(filter_app, ["\x02", "\t"])
    check("Downloads pane: Tab đổi bộ lọc", filter_app.downloads_filter != before_filter,
          f"{before_filter} -> {filter_app.downloads_filter}")

    # 5) Cuộn lịch sử chat: có nội dung dài thì PageUp/PageDown phải đổi vị trí.
    with state.lock:
        state.current = ("10.0.0.5", 5000)      # cần mở chat để khung có nội dung
    scroll_app = fresh_app(populate=True)
    for index in range(60):
        scroll_app.model.add_chat(
            ("10.0.0.5", 5000),
            ui._tui_mod.Entry("msg", "21:00", text=f"tin {index}", name="Tuấn", mine=False),
        )
    drive(scroll_app, ["\x1b[5~"])          # PageUp
    check("PageUp cuộn lịch sử chat", scroll_app._chat.scroll_back > 0,
          str(scroll_app._chat.scroll_back))
    drive(scroll_app, ["\x1b[6~"])          # PageDown
    check("PageDown về lại đáy chat", scroll_app._chat.scroll_back == 0,
          str(scroll_app._chat.scroll_back))

    # 5a) Cache khung chat không được làm đứng hình: log mới, đổi kích thước.
    def content_text(content) -> str:
        return "".join(
            "".join(fragment[1] for fragment in content.get_line(i)) for i in range(content.line_count)
        )

    with state.lock:
        state.current = None
    log_app = fresh_app()
    log_app._chat.create_content(80, 20)
    log_app.model.add_log(ui._tui_mod.Entry("notice", "21:10", text="LOG-MOI-SAU-KHI-VE"))
    check("System Logs hiện log mới sau lần vẽ đầu",
          "LOG-MOI-SAU-KHI-VE" in content_text(log_app._chat.create_content(80, 20)))
    with state.lock:
        state.current = ("10.0.0.5", 5000)
    scroll_app._chat.create_content(80, 20)
    check("khung chat vẽ lại theo chiều cao mới",
          scroll_app._chat.create_content(80, 35).line_count == 35)

    # 5b) Thanh trượt: hiện ký tự thật (track/con trượt) khi chat dài, tự ẩn khi ngắn.
    bar_app = fresh_app(populate=True)
    for index in range(60):
        bar_app.model.add_chat(
            ("10.0.0.5", 5000),
            ui._tui_mod.Entry("msg", "21:00", text=f"dòng {index}", name="Tuấn", mine=False),
        )
    bar_screen = render(bar_app)
    check("thanh trượt hiện khi chat dài", "█" in bar_screen)
    short_screen = render(fresh_app())
    check("thanh trượt tự ẩn khi chat ngắn", "█" not in short_screen)

    # 6) /logs luôn mở lại được khung System Logs (log console).
    with state.lock:
        state.current = ("10.0.0.5", 5000)
        state.multi.add(("10.0.0.9", 5000))
    commands.handle_line("/logs")
    with state.lock:
        logs_current = state.current
        logs_multi = set(state.multi)
    check("/logs về System Logs (bỏ chat + Multi-Peer)",
          logs_current is None and logs_multi == set(), f"{logs_current} {logs_multi}")

    # 7) Chuột chỉ còn con lăn: click vào tab / peer không được làm gì.
    click_app = fresh_app()
    click_app.set_tab(view.TAB_CHAT)
    drive(click_app, ["\x1b[<0;8;2M", "\x1b[<0;8;2m"])        # click tab "2. History"
    check("click chuột không đổi tab", click_app.tab == view.TAB_CHAT, click_app.tab)
    with state.lock:
        state.current = None
    drive(click_app, ["\x1b[<0;10;6M", "\x1b[<0;10;6m"])      # click peer trong sidebar
    with state.lock:
        clicked_current = state.current
    check("click chuột không mở chat", clicked_current is None, str(clicked_current))

    print()
    if FAILURES:
        print(f"THẤT BẠI: {len(FAILURES)} mục -> {FAILURES}")
        return 1
    print("TẤT CẢ KIỂM TRA ĐỀU ĐẠT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""
Giao diện full-screen — owner: Vũ.

Dựng layout bằng prompt_toolkit (không thêm dependency mới). Điều hướng
hoàn toàn bằng bàn phím; chuột chỉ dùng cho con lăn cuộn khung chat:

    ┌─ LAN CHAT · peer-to-peer ────────────────────────────────────────────┐
    │ 1. Chat   2. History   3. Settings                F1/F2/F3 · F7    │
    │ Vũ ● online · TCP :5000 · UDP :9999 │ Firewall: ON (Allowed)        │
    ├─ Online peers (3) ───────────────┬─ Chat với Tuấn ──────────────────┤
    │ ▸[ ] 1. Tuấn              [2]   │ ╭─ Tuấn · 21:02 ───────────────╮ │
    │     ● online · 10.33.89.8:5000  │ │ alo ông                      │ │
    │     Bạn: yep                    │ ╰──────────────────────────────╯ │
    │   [✓] 2. Khánh                  │         ╭─ Vũ · 21:02 ────────╮  │
    │     ● away · 10.0.0.9:5000      │         │ ừ, thấy rồi          │  │
    │     Tuấn: mai họp nhé…          │         ╰──────────────────────╯  │
    │                                 │ ⇅ report.pdf [███░░] 40% [▼ (+2)]│ ← ghim đáy
    ├─────────────────────────────────┴──────────────────────────────────┤
    │ [Tuấn],[Khánh] > gõ tin nhắn…                                      │
    └────────────────────────────────────────────────────────────────────┘

File này CHỈ hiển thị và nhận sự kiện: nó đọc `state` (peers, current, unread,
multi, me) + `storage` (lịch sử) để vẽ, rồi gọi `on_line()` cho câu người
dùng gõ và `on_action()` cho hành động do chuột/phím/modal phát ra. Không mở
socket, không sửa dữ liệu mạng.

Thread-safety: backend gọi ui.* từ thread khác, nên mọi thay đổi đi qua
ChatModel (có lock) rồi `app.invalidate()` được schedule vào event loop.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path

from prompt_toolkit.application import Application
from prompt_toolkit.data_structures import Point, Size
from prompt_toolkit.filters import Condition
from prompt_toolkit.formatted_text import FormattedText, fragment_list_to_text
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.keys import Keys
from prompt_toolkit.layout import (
    Dimension,
    Float,
    FloatContainer,
    FormattedTextControl,
    HorizontalAlign,
    HSplit,
    Layout,
    UIContent,
    UIControl,
    VSplit,
    Window,
)
from prompt_toolkit.layout.margins import Margin
from prompt_toolkit.mouse_events import MouseEventType
from prompt_toolkit.styles import Style
from prompt_toolkit.utils import get_cwidth
from prompt_toolkit.widgets import Frame, TextArea


class LiveTextControl(FormattedTextControl):
    """`FormattedTextControl` đọc lại nội dung MỖI LẦN VẼ.

    Bản gốc của prompt_toolkit cache fragment theo `render_counter` vào
    `_fragment_cache` nhưng **không bao giờ xoá cache đó**, nên control có nội
    dung thay đổi (tiêu đề Frame, thanh tab, prompt…) sẽ đứng im ở nội dung của
    lần vẽ đầu tiên. Ghi đè `_get_formatted_text_cached` để luôn đọc lại `text`
    — rẻ (chỉ là gọi lại chính hàm `text` mà app đã viết).
    """

    def _get_formatted_text_cached(self):
        from prompt_toolkit.formatted_text import to_formatted_text

        return to_formatted_text(self.text, self.style)


class FrameTopRow(UIControl):
    """Dòng viền TRÊN của `Frame`, vẽ vừa khít bề rộng thực tế.

    `Frame` của prompt_toolkit chia sẵn độ rộng các ô khi `__init__`, nên tiêu
    đề đổi động sẽ bị cắt ("Syste"). Control này nhận `width` trong
    `create_content` rồi tự căn: `┌────| Tiêu đề |──────────┐`.
    """

    def __init__(self, title, style: str = "") -> None:
        self._title = title          # callable -> str
        self.style = style

    def is_focusable(self) -> bool:
        return False

    def create_content(self, width: int, height: int) -> UIContent:
        del height
        border = f"class:frame.border {self.style}".strip()
        label_style = f"class:frame.label {self.style}".strip()
        title = (self._title() or "").strip()
        width = max(2, width)
        badge = f"| {title} |" if title else ""
        space = width - 2 - len(badge)          # trừ 2 góc
        if space < 2:                            # hẹp quá -> chỉ vẽ đường kẻ
            badge, space = "", width - 2
        left = space // 2
        right = space - left
        line = [(border, "┌" + "─" * left)]
        if badge:
            line.append((label_style, badge))
        line.append((border, "─" * right + "┐"))
        return UIContent(get_line=lambda index: line if index == 0 else [], line_count=1)

def _live_frame_title(frame: Frame, text) -> None:
    """Làm cho tiêu đề `Frame` đọc lại mỗi lần vẽ.

    `Frame` dựng dòng viền trong `__init__` với độ rộng chia sẵn theo tiêu đề
    CỐ ĐỊNH, và `ConditionalContainer` đọc `frame.title` lúc khởi tạo. Thay cả
    dòng viền trên bằng một control tự căn theo bề rộng thật mỗi lần vẽ, rồi
    thay filter để `ConditionalContainer` luôn coi là "có tiêu đề".
    """
    top = frame.container.children[0]            # ConditionalContainer dòng trên
    top.content = Window(FrameTopRow(text, frame.container.style), height=1)
    # `ConditionalContainer` đọc `filter` mỗi lần vẽ; phải bọc `Condition` để
    # giá trị luôn đúng (gán lambda thường chỉ đọc một lần).
    top.filter = Condition(lambda: True)


try:
    from .. import config, settings, state, storage
    from . import systeminfo, theme, view
except ImportError:  # chạy `py src/lanchat.py` -> src/ nằm trên sys.path
    import config
    import settings
    import state
    import storage
    from UI import systeminfo, theme, view

# ------------------------------------------------------- Design tokens ----
STYLE = Style.from_dict(theme.style_dict(settings.get("theme")))

_HELP_FOOTER = "Nhấn phím bất kỳ để quay lại chat…"
# Gợi ý ngắn bên phải từng dòng Settings (chỉ hiện khi khung đủ rộng).
_SETTINGS_HINTS = {
    "bool": "Enter bật/tắt",
    "choice": "←→ đổi",
    "text": "Enter sửa",
    "key": "←→ đổi phím",
    "action": "Enter chạy",
}
_MAX_ENTRIES = 800
_TOAST_TTL = 5.0


def _now() -> str:
    return time.strftime("%H:%M")


# ---------------------------------------------------------- Dữ liệu chat ----
@dataclass
class Entry:
    """Một dòng trong khung chat (tin nhắn, thông báo, tiến độ)."""

    kind: str            # msg | notice | warn | error | progress | history
    ts: str
    text: str = ""
    name: str = ""
    mine: bool = False
    done: int = 0
    total: int = 0
    peer: tuple | None = None      # peer key — bong bóng thuộc về ai
    multi: bool = False            # tin gửi cho nhiều người
    peer_name: str = ""            # tên peer cho dòng tiến độ
    direction: str = "in"
    transfer_id: str = ""
    stamp: float = 0.0             # thời điểm (để gộp theo thứ tự ở Multi-Peer)
    msg_id: str = ""               # id tin trong history.json (chống nạp trùng)

    def __post_init__(self) -> None:
        if not self.stamp:
            self.stamp = time.time()


class ChatModel:
    """Kho dữ liệu cho khung phải: lịch sử từng peer, system log, tiến độ file."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._chats: dict = {}                  # peer_key -> [Entry] (bong bóng)
        self._logs: list = []                   # system log chung
        self._transfers: dict = {}              # transfer_id -> Entry
        self.help_rows: list = []
        self.help_title = "Commands"
        self.on_change = None                   # callable(pin: bool) do TuiApp gắn

    # -- lịch sử chat riêng từng peer --
    def add_chat(self, key, entry: Entry, pin: bool = True) -> None:
        with self._lock:
            history = self._chats.setdefault(key, [])
            if entry.peer is None:
                entry.peer = key
            history.append(entry)
            if len(history) > _MAX_ENTRIES:
                del history[: len(history) - _MAX_ENTRIES]
        self._notify(pin=pin)

    def chat_for(self, key) -> list:
        with self._lock:
            return list(self._chats.get(key, []))

    def drop_chat(self, key) -> None:
        with self._lock:
            self._chats.pop(key, None)
        self._notify(pin=False)

    def all_chats(self) -> dict:
        with self._lock:
            return {key: list(entries) for key, entries in self._chats.items()}

    def multi_entries(self, keys) -> list:
        wanted = set(keys)
        with self._lock:
            merged = []
            for key, entries in self._chats.items():
                if key in wanted:
                    merged.extend(entries)
        return sorted(merged, key=lambda entry: entry.stamp)

    # -- system log chung --
    def add_log(self, entry: Entry) -> None:
        with self._lock:
            self._logs.append(entry)
            if len(self._logs) > _MAX_ENTRIES:
                del self._logs[: len(self._logs) - _MAX_ENTRIES]
        self._notify(pin=True)

    def logs(self) -> list:
        with self._lock:
            return list(self._logs)

    def clear_logs(self) -> None:
        with self._lock:
            self._logs.clear()

    # -- tiến độ file: ghim ở đáy khung phải --
    def add_progress(self, name: str, done: int, total: int, **meta) -> None:
        done = max(0, min(done, total)) if total else max(0, done)
        transfer_id = meta.get("transfer_id") or name
        with self._lock:
            entry = self._transfers.get(transfer_id)
            if entry is None:
                entry = Entry("progress", _now(), name=name, done=done, total=total)
                self._transfers[transfer_id] = entry
            entry.done, entry.total, entry.ts = done, total, _now()
            entry.name = name
            entry.peer_name = str(meta.get("peer_name", "") or entry.peer_name)
            entry.direction = meta.get("direction", entry.direction)
            entry.peer = meta.get("peer") or entry.peer
            entry.transfer_id = transfer_id
        self._notify(pin=False)

    def transfers(self) -> list:
        with self._lock:
            return list(self._transfers.values())

    def clear_transfers(self) -> None:
        with self._lock:
            self._transfers.clear()
        self._notify(pin=False)

    def _notify(self, pin: bool) -> None:
        callback = self.on_change
        if callback is not None:
            callback(pin)


# ---------------------------------------------------------------- Helpers ----
def _peer_label(key) -> str:
    with state.lock:
        info = state.peers.get(key)
        if info and info.get("name"):
            return info["name"]
        entry = state.connections.get(key)
        if entry and entry.get("name"):
            return entry["name"]
    return storage.known_name(storage.key_for(key)) or f"{key[0]}:{key[1]}"


def _selected_keys() -> list:
    with state.lock:
        return list(state.multi)


# --------------------------------------------------------- Sidebar control ----
class SidebarControl(UIControl):
    """Cột `Online peers`: ↑↓ chọn, Enter mở chat, Space tick `[✓]`.

    Mỗi peer là một *khối* 2–3 dòng tùy Settings (`show_preview`); khung tự cuộn
    để giữ peer đang chọn trong tầm nhìn.
    """

    def __init__(self, app: "TuiApp") -> None:
        self.app = app

    def is_focusable(self) -> bool:
        return False

    def allow_vertical_scroll(self) -> bool:
        return False

    def create_content(self, width: int, height: int) -> UIContent:
        del width
        rows = self.app.sidebar_rows
        height = max(1, height)
        self.app.sidebar_height = height
        blocks = view.sidebar_blocks(rows, show_preview=bool(settings.get("show_preview")))
        flat: list = []                  # dòng đã vẽ
        owner: list = []                 # peer index của từng dòng
        for index, (_row, block) in enumerate(blocks):
            for line in block:
                flat.append(line)
                owner.append(index)
        if not flat:
            flat = [
                [("class:muted", "  Chưa thấy ai online.")],
                [("class:dim", "  /reload để quét lại")],
                [("class:dim", "  Wi-Fi / Firewall.")],
            ]
            owner = [None, None, None]

        # Giữ peer đang chọn trong khung nhìn. Đầu khung luôn cắt đúng ranh giới
        # một khối peer — nếu không, dòng đầu sẽ là "đuôi" của peer phía trên và
        # trông như thuộc peer bên dưới.
        cursor = self.app.cursor_index()
        positions = [pos for pos, peer in enumerate(owner) if peer == cursor]
        first = positions[0] if positions else 0
        last = positions[-1] if positions else first
        scroll = self.app.sidebar_scroll
        if first < scroll or last > scroll + height - 1:
            scroll = first
        scroll = max(0, min(scroll, max(0, len(flat) - height)))
        starts = [pos for pos, peer in enumerate(owner) if pos == 0 or owner[pos - 1] != peer]
        fitting = [pos for pos in starts if pos <= scroll]
        if fitting and last <= fitting[-1] + height - 1:
            scroll = fitting[-1]
        self.app.sidebar_scroll = scroll
        start = self.app.sidebar_scroll
        visible = flat[start : start + height]
        if len(visible) < height:
            visible = visible + [[]] * (height - len(visible))
        return UIContent(
            get_line=lambda position: visible[position],
            line_count=len(visible),
            show_cursor=False,
        )


# ------------------------------------------------------------ Chat control ----
class ChatControl(UIControl):
    """Khung chat: bong bóng + system log + History; tự cuộn về cuối khi có tin mới."""

    def __init__(self, model: ChatModel, app: "TuiApp") -> None:
        self.model = model
        self.app = app
        self.scroll_back = 0
        self.height = 10
        self.width = 80
        self.total_lines = 0

    def is_focusable(self) -> bool:
        return False

    def allow_vertical_scroll(self) -> bool:
        return False

    def scroll(self, delta: int) -> None:
        max_back = max(0, self.total_lines - self.height)
        self.scroll_back = max(0, min(self.scroll_back + delta, max_back))

    def mouse_handler(self, mouse_event):
        # Chỉ còn con lăn chuột (cuộn); click đã bỏ — điều hướng thuần bàn phím.
        if mouse_event.event_type == MouseEventType.SCROLL_UP:
            self.scroll(self.app.scroll_step)
            return None
        if mouse_event.event_type == MouseEventType.SCROLL_DOWN:
            self.scroll(-self.app.scroll_step)
            return None
        return NotImplemented

    # -- nội dung --
    def _lines(self, width: int) -> list:
        timestamps = bool(settings.get("show_timestamps"))
        bubbles = "minimal" if settings.get("bubble_style") == "minimal" else "rounded"
        if self.app.tab == view.TAB_HISTORY:
            return self._history_lines(width, timestamps, bubbles)
        if self.app.tab == view.TAB_SETTINGS:
            return self._settings_pane(width)
        if self.app.tab == view.TAB_DOWNLOADS:
            return self._downloads_pane(width)
        selected = _selected_keys()
        if selected:
            return self._bubble_lines(
                self.model.multi_entries(selected), width, timestamps, bubbles, multi=True
            )
        with state.lock:
            current = state.current
        if current is None:
            logs = self.model.logs()
            return (
                [view.notice_line(entry) for entry in logs]
                if logs
                else [[("class:dim", "  (chưa có hoạt động nào)")]]
            )
        entries = self.model.chat_for(current)
        if not entries:
            name = storage.display_name(storage.key_for(current), _peer_label(current))
            text = f"Bắt đầu cuộc trò chuyện với {name}…"
            pad = max(0, (self.height - 1) // 2)
            left = max(0, (width - len(text)) // 2)
            return [[]] * pad + [[("", " " * left), ("class:muted", view.truncate(text, max(8, width - 2)))]]
        return self._bubble_lines(entries, width, timestamps, bubbles)

    def _bubble_lines(self, entries, width, timestamps, bubbles, multi=False):
        lines: list = [[]]
        for entry in entries:
            if getattr(entry, "kind", "msg") != "msg":
                lines.append(view.notice_line(entry))
                continue
            label = entry.name
            if entry.mine and multi:
                label = settings.get("name") or "Bạn"
            lines.extend(
                view.bubble(
                    entry, width, timestamps=timestamps, style=bubbles,
                    show_name=bool(label),
                )
            )
        return lines

    def _history_lines(self, width, timestamps, bubbles):
        rows = self.app.history_rows
        if not rows:
            return [
                [("class:muted", "  Chưa có lịch sử nào.")],
                [("class:dim", "  Chat một lần là mọi tin nhắn sẽ được lưu ở đây.")],
            ]
        index = max(0, min(self.app.history_cursor, len(rows) - 1))
        current = rows[index]
        state_label = "● online" if current.get("online") else "○ offline"
        lines = [
            [
                ("class:grid.sel", f"  ▸ {index + 1}. {current['name']}"),
                ("class:accent" if current.get("online") else "class:dim", f"  {state_label}"),
                ("class:dim", f"  · {current.get('addr', '')}"),
                ("class:muted", f"  · {current['messages']} tin"),
                ("class:dim", f"  · {view.when(current.get('last_seen', 0))}"),
            ],
            [("class:dim", "  " + "─" * max(8, width - 4))],
        ]
        messages = storage.history_for(current["key"])
        if not messages:
            lines.append([("class:dim", "  (chưa có tin nhắn)")])
            return lines
        for message in messages[-200:]:
            entry = Entry(
                "msg",
                view.clock(message.get("ts")),
                text=message.get("text", ""),
                name=message.get("name", ""),
                mine=bool(message.get("mine")),
            )
            lines.extend(view.bubble(entry, width, timestamps=timestamps, style=bubbles))
        return lines

    # -- pane Settings (nằm trong board chính, không phải modal) ------------
    

    # -- pane Downloads -----------------------------------------------------
    def _downloads_pane(self, width):
        app = self.app
        rows = app.downloads_rows
        filter_label = "All Files" if app.downloads_filter.lower() in ("", "all") else app.downloads_filter
        lines = [
            [
                ("class:pane.title", f"  /downloads · {filter_label} "),
                ("class:dim", f"({len(rows)} file)"),
            ],
            [
                ("class:pane.hint",
                 "  Tab đổi bộ lọc · ↑↓ chọn · Enter mở thư mục · O mở file"),
            ],
            [],
        ]
        if not rows:
            lines.append([("class:dim", "  (chưa có file nào được gửi/nhận)")])
            return lines
        body_height = max(1, self.height - len(lines))
        offset = max(0, min(app.downloads_cursor, max(0, len(rows) - body_height)))
        for index, row in enumerate(rows[offset : offset + body_height], start=offset):
            selected = index == app.downloads_cursor
            base = "class:settings.sel" if selected else ""
            arrow = "↓" if row["direction"] == "in" else "↑"
            name_width = max(12, width - 36)
            lines.append(
                [
                    (base, " ▸ " if selected else "   "),
                    (base or ("class:notice" if arrow == "↓" else "class:accent"), arrow + " "),
                    (base or ("class:muted" if row["exists"] else "class:dim"),
                     view.truncate(row["file"], name_width).ljust(name_width)),
                    (base or "class:dim", f" {view.human_size(row['size']):>9} "),
                    (base or "class:muted", view.truncate(row["peer"], 12)),
                ]
            )
        return lines
    

    def _visible_settings_items(self, items: list[dict], settings: dict) -> list[dict]:
        visible = []
        for it in items:
            cond = it.get("visible_if")
            if cond:
                dep_key, dep_val = cond
                cur_val = self.app.settings_draft.get(dep_key, settings.get(dep_key))
                if cur_val != dep_val:
                    continue
            visible.append(it)
        return visible

    @staticmethod
    def _settings_page_tabs(titles: list, page_idx: int, width: int) -> list:
        """Thanh chuyển trang Settings (← / →), tự rút gọn để không bị cắt.

        Thử lần lượt: tên đầy đủ có chữ "Trang:" → tên đầy đủ → tên ngắn (bỏ
        phần sau " & ") → chỉ số trang (trừ trang đang mở). Lấy cách đầu tiên
        vừa khung, để trang 4 luôn nhìn thấy được kể cả khi cửa sổ hẹp.
        """
        short = [title.split(" & ")[0] for title in titles]
        numbers = [title.split(" ")[0] for title in titles]
        compact = [short[i] if i == page_idx else numbers[i] for i in range(len(titles))]
        variants = (("  Trang: ", titles, "  "), ("  ", titles, " "), ("  ", short, " "), ("  ", compact, " "))
        for prefix, names, gap in variants:
            total = get_cwidth(prefix) + sum(get_cwidth(f" {n} ") + len(gap) for n in names)
            if total <= width:
                break
        line = [("class:dim", prefix)]
        for idx, name in enumerate(names):
            style = "class:sidebar.selected" if idx == page_idx else "class:dim"
            line.append((style, f" {name} "))
            line.append(("class:dim", gap))
        return line

    def _settings_pane(self, width: int) -> list:
        pages = self.app.settings_pages()
        page_idx = max(0, min(getattr(self.app, "settings_page", 0), len(pages) - 1))
        _, items = pages[page_idx]
        cursor = max(0, min(self.app.settings_cursor, max(0, len(items) - 1)))

        tab_line = self._settings_page_tabs([title for title, _ in pages], page_idx, width)

        lines = [
            tab_line,
            [("class:dim", "  " + "─" * max(10, width - 4))],
            [],
        ]

        for idx, item in enumerate(items):
            selected = idx == cursor
            row_style = "class:sidebar.selected" if selected else ""
            prefix = "▶ " if selected else "  "
            label = item.get("label", "")
            kind = item.get("kind", "")

            if kind == "action":
                val_text = "→"
                hint = "Enter chạy"
            elif kind == "bool":
                on = bool(self.app.settings_draft.get(item["key"], settings.get(item["key"])))
                val_text = "Bật" if on else "Tắt"
                hint = "Enter bật/tắt"
            elif kind == "choice":
                raw = self.app.settings_draft.get(item["key"], settings.get(item["key"]))
                desc = item.get("describe")
                val_text = desc(raw) if callable(desc) else str(raw)
                hint = "Enter đổi"
            elif kind == "key":
                val_text = str(self.app.settings_draft.get(item["key"], settings.get(item["key"])) or "")
                hint = "Enter đổi phím"
            else:
                if selected and getattr(self.app, "settings_mode", "view") == "edit":
                    val_text = f"[ {self.app.settings_edit_text}▏ ]"
                    hint = "Enter xong · Esc hủy"
                else:
                    val_text = str(self.app.settings_draft.get(item.get("key", ""), settings.get(item.get("key", ""))) or "")
                    hint = "Enter sửa"

            left_col = f"{prefix}{label}"
            right_col = f"{val_text}   {hint}"
            pad = max(2, width - len(left_col) - len(right_col) - 2)

            if selected:
                lines.append([(row_style, f"{left_col}{' ' * pad}{right_col}")])
            else:
                lines.append([
                    ("", left_col),
                    ("", " " * pad),
                    ("class:status.ok", val_text),
                    ("class:dim", f"   {hint}"),
                ])

        lines.extend([
            [],
            [("class:warn", f"  ! {self.app.settings_error}")] if getattr(self.app, "settings_error", "") else [("class:dim", "  ← / → đổi trang · ↑ / ↓ chọn mục · Enter sửa · Ctrl+S lưu · Esc hủy")],
        ])
        return lines
    
    def _chat_cache_key(self, width: int):
        """Khoá cache cho danh sách dòng bong bóng, hoặc None nếu không nên cache.

        Chỉ cache phần tốn CPU (dựng bong bóng từ các tin nhắn). Phần cắt theo
        `scroll_back`/`height` vẫn làm lại mỗi khung hình, nên PageUp, con lăn
        chuột và đổi kích thước cửa sổ luôn có hiệu lực. System Logs và màn hình
        "Bắt đầu cuộc trò chuyện…" rẻ nên không cache (tránh đứng hình log).
        """
        if self.app.tab != view.TAB_CHAT:
            return None
        selected = _selected_keys()
        if selected:
            target = frozenset(selected)
            entries = self.model.multi_entries(selected)
        else:
            with state.lock:
                target = state.current
            if target is None:
                return None
            entries = self.model.chat_for(target)
        if not entries:
            return None
        last_entry = entries[-1]
        return (
            target,
            len(entries),
            id(last_entry),
            getattr(last_entry, "text", None),
            width,
            bool(settings.get("show_timestamps")),
            settings.get("bubble_style"),
            settings.get("name"),
        )

    def create_content(self, width: int, height: int) -> UIContent:
        return self._render_content(width, height)

    def _render_content(self, width: int, height: int) -> UIContent:
        width = max(width, 12)
        self.height = max(height, 1)
        self.width = width
        cache_key = self._chat_cache_key(width)
        cached = getattr(self, "_chat_lines_cache", None)
        if cache_key is not None and cached and cached[0] == cache_key:
            lines = cached[1]
        else:
            lines = self._lines(width)
            if cache_key is not None:
                self._chat_lines_cache = (cache_key, lines)
        self.total_lines = len(lines)
        max_back = max(0, len(lines) - self.height)
        self.scroll_back = max(0, min(self.scroll_back, max_back))
        end = len(lines) - self.scroll_back
        start = max(0, end - self.height)
        visible = lines[start:end]
        if len(visible) < self.height:
            visible = visible + [[]] * (self.height - len(visible))
        return UIContent(
            get_line=lambda index: visible[index] if 0 <= index < len(visible) else [],
            line_count=len(visible),
            show_cursor=False,
        )


# ---------------------------------------------------------- Thanh trượt ----
class ScrollBar(Margin):
    """Thanh trượt có ký tự thật: nền `│`, con trượt `█`.

    `ScrollbarMargin` của prompt_toolkit chỉ vẽ ô trống tô màu nên nhìn như một
    cột xám đứng im, và không có tương tác. Thanh này phản ánh đúng vị trí cuộn
    (con lăn chuột hoặc PageUp/PageDown), tự ẩn khi nội dung ngắn hơn khung.
    """

    TRACK = "│"
    THUMB = "█"

    def get_width(self, get_ui_content) -> int:
        return 1

    def create_margin(self, window_render_info, width: int, height: int):
        content = getattr(window_render_info.window, "content", None)
        total = getattr(content, "total_lines", window_render_info.content_height)
        win_h = window_render_info.window_height
        scroll_back = getattr(content, "scroll_back", 0)
        if win_h <= 0 or total <= win_h:
            return []
        thumb = max(1, min(win_h, int(win_h * win_h / total)))
        max_back = max(1, total - win_h)
        ratio = max(0.0, min(1.0, (max_back - scroll_back) / max_back))
        top = int(ratio * (win_h - thumb))
        rows = []
        for row in range(win_h):
            style = "class:scrollbar.button" if top <= row < top + thumb else "class:scrollbar"
            rows.append((style, self.THUMB if top <= row < top + thumb else self.TRACK))
            rows.append(("", "\n"))
        return rows


# ------------------------------------------------------------- Dòng tĩnh ----
class LinesControl(UIControl):
    """Danh sách dòng đã dựng sẵn (popup help / danh sách file)."""

    def __init__(self, provider) -> None:
        self.provider = provider
        self._lines: list = []

    def is_focusable(self) -> bool:
        return False

    def create_content(self, width: int, height: int) -> UIContent:
        lines = self.provider(width)
        self._lines = lines
        visible = lines[:height] + [[]] * max(0, height - len(lines))
        return UIContent(get_line=lambda index: visible[index], line_count=max(1, len(visible)))


# -------------------------------------------------------------------- App ----
class TuiApp:
    """Bọc prompt_toolkit Application quanh ChatModel + state."""

    def __init__(self, on_line, sync_state=None, on_action=None) -> None:
        self.on_line = on_line
        self._sync_state = sync_state
        self.on_action = on_action                 # callable(action: str, arg) do ui.py gắn
        self.model = ChatModel()
        self.model.on_change = self._on_model_change
        self._app: Application | None = None

        # Trạng thái UI (không thuộc mạng)
        self.tab = view.TAB_CHAT
        self.sidebar_rows: list = []
        self.sidebar_cursor = None
        self.sidebar_scroll = 0
        self.sidebar_height = 12
        self.history_rows: list = []
        self.history_cursor = 0
        self.toasts: list = []
        self.transfer_popup_open = False
        self.transfer_cursor = 0
        self.modal = ""
        self.sidebar_title = "Online peers"
        self.chat_title = "Chat"
        self.nav_mode = False
        self.focused_pane = "input"     # peers | chat | input | transfer    
        self.settings_page = 0          # True: phím ↑↓/Tab/Space thuộc layout
        self.settings_cursor = 0
        self.settings_values: dict = {}
        self.settings_draft: dict = {}
        self.settings_mode = "view"
        self.settings_edit_text = ""
        self.settings_error = ""
        self.downloads_rows: list = []
        self.downloads_cursor = 0
        self.downloads_filter = "all"
        self.broadcast = systeminfo.BroadcastWatch()
        self.scroll_step = 6
        self._firewall_polled = 0.0
        self._signal_peer = None
        self._seen_online = set()

        self._chat = ChatControl(self.model, self)
        self._build_layout()
        self._build_keys()
        self.refresh_rows()

    # == dữ liệu mỗi lần vẽ ==================================================
    def refresh_rows(self) -> None:
        # Tab History liệt kê MỌI peer: đang online lẫn chỉ còn trong lịch sử.
        offline = view.offline_rows() if self.tab == view.TAB_HISTORY else []
        previous = self.sidebar_cursor
        previews = {key: entries for key, entries in self.model.all_chats().items() if entries}
        self.sidebar_rows = view.peer_rows(cursor_key=previous, offline=offline, previews=previews)
        keys = [row.key for row in self.sidebar_rows]
        if previous not in keys:
            with state.lock:
                current = state.current
            self.sidebar_cursor = current if current in keys else (keys[0] if keys else None)
        self.sidebar_rows = view.peer_rows(
            cursor_key=self.sidebar_cursor, offline=offline, previews=previews
        )
        if self.tab == view.TAB_HISTORY:
            self.reload_history()

    def reload_history(self) -> None:
        """Dựng danh sách tab History: peer đang online + peer chỉ có trong lịch sử."""
        storage.deduplicate_peers()

        rows = []
        seen = set()
        with state.lock:
            live = {key: dict(info) for key, info in state.peers.items()}
            connected = set(state.connections)
        for key, info in sorted(live.items(), key=lambda item: item[1]["name"].casefold()):
            stored_key = storage.key_for(key)
            seen.add(stored_key)
            rows.append(
                {
                    "key": key,
                    "name": storage.display_name(stored_key, info.get("name", "?")),
                    "addr": f"{key[0]}:{key[1]}",
                    "messages": storage.message_count(stored_key),
                    "last_seen": info.get("last_seen", 0),
                    "online": True,
                    "connected": key in connected,
                }
            )
        for key, record in storage.all_peers():
            if key in seen:
                continue
            seen.add(key)
            names = record.get("names") or []
            base_name = storage.display_name(key, names[-1] if names else "?")
            flag = record.get("flag")
            name = f"{base_name} ({flag})" if flag else base_name
            ip = record.get("ip") or ""
            rows.append(
                {
                    "key": key,
                    "name": name,
                    "addr": f"{ip}:{record.get('tcp_port')}" if ip else "cùng máy",
                    "messages": record.get("messages", 0),
                    "last_seen": record.get("last_seen", 0),
                    "online": False,
                    "connected": False,
                }
            )
        # Tin mới nhất lên đầu, nhưng peer đang online luôn ở trên peer offline.
        rows.sort(key=lambda row: (not row["online"], -float(row.get("last_seen") or 0)))
        self.history_rows = rows
        self.history_cursor = max(0, min(self.history_cursor, max(0, len(rows) - 1)))

    def cursor_index(self) -> int:
        for index, row in enumerate(self.sidebar_rows):
            if row.key == self.sidebar_cursor:
                return index
        return 0

    def move_cursor(self, delta: int) -> None:
        if not self.sidebar_rows:
            return
        index = max(0, min(len(self.sidebar_rows) - 1, self.cursor_index() + delta))
        self.sidebar_cursor = self.sidebar_rows[index].key
        self.refresh_rows()
        self._invalidate()

    def set_cursor(self, key, *, open_chat: bool = True) -> None:
        self.sidebar_cursor = key
        self.refresh_rows()
        if open_chat:
            self.activate_row(key)
        else:
            self._invalidate()

    def activate_row(self, key) -> None:
        """Enter/click: mở chat 1-1 ngay, bỏ chọn Multi-Peer."""
        with state.lock:
            state.multi.clear()
            state.multi_mode = False
        self._dispatch("open", key)

    def toggle_multi(self, key) -> None:
        with state.lock:
            connected = key in state.connections
            ticked = key in state.multi
        if connected:
            with state.lock:
                (state.multi.discard if ticked else state.multi.add)(key)
            self._dispatch("focus_multi", key)
            self.refresh_rows()
            self._invalidate()
        else:
            self._dispatch("connect_multi", key)

    def _dispatch(self, action: str, arg=None) -> None:
        callback = self.on_action
        if callback is None:
            return

        def runner() -> None:
            try:
                callback(action, arg)
            except Exception as exc:  # hành động lỗi không được làm sập UI
                self.model.add_log(Entry("error", _now(), text=f"Lỗi không mong đợi: {exc}"))
            finally:
                # Thread worker không được sửa state UI trực tiếp: xếp về UI thread.
                self._post(self._after_action)

        threading.Thread(target=runner, daemon=True, name="ui-action").start()

    def _after_action(self) -> None:
        self.refresh_rows()
        self._invalidate()

    # == thông báo nổi ======================================================
    def push_toast(self, text: str, icon: str = "💬", *, sound: bool = False,
                   desktop: bool = False) -> None:
        """Toast có thể được gọi từ thread mạng -> luôn chạy trên UI thread."""
        self._post(lambda: self._push_toast(text, icon, sound=sound, desktop=desktop))

    def _push_toast(self, text: str, icon: str, *, sound: bool, desktop: bool) -> None:
        self.toasts.append(view.Toast(text=text, icon=icon))
        del self.toasts[:-3]
        if sound:
            systeminfo.beep()
        if desktop:
            systeminfo.notify_desktop("LAN Chat", text)
        self._invalidate()

    def alive_toasts(self) -> list:
        self.toasts = [toast for toast in self.toasts if toast.alive(_TOAST_TTL)]
        return self.toasts

    # == layout =============================================================
    def _build_layout(self) -> None:
        self.header_frame = Frame(
            HSplit(
                [
                    Window(
                        self._make_tab_control(),
                        height=Dimension.exact(1),
                    ),
                    Window(
                        LiveTextControl(self._status_fragments),
                        height=Dimension.exact(1),
                    ),
                ]
            ),
            title="LAN CHAT · peer-to-peer",
        )
        self.sidebar_frame = Frame(
            Window(SidebarControl(self), wrap_lines=False),
            title="Online peers",
            width=Dimension(weight=30, min=26, max=40),
            height=Dimension(weight=1),
            style="",
        )
        self.chat_frame = Frame(
            Window(
                self._chat,
                wrap_lines=False,
                right_margins=[ScrollBar()],
            ),
            title="Chat",
            height=Dimension(weight=1),
            style="",
        )
        self._chat_window = self.chat_frame.body
        _live_frame_title(
            self.sidebar_frame,
            lambda: ("▸ " if self.focused_pane == "peers" else "") + self.sidebar_title,
        )
        _live_frame_title(
            self.chat_frame,
            lambda: ("▸ " if self.focused_pane == "chat" else "") + self.chat_title,
        )
        self.body = VSplit([self.sidebar_frame, self.chat_frame], height=Dimension(weight=1))
        self.prompt_window = Window(
            self._make_prompt_control(),
            dont_extend_width=True,
            height=1,
        )
        self.input = TextArea(
            multiline=False,
            height=1,
            accept_handler=self._accept,
            style="class:input",
            wrap_lines=False,
        )
        self.input_frame = Frame(
            VSplit([self.prompt_window, self.input]),
            style="class:pane.active",
        )

        def _on_transfer_bar_click(mouse_event):
            if mouse_event.event_type == MouseEventType.MOUSE_UP:
                self._toggle_transfer_popup()
                return None
            return NotImplemented

        transfer_ctrl = LiveTextControl(self._transfer_bar_fragments)
        transfer_ctrl.mouse_handler = _on_transfer_bar_click
        self.transfer_bar = Window(
            transfer_ctrl,
            height=Dimension.exact(1),
            align=HorizontalAlign.LEFT,
            style=lambda: "class:transfer.active" if self.focused_pane == "transfer" else "",
        )
        # Toast là một Float ở góc trên phải (đè lên khung chat), không chiếm
        # dòng trong layout — đúng kiểu thông báo nổi của Messenger.
        self.toast_window = Window(
            LiveTextControl(self._toast_fragments),
            align=HorizontalAlign.LEFT,
            style="class:toast",
        )
        self.toast_float = Float(
            content=Frame(self.toast_window, style="class:dialog"),
            top=5,           # nằm trong khung chat, dưới dòng tiêu đề
            right=3,
            width=58,
            height=self._toast_height,
            z_index=8,
        )
        self.suggest_window = Window(
            LiveTextControl(self._suggest_fragments), height=Dimension.exact(0)
        )
        self.root = HSplit(
            [self.header_frame, self.body, self.transfer_bar, self.suggest_window,
             self.input_frame]
        )
        self._attach_pane_mouse_handlers()
        self.float_container = FloatContainer(content=self.root, floats=[self.toast_float])
        # Đệm 1 cột bên phải: prompt_toolkit có lỗi khi vẽ ký tự ĐÚNG cột cuối
        # của terminal (nó in "\r" rồi ký tự -> xoá đầu dòng). Cửa sổ đệm này
        # giữ mọi viền khung ra khỏi cột đó.
        self._render_root = VSplit([self.float_container, Window(width=1)])

    # == tabs / status bar ==================================================
    def _clear_render_caches(self) -> None:
        """Xoá cache nội dung của các control trong board khi đổi tab.

        prompt_toolkit cache `UIContent`/fragment bằng `SimpleCache`, nội dung
        của ta đổi theo tab nên phải xoá, nếu không khung chat giữ nguyên pane
        cũ. KHÔNG gọi `renderer.reset()`: hàm đó thoát alternate screen + tắt
        mouse support giữa phiên (màn hình nháy, chuột chết tới lần vẽ sau).
        """
        for cache in (
            getattr(self._chat, "_content_cache", None),
            getattr(self._chat_window, "_ui_content_cache", None),
            getattr(getattr(self._chat_window, "content", None), "_content_cache", None),
        ):
            if cache is not None:
                cache.clear()
        self._chat_window.vertical_scroll = 0     # pane khác -> về đầu khung

    def set_tab(self, tab: str) -> None:
        """Đổi tab. Settings/Downloads là pane trong board — KHÔNG mở modal."""
        if not self._ui_thread():
            self._post(lambda: self.set_tab(tab))
            return
        if tab not in view.TAB_ORDER:
            return
        self.tab = tab
        self.settings_error = ""
        self._clear_render_caches()
        # Đặt tiêu đề ngay để khung hình kế tiếp đã đúng.
        self.chat_title = view.plain(view.title_for_grid(tab))
        # Đổi tab thì đóng các popup nổi (help / danh sách file).
        if self.modal:
            self.close_modal()
        if tab == view.TAB_HISTORY:
            self.reload_history()
        elif tab == view.TAB_SETTINGS:
            self.settings_values = settings.snapshot()
            self.settings_draft = dict(self.settings_values)
            self.settings_cursor = min(self.settings_cursor, len(self.settings_items()) - 1)
            self.settings_mode = "view"
        elif tab == view.TAB_DOWNLOADS:
            self.reload_downloads()
        self.focus_input()
        self._invalidate()

    def _tab_bar_fragments(self):
        return view.tab_fragments(self.tab)

    # == nav mode: phím điều hướng vs ô nhập liệu ===========================
    def _ui_thread(self) -> bool:
        return threading.current_thread() is threading.main_thread()

    def _post(self, callback) -> None:
        """Chạy `callback` trên UI thread (an toàn khi gọi từ thread mạng/lệnh)."""
        if self._ui_thread():
            callback()
            return
        app = self._app
        loop = getattr(app, "loop", None) if app is not None else None
        if loop is not None and loop.is_running():
            loop.call_soon_threadsafe(callback)
        else:
            callback()

    def _nav_allowed(self) -> bool:
        """True khi ↑↓/Tab/Space/Enter được phép điều hướng thay vì gõ chữ."""
        with state.lock:
            selecting = state.multi_mode
        if selecting or self.nav_mode:
            return True
        if settings.get("nav_mode") == "auto":
            return not self.input.text
        return False

    def set_nav_mode(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled != self.nav_mode:
            self.nav_mode = enabled
            self._invalidate()

    def _status_fragments(self):
        now = time.monotonic()
        if now - self._firewall_polled > 30:
            self._firewall_polled = now
            systeminfo.refresh_firewall()
        with state.lock:
            current = state.current
            selected = list(state.multi)
        peer = selected[0] if selected else current
        if peer != self._signal_peer:
            self._signal_peer = peer
            systeminfo.refresh_signal(peer, force=True)
        elif peer is not None:
            systeminfo.refresh_signal(peer)
        return view.status_fragments(
            firewall=systeminfo.firewall_text(),
            signal=systeminfo.signal_text(peer),
            broadcast=self.broadcast.text(),
        )

    def _prompt_fragments(self):
        with state.lock:
            selecting = state.multi_mode
        return [("class:prompt", view.prompt_text(
            tab=self.tab, nav_mode=self._nav_allowed(), multi_mode=selecting))]

    # -- gợi ý lệnh khi gõ "/" ---------------------------------------------
    def _suggesting(self) -> bool:
        """Đang gõ tên lệnh (bắt đầu bằng "/" và chưa có tham số)."""
        text = self.input.text
        return text.startswith("/") and " " not in text

    def _command_matches(self) -> list[tuple[str, str]]:
        """Các lệnh khớp tiền tố đang gõ: [(/tên, mô tả ngắn)]."""
        try:
            from . import commands
        except ImportError:                       # chạy `py src/lanchat.py`
            import commands
        prefix = self.input.text.strip().lower()
        return [
            (name, description)
            for name, (_usage, description, _handler) in commands.COMMANDS.items()
            if name.startswith(prefix)
        ]

    def _suggest_fragments(self):
        matches = self._command_matches()
        if not matches:
            return [("class:dim", "  ↳ không có lệnh phù hợp — /help xem tất cả")]
        fragments = [("class:dim", "  ↳ ")]
        for position, (name, description) in enumerate(matches[:4]):
            if position:
                fragments.append(("class:dim", "  ·  "))
            fragments.append(("class:accent", name))
            fragments.append(("class:dim", " " + view.truncate(description, 26)))
        return fragments

    def _make_tab_control(self):
        ctrl = LiveTextControl(self._tab_bar_fragments)

        def _on_tab_click(mouse_event):
            if mouse_event.event_type != MouseEventType.MOUSE_UP:
                return NotImplemented
            x = mouse_event.position.x
            width = max(40, self._chat.width + 28)
            compact = width < 78
            titles = {
                view.TAB_CHAT: "1.Chat" if compact else "1. Chat",
                view.TAB_HISTORY: "2.Hist" if compact else "2. History",
                view.TAB_SETTINGS: "3.Set" if compact else "3. Settings",
                view.TAB_DOWNLOADS: "4.DL" if compact else "4. Downloads",
            }
            cur_x = 1
            for tab in view.TAB_ORDER:
                is_act = tab == self.tab
                label = f" ▸ {titles[tab]} " if (is_act and not compact) else f" {titles[tab]} "
                end_x = cur_x + len(label)
                if cur_x <= x < end_x:
                    self.set_tab(tab)
                    self._invalidate()
                    return None
                cur_x = end_x + (1 if compact else 2)
            return None

        ctrl.mouse_handler = _on_tab_click
        return ctrl

    def _make_prompt_control(self):
        ctrl = LiveTextControl(self._prompt_fragments)

        def _on_prompt_click(mouse_event):
            if mouse_event.event_type == MouseEventType.MOUSE_UP:
                self.focus_input()
                return None
            return NotImplemented

        ctrl.mouse_handler = _on_prompt_click
        return ctrl

    def _attach_pane_mouse_handlers(self) -> None:
        # Sidebar: click chọn peer (hoặc tick multi-peer) + cuộn chuột
        sidebar_ctrl = getattr(getattr(self, "sidebar_window", None), "content", None)
        if sidebar_ctrl is not None:
            orig_sb_mouse = getattr(sidebar_ctrl, "mouse_handler", None)

            def _on_sidebar_mouse(mouse_event):
                if mouse_event.event_type == MouseEventType.SCROLL_UP:
                    self._set_focus_pane("peers")
                    if hasattr(self, "_move_sidebar"):
                        self._move_sidebar(-1)
                    return None
                if mouse_event.event_type == MouseEventType.SCROLL_DOWN:
                    self._set_focus_pane("peers")
                    if hasattr(self, "_move_sidebar"):
                        self._move_sidebar(1)
                    return None
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self._set_focus_pane("peers")
                    rows = self._visible_peers() if hasattr(self, "_visible_peers") else view.peer_rows()
                    if rows:
                        show_prev = settings.get("show_preview") if hasattr(settings, "get") else True
                        block_h = 3 if show_prev else 2
                        idx = max(0, min(len(rows) - 1, mouse_event.position.y // block_h))
                        self.sidebar_cursor = rows[idx].key
                        with state.lock:
                            is_multi = state.multi_mode
                        if is_multi and hasattr(self, "_toggle_sidebar_peer"):
                            self._toggle_sidebar_peer()
                        elif hasattr(self, "_activate_sidebar_peer"):
                            self._activate_sidebar_peer()
                    self._invalidate()
                    return None
                return orig_sb_mouse(mouse_event) if callable(orig_sb_mouse) else NotImplemented

            sidebar_ctrl.mouse_handler = _on_sidebar_mouse

        # Chat / Main grid: click focus pane + chọn dòng Settings/Downloads
        chat_ctrl = getattr(getattr(self, "chat_window", None), "content", None)
        if chat_ctrl is not None:
            orig_chat_mouse = getattr(chat_ctrl, "mouse_handler", None)

            def _on_chat_mouse(mouse_event):
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self._set_focus_pane("chat")
                    if self.tab == view.TAB_DOWNLOADS and hasattr(self, "downloads_rows") and self.downloads_rows:
                        idx = max(0, min(len(self.downloads_rows) - 1, mouse_event.position.y - 2))
                        self.downloads_cursor = idx
                    self._invalidate()
                return orig_chat_mouse(mouse_event) if callable(orig_chat_mouse) else NotImplemented

            chat_ctrl.mouse_handler = _on_chat_mouse

        # Input buffer window: click là focus ngay vào ô gõ
        input_ctrl = getattr(getattr(self, "input_window", None), "content", None)
        if input_ctrl is not None:
            orig_in_mouse = getattr(input_ctrl, "mouse_handler", None)

            def _on_input_mouse(mouse_event):
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self.focus_input()
                return orig_in_mouse(mouse_event) if callable(orig_in_mouse) else NotImplemented

            input_ctrl.mouse_handler = _on_input_mouse

        # Keybar đáy (nếu có): click mở F1 Help hoặc đóng modal
        kb_ctrl = getattr(getattr(self, "key_bar", None), "content", None)
        if kb_ctrl is not None:
            def _on_kb_mouse(mouse_event):
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    if self.modal:
                        self.close_modal()
                    else:
                        self.open_help()
                    return None
                return NotImplemented

            kb_ctrl.mouse_handler = _on_kb_mouse

    def _transfer_bar_fragments(self):
        rows = view.transfer_rows(self.model.transfers())
        return view.bar_fragments(
            rows,
            width=max(40, self._chat.width),
            open_popup=self.transfer_popup_open,
            focused=(self.focused_pane == "transfer"),
        )

    def _toggle_transfer_popup(self) -> None:
        self.transfer_popup_open = not self.transfer_popup_open
        if self.transfer_popup_open:
            self.transfer_cursor = 0
            self.modal = "transfer"
            self._layout_modal()
            self.focus_input()       # focus thật sự nằm ở ô nhập; phím do filter modal xử lý
        elif self.modal == "transfer":
            self.close_modal()          # close_modal() tự trả focus về ô nhập
        self._invalidate()

    def _toast_height(self):
        """Float cần số nguyên, không phải Dimension: đúng số dòng toast (+2 viền)."""
        alive = len(self.alive_toasts())
        return alive + 2 if alive else 0

    def _toast_fragments(self):
        # Mỗi toast một dòng (FormattedText không tự xuống dòng giữa các fragment).
        fragments = []
        for position, toast in enumerate(self.alive_toasts()):
            if position:
                fragments.append(("class:toast", "\n"))
            fragments.append(
                ("class:toast", " " + view.truncate(f"{toast.icon} {toast.text}", 52) + " ")
            )
        return FormattedText(fragments)

    # == model change =======================================================
    def _on_model_change(self, pin: bool) -> None:
        if pin and self.tab == view.TAB_CHAT:
            self._chat.scroll_back = 0
        self._invalidate()

    def _sync_frame_styles(self) -> None:
        if hasattr(self, "sidebar_frame"):
            self.sidebar_frame.container.style = (
                "class:pane.active" if self.focused_pane == "peers" else ""
            )
            self.chat_frame.container.style = (
                "class:pane.active" if self.focused_pane == "chat" else ""
            )
            self.input_frame.container.style = (
                "class:pane.active" if self.focused_pane == "input" else ""
            )

    def focus_input(self) -> None:
        """Trả focus về ô nhập liệu chính (KHÔNG tắt nav mode)."""
        self.focused_pane = "input"
        self._sync_frame_styles()
        app = self._app
        if app is None:
            return
        try:
            app.layout.focus(self.input)
        except (ValueError, RuntimeError):
            pass

    def _set_focus_pane(self, pane: str) -> None:
        if pane == "transfer" and not self.model.transfers():
            return
        if pane == "peers" and self.tab != view.TAB_CHAT:
            pane = "chat"
        self.focused_pane = pane
        self._sync_frame_styles()
        app = self._app
        if app is not None:
            try:
                if pane == "input":
                    app.layout.focus(self.input)
                else:
                    app.layout.focus(self._chat_window)
            except (ValueError, RuntimeError):
                pass
        self._invalidate()

    def _navigate_pane(self, direction: str) -> None:
        """Điều hướng focus 2 chiều bằng Ctrl + Arrow: peers | chat | input | transfer."""
        has_transfer = bool(self.model.transfers())
        cur = self.focused_pane
        if direction == "left":
            if cur == "chat" and self.tab == view.TAB_CHAT:
                self._set_focus_pane("peers")
        elif direction == "right":
            if cur == "peers":
                self._set_focus_pane("chat")
        elif direction == "up":
            if cur == "transfer":
                self._set_focus_pane("input")
            elif cur == "input":
                self._set_focus_pane("chat")
        elif direction == "down":
            if cur in ("peers", "chat"):
                self._set_focus_pane("input")
            elif cur == "input" and has_transfer:
                self._set_focus_pane("transfer")

    def _invalidate(self) -> None:
        app = self._app
        if app is None:
            return
        loop = getattr(app, "loop", None)
        try:
            if loop is not None and loop.is_running():
                loop.call_soon_threadsafe(app.invalidate)
            else:
                app.invalidate()
        except RuntimeError:
            pass

    # == nhập lệnh ==========================================================
    def _accept(self, buffer) -> bool:
        text = buffer.text
        buffer.reset()
        if not text.strip():
            return False
        threading.Thread(
            target=self._run_line, args=(text.strip(),), daemon=True, name="ui-command"
        ).start()
        return False

    def _run_line(self, text: str) -> None:
        try:
            self.on_line(text)
        except Exception as exc:  # lỗi lệnh không được làm sập UI
            self.model.add_log(Entry("error", _now(), text=f"Lỗi không mong đợi: {exc}"))
        if state.shutdown.is_set():
            self._exit()

    def _exit(self) -> None:
        app = self._app
        if app is None:
            return
        try:
            app.loop.call_soon_threadsafe(app.exit)
        except RuntimeError:
            pass

    # == trước mỗi lần vẽ ===================================================
    def _before_render(self, *args) -> None:
        if self._app is None:
            return
        self._apply_theme_if_changed()
        if self._sync_state is not None:
            self._sync_state()                 # nạp tin backend đã lưu khi chat đóng
        self.refresh_rows()
        online = sum(1 for row in self.sidebar_rows if row.online)
        checked = len(_selected_keys())
        title = f"Online peers ({online})"
        if checked:
            title += f" · chọn {checked}"
        if self.tab == view.TAB_HISTORY:
            title = f"Peers · {len(self.history_rows)} trong lịch sử"
        # Tiêu đề Frame đi qua `Template` (HTML-escape) và bị cắt nếu quá dài,
        # nên dùng chuỗi thuần, ngắn — gợi ý phím đã có ở footer/dòng trạng thái.
        self.sidebar_title = view.plain(title)
        chat_title = view.title_for_grid(self.tab)
        if self.tab == view.TAB_CHAT and self._chat.scroll_back:
            chat_title += f" · ▲{self._chat.scroll_back}"
        self.chat_title = view.plain(chat_title)
        with state.lock:
            selecting = state.multi_mode
        # Gợi ý lệnh: 1 dòng khi đang gõ "/...", ẩn khi không cần.
        self.suggest_window.height = Dimension.exact(1 if self._suggesting() else 0)
        # Thanh truyền file chỉ chiếm một dòng khi thật sự có file -> trả lại
        # dòng đó cho khung chat khi không có gì đang truyền.
        self.transfer_bar.height = Dimension.exact(1 if self.model.transfers() else 0)
        self._detect_presence()
        if self.modal:
            self._layout_modal()

    def _apply_theme_if_changed(self) -> None:
        """Settings đổi theme/bong bóng -> áp ngay, không cần khởi động lại."""
        app = self._app
        if app is None:
            return
        theme_name = settings.get("theme")
        style = (theme_name, settings.get("bubble_style") == "minimal")
        if getattr(self, "_last_style_key", None) == style:
            return
        self._last_style_key = style
        app.style = Style.from_dict(
            theme.style_dict(theme_name, {"minimal": style[1]})
        )

    def _detect_presence(self) -> None:
        """Peer mới online / offline -> toast (theo Settings `notify_presence`)."""
        with state.lock:
            online = {key for key, info in state.peers.items() if info.get("status")}
            names = {key: info.get("name", "?") for key, info in state.peers.items()}
            away = state.me.get("status") == "away"
        if not self._seen_online:
            self._seen_online = set(online)
            return
        appeared = online - self._seen_online
        vanished = self._seen_online - online
        self._seen_online = set(online) | (self._seen_online & online)
        if away or not settings.get("notify_presence") or not settings.get("toast"):
            return
        for key in list(appeared)[:2]:
            self.push_toast(f"{names.get(key, '?')} đã online", icon="👤")
        for key in list(vanished)[:2]:
            known = storage.known_name(storage.key_for(key))
            if known:
                self.push_toast(f"{known} đã offline", icon="⚪")

    # == pane / modal --------------------------------------------------------
    def open_settings_pane(self) -> None:
        """Mở Settings trong board chính (không che header)."""
        self.settings_values = settings.snapshot()
        self.settings_draft = dict(self.settings_values)
        self.settings_mode = "view"
        self.settings_error = ""
        self.set_tab(view.TAB_SETTINGS)

    def close_modal(self) -> None:
        self.modal = ""
        self.float_container.floats = [self.toast_float]
        self.focus_input()
        self._invalidate()

    def show_help(self, rows, title: str = "Commands") -> None:
        """Mở popup /help. Có thể được gọi từ thread lệnh -> xếp về UI thread."""
        if not self._ui_thread():
            self._post(lambda: self.show_help(rows, title))
            return
        self.model.help_rows = list(rows)
        self.model.help_title = title
        self.modal = "help"
        self._layout_modal()
        # Help KHÔNG có widget focus được: phím đóng popup do binding `Keys.Any`
        # với filter `in_help` xử lý, nên focus vẫn giữ ở ô nhập.
        self.focus_input()
        self._invalidate()

    def hide_help(self) -> None:
        if self.modal == "help":
            self.close_modal()
        else:
            self.focus_input()

    def delete_history(self) -> None:
        """Xoá lịch sử của peer đang tick (/multi) hoặc peer đang chọn.

        Không xoá file đã tải; chỉ xoá lịch sử tin + metadata peer trong
        `.chat_data/history.json`.
        """
        with state.lock:
            targets = set(state.multi)
            current = state.current
        if not targets and current is not None:
            targets = {current}
        if not targets and self.tab == view.TAB_HISTORY and self.history_rows:
            index = max(0, min(self.history_cursor, len(self.history_rows) - 1))
            targets = {self.history_rows[index]["key"]}
        if not targets:
            self.model.add_log(Entry("warn", _now(),
                                     text="Chưa chọn peer nào để xoá lịch sử"))
            self._invalidate()
            return
        removed = 0
        names = []
        for key in targets:
            removed += storage.delete_peer(storage.key_for(key))
            self.model.drop_chat(key)
            names.append(_peer_label(key))
            with state.lock:
                state.unread.pop(key, None)
                state.multi.discard(key)
                if state.current == key:
                    state.current = None
        self.model.add_log(Entry(
            "notice", _now(),
            text=f"Đã xoá lịch sử {len(names)} peer ({', '.join(names)}) — {removed} tin",
        ))
        self.refresh_rows()
        self._invalidate()

    def show_logs(self) -> None:
        """Về tab Chat với khung System Logs (log khởi động + sự kiện mạng)."""
        self.set_tab(view.TAB_CHAT)
        self._chat.scroll_back = 0
        self._invalidate()

    def _layout_modal(self) -> None:
        # Popup nổi trong suốt (không backdrop): /help và danh sách file (F7).
        # Vẫn thấy nội dung phía sau, không che màn hình.
        builders = {
            "help": self._help_modal,
            "transfer": self._transfer_modal,
        }
        builder = builders.get(self.modal)
        if builder:
            self.float_container.floats = [self.toast_float, builder()]
        else:
            self.float_container.floats = [self.toast_float]

    def _center(self, width: int, height: int) -> tuple[int, int, int, int]:
        cols, rows = 80, 24
        if self._app is not None and getattr(self._app, "output", None) is not None:
            try:
                sz = self._app.output.get_size()
                cols, rows = max(24, sz.columns), max(10, sz.rows)
            except Exception:
                pass
        w = max(22, min(width, cols - 4))
        h = max(6, min(height, rows - 3))
        top = max(1, (rows - h) // 2)
        left = max(1, (cols - w) // 2)
        return w, h, top, left
    def _float(self, frame, width, height, top, left) -> Float:
        return Float(
            content=frame,
            top=top,
            left=left,
            width=width,
            height=height,
            z_index=10,
        )


    # -- /help --------------------------------------------------------------
    def _help_modal(self) -> Float:
        rows = self.model.help_rows
        footer_rows = 1
        width, height, top, left = self._center(78, len(rows) + footer_rows + 3)
        body = HSplit(
            [
                Window(
                    FormattedTextControl(self._help_fragments(rows)),
                    wrap_lines=True,
                ),
                Window(
                    FormattedTextControl([("class:dialog.footer", _HELP_FOOTER)]),
                    height=1,
                    align=HorizontalAlign.CENTER,
                ),
            ]
        )
        frame = Frame(
            body,
            title=self.model.help_title,
            style="class:dialog",
        )
        return self._float(frame, width, height, top, left)


    @staticmethod
    def _help_fragments(rows) -> FormattedText:
        fragments = []
        for usage, description in rows:
            fragments.append(("class:accent", f"  {usage}"))
            fragments.append(("", " " * max(2, 28 - len(usage)) + description + "\n"))
        return FormattedText(fragments)

    # -- Settings -----------------------------------------------------------
    def settings_pages(self) -> list[tuple[str, list[dict]]]:
            return [
                ("1. Hiển thị", [
                    {"label": "Tên hiển thị", "key": "name", "kind": "text"},
                    {"label": "Bảng màu", "key": "theme", "kind": "choice",
                     "options": list(theme.THEMES), "describe": theme.label},
                    {"label": "Kiểu bong bóng", "key": "bubble_style", "kind": "choice",
                     "options": list(settings.BUBBLE_STYLES),
                     "describe": lambda v: settings.BUBBLE_STYLES.get(v, v)},
                    {"label": "Dấu thời gian", "key": "show_timestamps", "kind": "bool"},
                    {"label": "Xem trước tin ở sidebar", "key": "show_preview", "kind": "bool"},
                ]),
                ("2. Thông báo", [
                    {"label": "Toast trong ứng dụng", "key": "toast", "kind": "bool"},
                    {"label": "Âm báo", "key": "sound", "kind": "bool"},
                    {"label": "Peer online/offline", "key": "notify_presence", "kind": "bool"},
                    {"label": "Thông báo desktop (OS)", "key": "desktop_notify", "kind": "bool"},
                ]),
                ("3. Lưu trữ & File", [
                    {"label": "Thư mục tải về", "key": "downloads_dir", "kind": "text"},
                    {"label": "Thư mục con theo peer", "key": "per_peer_dirs", "kind": "bool"},
                    {"label": "Tự động lưu lịch sử", "key": "auto_save_history", "kind": "bool"},
                    {"label": "Xóa toàn bộ lịch sử cục bộ", "action": "clear_history", "kind": "action"},
                    {"label": "Mở thư mục tải về", "action": "open_downloads", "kind": "action"},
                ]),
                ("4. Phím tắt & Broadcast", [
                    {"label": "Điều hướng bằng phím", "key": "nav_mode", "kind": "choice",
                     "options": list(settings.NAV_MODES),
                     "describe": lambda v: settings.NAV_MODES.get(v, v)},
                    {"label": "Chu kỳ tự reload Broadcast (giây)", "key": "broadcast_interval", "kind": "number"},
                    {"label": "Kiểu thanh đếm ngược Broadcast", "key": "broadcast_bar_style", "kind": "choice",
                     "options": list(settings.BROADCAST_BAR_STYLES),
                     "describe": lambda v: settings.BROADCAST_BAR_STYLES.get(v, v)},
                {
                    "key": "broadcast_decimals",
                    "label": "  └─ Số chữ số thập phân",
                    "kind": "choice",
                    "options": [0, 1, 2, 3],
                    "visible_if": ("broadcast_bar_style", "text"),
                },
                {
                    "key": "ui_fps",
                    "label": "Tốc độ khung hình (FPS)",
                    "kind": "choice",
                    "options": list(settings.UI_FPS_CHOICES),
                },
                {
                    "key": "show_fps",
                    "label": "Hiển thị FPS trên Header",
                    "kind": "choice",
                    "options": [True, False],
                },
                    {"label": "Mở /downloads", "key": "key_downloads", "kind": "key"},
                    {"label": "Mở Settings", "key": "key_settings", "kind": "key"},
                    {"label": "Mở History", "key": "key_history", "kind": "key"},
                ]),
            ]
        
    def settings_items(self) -> list:
        pages = self.settings_pages()
        self.settings_page = max(0, min(self.settings_page, len(pages) - 1))
        return pages[self.settings_page][1]

    def _settings_display(self, item) -> str:
        kind = item.get("kind")
        if kind == "action":
            return "→"
        key = item["key"]
        value = self.settings_draft.get(key, settings.get(key))
        if key == "name":
            text_value = str(value or settings.get("name") or "?")
            with state.lock:
                live = state.me.get("name")
            return text_value + (" *" if live and text_value != live else "")
        if kind == "bool":
            return "Bật" if value else "Tắt"
        if kind == "choice":
            describe = item.get("describe")
            return str(describe(value) if describe else value)
        if kind == "key":
            return str(value) if value else "(tắt)"
        return str(value)

    # -- Downloads ----------------------------------------------------------
    def open_downloads(self, peer: str = "") -> None:
        """Mở Downloads như một tab trong board chính (Ctrl+J / `/downloads`)."""
        if not self._ui_thread():
            self._post(lambda: self.open_downloads(peer))
            return
        self.downloads_filter = (peer or "all").strip() or "all"
        self.reload_downloads()
        self.downloads_cursor = 0
        self.set_tab(view.TAB_DOWNLOADS)

    def reload_downloads(self) -> None:
        root = settings.downloads_dir()
        rows = []
        for item in storage.transfers():
            path = Path(item["path"]) if item.get("path") else None
            rows.append(
                {
                    "file": item.get("file") or "?",
                    "direction": item.get("direction", "in"),
                    "peer": item.get("peer_name") or item.get("peer") or "peer",
                    "size": int(item.get("size") or 0),
                    "status": item.get("status", ""),
                    "path": path,
                    "exists": bool(path and path.exists()),
                    "folder": str(path.parent) if path else str(root),
                    "updated": item.get("updated") or 0,
                }
            )
        rows.sort(key=lambda row: row["updated"], reverse=True)
        if self.downloads_filter.lower() not in ("", "all"):
            wanted = self.downloads_filter.casefold()
            rows = [row for row in rows if (row["peer"] or "").casefold() == wanted]
        self.downloads_rows = rows

    def downloads_open_selected(self, open_file: bool = False) -> None:
        rows = self.downloads_rows
        if not rows:
            return
        row = rows[max(0, min(self.downloads_cursor, len(rows) - 1))]
        target = row["path"] if open_file and row.get("path") and row["exists"] else Path(row["folder"])
        if not systeminfo.open_path(target):
            self.model.add_log(
                Entry("warn", _now(), text=f"Không mở được {target} bằng ứng dụng mặc định")
            )
        self._invalidate()

    # -- popup thanh truyền file -------------------------------------------
    def _transfer_modal(self) -> Float:
        rows = view.transfer_rows(self.model.transfers())
        width, height, top, left = self._center(82, min(18, max(7, len(rows) + 4)))

        def content(inner_width: int):
            return view.transfer_popup_lines(rows, inner_width, cursor=self.transfer_cursor)

        body = HSplit(
            [
                Window(LinesControl(content)),
                Window(
                    FormattedTextControl(
                        [("class:dialog.footer", "↑↓ chọn · Enter mở thư mục · O mở file · C ẩn thanh · Esc/F7 đóng")]
                    ),
                    height=1,
                    align=HorizontalAlign.CENTER,
                ),
            ]
        )
        frame = Frame(
            body,
            title="File đang & vừa truyền trong phiên",
            style="class:dialog",
        )
        return self._float(frame, width, height, top, left)


    def _transfer_open_selected(self, open_file: bool = False) -> None:
        rows = view.transfer_rows(self.model.transfers())
        if not rows:
            systeminfo.open_path(settings.downloads_dir())
            return
        row = rows[max(0, min(self.transfer_cursor, len(rows) - 1))]
        target = settings.downloads_dir()
        for item in storage.transfers():
            if (item.get("id") or item.get("file")) == row.id and item.get("path"):
                p = Path(item["path"])
                if p.exists():
                    target = p if open_file else p.parent
                break
        if not systeminfo.open_path(target):
            self.model.add_log(
                Entry("warn", _now(), text=f"Không mở được {target} bằng ứng dụng mặc định")
            )

    # == Settings: hành vi ==================================================
    def settings_activate(self, direction: int) -> None:
        items = self.settings_items()
        if not items:
            return
        index = max(0, min(self.settings_cursor, len(items) - 1))
        item = items[index]
        kind = item.get("kind")
        if kind in (None, "section"):
            return
        if kind == "action":
            self.settings_action(item.get("action", ""))
            return
        key = item["key"]
        if kind == "bool":
            self.settings_draft[key] = not bool(self.settings_draft.get(key, settings.get(key)))
        elif kind == "choice":
            options = item["options"]
            try:
                position = options.index(self.settings_draft.get(key))
            except ValueError:
                position = 0
            self.settings_draft[key] = options[(position + direction) % len(options)]
            if key == "ui_fps" and getattr(self, "_app", None) is not None:
                try:
                    _fps = int(self.settings_draft["ui_fps"])
                    if _fps > 0:
                        self._app.refresh_interval = 1.0 / _fps
                except Exception:
                    pass
            if key in ("ui_fps", "show_fps"):
                self._invalidate()
        elif kind == "key":
            choices = list(settings.KEYBIND_CHOICES)
            try:
                position = choices.index(self.settings_draft.get(key, ""))
            except ValueError:
                position = 0
            self.settings_draft[key] = choices[(position + direction) % len(choices)]
        elif kind == "text":
            if self.settings_mode == "edit":
                return
            self.settings_mode = "edit"
            self.settings_edit_text = str(self.settings_draft.get(key, settings.get(key)) or "")
        elif kind in ("text", "number"):
            if self.settings_mode == "edit":
                return
            self.settings_mode = "edit"
            self.settings_edit_text = str(self.settings_draft.get(key, settings.get(key)) or "")
        self.settings_error = ""
        self.apply_preview_settings()
        self._invalidate()

    def apply_preview_settings(self) -> None:
        """Xem trước ngay theme/bong bóng/timestamp/sidebar (chưa ghi file)."""
        draft = self.settings_draft
        app = self._app
        if app is not None:
            app.style = Style.from_dict(
                theme.style_dict(
                    draft.get("theme") or settings.get("theme"),
                    {"minimal": (draft.get("bubble_style") or settings.get("bubble_style")) == "minimal"},
                )
            )
        self.refresh_rows()
        self._invalidate()

    def settings_commit_edit(self) -> None:
        items = self.settings_items()
        item = items[max(0, min(self.settings_cursor, len(items) - 1))]
        key = item["key"]
        value = self.settings_edit_text.strip()
        if key == "name":
            if not value:
                self.settings_error = "Tên hiển thị không được rỗng"
                return
            if "|" in value or "\n" in value or len(value) > config.NAME_MAX:
                self.settings_error = f"Tên tối đa {config.NAME_MAX} ký tự và không chứa '|'"
                return
            self.settings_draft["name"] = value
        elif key == "downloads_dir":
            if not value:
                self.settings_error = "Đường dẫn không được rỗng"
                return
            self.settings_draft["downloads_dir"] = value
        elif key == "broadcast_interval":
            if not value.isdigit() or int(value) < 1 or int(value) > 60:
                self.settings_error = "Nhập số giây từ 1 đến 60"
                return
            self.settings_draft["broadcast_interval"] = int(value)
        self.settings_mode = "view"
        self.settings_error = ""
        self.apply_preview_settings()
        self._invalidate()

    def settings_action(self, action: str) -> None:
        if action == "clear_history":
            storage.clear_all()
            self.model._chats.clear()
            self.model.clear_logs()
            self.model.add_log(Entry("notice", _now(), text="Đã xóa toàn bộ lịch sử cục bộ"))
            self.settings_error = "Đã xóa lịch sử + metadata truyền file"
            self._chat.scroll_back = 0
            self.refresh_rows()
            self._invalidate()
        elif action == "open_downloads":
            if systeminfo.open_path(settings.downloads_dir()):
                self.settings_error = f"Đang mở {settings.downloads_dir()}…"
            else:
                self.settings_error = "Không mở được thư mục bằng ứng dụng mặc định"
            self._invalidate()

    def close_settings(self, apply: bool = True) -> None:
        if apply:
            values = {
                key: value
                for key, value in self.settings_draft.items()
                if key not in ("name", "tcp_port", "udp_port")
            }
            changed = settings.set_many(values)
            name = self.settings_draft.get("name")
            rename = bool(name) and name != settings.get("name")
            if rename:
                settings.set("name", name)
                self._dispatch("rename", name)
            settings.save()
            self.settings_values = settings.snapshot()
            self.settings_draft = dict(self.settings_values)
            if "ui_fps" in changed and getattr(self, "_app", None) is not None:
                try:
                    fps = int(settings.get("ui_fps") or 0)
                    if fps > 0:
                        self._app.refresh_interval = 1.0 / fps
                except Exception:
                    pass
            self.apply_preview_settings()
            self._invalidate()
            self.model.add_log(
                Entry("notice", _now(), text="Đã lưu cài đặt (áp dụng ngay, không cần khởi động lại)")
            )
        else:
            self.settings_draft = dict(self.settings_values)
            self.apply_preview_settings()
        self.settings_mode = "view"
        self.settings_edit_text = ""
        self.set_tab(view.TAB_CHAT)
    # == key bindings =======================================================
    def _build_keys(self) -> None:
        """Toàn bộ phím tắt.

        Chế độ điều hướng (nav mode) tách hẳn "gõ chữ" khỏi "điều hướng":
        - `Ctrl+B` bật/tắt nav mode — và CHỈ Ctrl+B tắt được: gõ phím, đổi tab,
          mở chat... đều không làm tắt nav mode;
        - khi bật: ↑↓ chọn peer, Tab chuyển peer, Space tick (chỉ trong /multi),
          Enter mở chat, Del xoá lịch sử, Esc đóng pane;
        - khi tắt: mọi phím về ô nhập như bình thường.
        Settings `nav_mode="auto"` khôi phục quy ước cũ (ô nhập rỗng = điều hướng).
        """
        bindings = KeyBindings()
        tab = lambda name: Condition(lambda: self.tab == name)          # noqa: E731
        in_settings = tab(view.TAB_SETTINGS)
        in_downloads = tab(view.TAB_DOWNLOADS)
        in_history = tab(view.TAB_HISTORY)
        in_chat = tab(view.TAB_CHAT)
        in_transfer = Condition(lambda: self.modal == "transfer")
        in_help = Condition(lambda: self.modal == "help")
        any_modal = Condition(lambda: bool(self.modal))
        editing = Condition(lambda: self.settings_mode == "edit" and self.tab == view.TAB_SETTINGS)
        # Phím điều hướng chỉ có hiệu lực trong nav mode (hoặc chế độ "auto").
        nav_on = Condition(self._nav_allowed)
        navigating = ~any_modal & ~editing & nav_on

        # --- nav mode: CHỈ Ctrl+B bật/tắt, và nav mode "dính" ------------------
        # Gõ phím / đổi tab / mở chat không tắt nav mode; muốn gõ chữ thì Ctrl+B.
        @bindings.add("c-b", filter=~any_modal & ~editing, is_global=True)
        def _nav_toggle(event):
            del event
            self.set_nav_mode(not self._nav_allowed())

        # --- Settings (pane) -----------------------------------------------
        @bindings.add("escape", filter=in_settings & editing, is_global=True, eager=True)
        def _settings_edit_escape(event):
            del event
            self.settings_mode = "view"
            self.settings_error = ""
            self._invalidate()

        @bindings.add("escape", filter=in_settings & ~editing & navigating, eager=True)
        def _settings_escape(event):
            del event
            self.close_settings(apply=False)         
            # Esc = Hủy thay đổi & về Chat (Ctrl+S để lưu)       
            # lưu + về tab Chat

        @bindings.add("up", filter=in_settings & ~editing & navigating)
        def _settings_up(event):
            del event
            self.settings_cursor = max(0, self.settings_cursor - 1)
            self.settings_error = ""
            self._invalidate()

        @bindings.add("down", filter=in_settings & ~editing & navigating)
        def _settings_down(event):
            del event
            self.settings_cursor = min(len(self.settings_items()) - 1, self.settings_cursor + 1)
            self.settings_error = ""
            self._invalidate()

        @bindings.add("enter", filter=in_settings & ~editing & navigating)
        def _settings_enter(event):
            del event
            self.settings_activate(+1)

        @bindings.add("right", filter=in_settings & ~editing & navigating)
        def _settings_right(event):
            del event
            pages = self.settings_pages()
            self.settings_page = (self.settings_page + 1) % len(pages)
            self.settings_cursor = 0
            self.settings_error = ""
            self._invalidate()

        @bindings.add("left", filter=in_settings & ~editing & navigating)
        def _settings_left(event):
            del event
            pages = self.settings_pages()
            self.settings_page = (self.settings_page - 1) % len(pages)
            self.settings_cursor = 0
            self.settings_error = ""
            self._invalidate()

        @bindings.add(" ", filter=in_settings & ~editing & navigating)
        def _settings_space(event):
            del event
            self.settings_activate(+1)

        @bindings.add("tab", filter=~any_modal & ~editing & in_settings)
        def _settings_tab(event):
            del event
            if not self._nav_allowed():
                return                   # Tab không bật nav mode nữa (dùng Ctrl+B)
            self.settings_cursor = min(len(self.settings_items()) - 1,
                                       self.settings_cursor + 1)
            self.settings_error = ""
            self._invalidate()

        @bindings.add("c-s", filter=in_settings)
        def _settings_save(event):
            del event
            self.close_settings(apply=True)

        @bindings.add("c-z", filter=in_settings & ~editing & navigating)
        def _settings_revert(event):
            del event
            self.settings_draft = dict(self.settings_values)
            self.settings_mode = "view"
            self.settings_error = "Đã hoàn tác thay đổi chưa lưu"
            self.apply_preview_settings()

        @bindings.add(Keys.Any, filter=editing, is_global=True, eager=True)
        def _settings_type(event):
            key, data = event.key_sequence[0].key, event.key_sequence[0].data
            if key == Keys.Enter:
                self.settings_commit_edit()
                return
            if key == Keys.Backspace:
                self.settings_edit_text = self.settings_edit_text[:-1]
            elif key == Keys.Escape:
                self.settings_mode = "view"
            elif key == Keys.ControlC:
                state.shutdown.set()
                event.app.exit()
            elif data and data.isprintable():
                self.settings_edit_text += data
            self._invalidate()

        # --- Downloads (pane) ----------------------------------------------
        @bindings.add("escape", filter=in_downloads & navigating, eager=True)
        def _downloads_escape(event):
            del event
            self.set_tab(view.TAB_CHAT)

        @bindings.add("up", filter=in_downloads & navigating)
        @bindings.add("down", filter=in_downloads & navigating)
        def _downloads_move(event):
            step = -1 if event.key_sequence[0].key == Keys.Up else 1
            if self.downloads_rows:
                self.downloads_cursor = max(
                    0, min(len(self.downloads_rows) - 1, self.downloads_cursor + step)
                )
            self._invalidate()

        # Enter của ô nhập liệu phải là GỬI LỆNH; chỉ mở thư mục trong nav mode.
        @bindings.add("enter", filter=in_downloads & navigating)
        def _downloads_enter(event):
            del event
            self.downloads_open_selected()

        @bindings.add("o", filter=in_downloads & navigating)
        def _downloads_open_file(event):
            del event
            self.downloads_open_selected(open_file=True)

        @bindings.add("tab", filter=~any_modal & ~editing & in_downloads)
        def _downloads_filter(event):
            del event
            if not self._nav_allowed():
                return                   # Tab không bật nav mode nữa (dùng Ctrl+B)
            filters = ["all"] + sorted({row["peer"] for row in self.downloads_rows})
            try:
                index = [f.casefold() for f in filters].index(self.downloads_filter.casefold())
            except ValueError:
                index = 0
            self.downloads_filter = filters[(index + 1) % len(filters)]
            self.reload_downloads()
            self.downloads_cursor = 0
            self._invalidate()

        # --- popup truyền file --------------------------------------------
        @bindings.add("f7", filter=~editing, is_global=True)
        def _transfer_toggle(event):
            del event
            self._toggle_transfer_popup()

        @bindings.add("up", filter=in_transfer, eager=True)
        @bindings.add("down", filter=in_transfer, eager=True)
        def _transfer_move(event):
            rows = view.transfer_rows(self.model.transfers())
            if rows:
                step = -1 if event.key_sequence[0].key == Keys.Up else 1
                self.transfer_cursor = max(0, min(len(rows) - 1, self.transfer_cursor + step))
                self._invalidate()

        @bindings.add("o", filter=in_transfer, eager=True)
        def _transfer_open_file(event):
            del event
            self._transfer_open_selected(open_file=True)
            self._toggle_transfer_popup()
            self.focus_input()

        @bindings.add("c", filter=in_transfer, eager=True)
        @bindings.add("delete", filter=in_transfer, eager=True)
        def _transfer_clear(event):
            del event
            self.model.clear_transfers()
            if self.transfer_popup_open:
                self._toggle_transfer_popup()
            self.focus_input()

        @bindings.add("escape", filter=in_transfer, eager=True)
        @bindings.add("enter", filter=in_transfer, eager=True)
        def _transfer_key(event):
            pressed_enter = event.key_sequence[0].key == Keys.Enter
            if pressed_enter:
                self._transfer_open_selected(open_file=False)
            self._toggle_transfer_popup()
            self.focus_input()

        # --- Ctrl + Arrow: điều hướng toàn bộ các ô trên giao diện ----------
        pane_focused = Condition(lambda: self.focused_pane != "input")
        can_pane_nav = ~any_modal & ~editing

        @bindings.add("c-up", filter=can_pane_nav, is_global=True, eager=True)
        def _pane_nav_up(event):
            del event
            self._navigate_pane("up")

        @bindings.add("c-down", filter=can_pane_nav, is_global=True, eager=True)
        def _pane_nav_down(event):
            del event
            self._navigate_pane("down")

        @bindings.add("c-left", filter=can_pane_nav, is_global=True, eager=True)
        def _pane_nav_left(event):
            del event
            self._navigate_pane("left")

        @bindings.add("c-right", filter=can_pane_nav, is_global=True, eager=True)
        def _pane_nav_right(event):
            del event
            self._navigate_pane("right")

        @bindings.add("escape", filter=can_pane_nav & pane_focused, eager=True)
        def _pane_escape(event):
            del event
            self._set_focus_pane("input")

        @bindings.add("up", filter=can_pane_nav & pane_focused, eager=True)
        @bindings.add("down", filter=can_pane_nav & pane_focused, eager=True)
        def _pane_up_down(event):
            step = -1 if event.key_sequence[0].key == Keys.Up else 1
            if self.focused_pane == "peers":
                self.move_cursor(step)
            elif self.focused_pane == "chat":
                if self.tab == view.TAB_HISTORY:
                    self.history_cursor = max(0, min(len(self.history_rows) - 1, self.history_cursor + step))
                    self._chat.scroll_back = 0
                elif self.tab == view.TAB_SETTINGS and self.settings_mode == "view":
                    self.settings_cursor = max(0, min(len(self.settings_items()) - 1, self.settings_cursor + step))
                    self.settings_error = ""
                elif self.tab == view.TAB_DOWNLOADS and self.downloads_rows:
                    self.downloads_cursor = max(0, min(len(self.downloads_rows) - 1, self.downloads_cursor + step))
                else:
                    self._chat.scroll(-step * 2)
                self._invalidate()

        @bindings.add("left", filter=can_pane_nav & pane_focused & in_settings, eager=True)
        @bindings.add("right", filter=can_pane_nav & pane_focused & in_settings, eager=True)
        def _pane_settings_lr(event):
            if self.settings_mode != "view":
                return
            step = -1 if event.key_sequence[0].key == Keys.Left else 1
            pages = self.settings_pages()
            self.settings_page = (self.settings_page + step) % len(pages)
            self.settings_cursor = 0
            self.settings_error = ""
            self._invalidate()

        @bindings.add("enter", filter=can_pane_nav & pane_focused, eager=True)
        def _pane_enter(event):
            del event
            if self.focused_pane == "peers":
                if self.sidebar_cursor is not None:
                    self.activate_row(self.sidebar_cursor)
                self._set_focus_pane("input")
            elif self.focused_pane == "transfer":
                self._toggle_transfer_popup()
            elif self.focused_pane == "chat":
                if self.tab == view.TAB_SETTINGS and self.settings_mode == "view":
                    self.settings_activate(+1)
                elif self.tab == view.TAB_DOWNLOADS:
                    self.downloads_open_selected()
                elif self.tab == view.TAB_HISTORY and self.history_rows:
                    row = self.history_rows[max(0, min(self.history_cursor, len(self.history_rows) - 1))]
                    self.set_tab(view.TAB_CHAT)
                    self._dispatch("open_history", row["key"])
                    self._set_focus_pane("input")

        @bindings.add("c", filter=can_pane_nav & Condition(lambda: self.focused_pane == "transfer"), eager=True)
        def _pane_transfer_clear(event):
            del event
            self.model.clear_transfers()
            self._set_focus_pane("input")

        # --- help: phím bất kỳ để đóng ------------------------------------
        # Ctrl+C đã có binding riêng (thoát hẳn) đứng sau, nên ở đây chỉ đóng.
        @bindings.add(Keys.Any, filter=in_help, is_global=True)
        def _dismiss_help(event):
            del event
            self.hide_help()

        # --- phím chung ----------------------------------------------------
        @bindings.add(Keys.ControlC, is_global=True)
        def _quit(event):
            state.shutdown.set()
            event.app.exit()

        @bindings.add("f1", is_global=True)
        @bindings.add("c-1", is_global=True)
        def _tab_chat(event):
            del event
            self.set_tab(view.TAB_CHAT)

        @bindings.add("f2", is_global=True)
        def _tab_history(event):
            del event
            self.set_tab(view.TAB_HISTORY)

        @bindings.add("f3", is_global=True)
        @bindings.add("c-p", is_global=True)
        def _tab_settings(event):
            del event
            self.open_settings_pane()

        @bindings.add("f4", is_global=True)
        @bindings.add("c-j", is_global=True)
        def _tab_downloads(event):
            del event
            self.open_downloads()

        @bindings.add("c-k", is_global=True)
        def _clear_input(event):
            del event
            self.input.buffer.reset()
            self.focus_input()
            self._invalidate()

        # --- điều hướng sidebar / lịch sử ----------------------------------
        # Chỉ nắm ↑↓ khi con trỏ KHÔNG ở ô nhập liệu (nếu không, không sửa
        # được dòng đang gõ bằng phím mũi tên).
        # Pane Settings/Downloads tự xử lý ↑↓/Enter/Tab (xem mục trên). Nếu ở
        # đây cũng nhận thì `matches[-1]` của prompt_toolkit sẽ nuốt mất phím.
        not_pane = Condition(lambda: self.tab not in (view.TAB_SETTINGS, view.TAB_DOWNLOADS))
        sidebar_nav = navigating & not_pane

        @bindings.add("up", filter=sidebar_nav, is_global=True, eager=True)
        def _cursor_up(event):
            del event
            if self.tab == view.TAB_HISTORY:
                self.history_cursor = max(0, self.history_cursor - 1)
                self._chat.scroll_back = 0
                self._invalidate()
            elif self.tab == view.TAB_CHAT:
                self.move_cursor(-1)

        @bindings.add("down", filter=sidebar_nav, is_global=True, eager=True)
        def _cursor_down(event):
            del event
            if self.tab == view.TAB_HISTORY:
                self.history_cursor = min(len(self.history_rows) - 1, self.history_cursor + 1)
                self._chat.scroll_back = 0
                self._invalidate()
            elif self.tab == view.TAB_CHAT:
                self.move_cursor(+1)

        @bindings.add("enter", filter=navigating & (in_history | in_chat), is_global=True)
        def _enter(event):
            del event
            with state.lock:
                selecting = state.multi_mode
            if selecting and self.tab == view.TAB_CHAT:
                with state.lock:
                    state.multi_mode = False
                    count = len(state.multi)
                self.model.add_log(Entry(
                    "notice", _now(),
                    text=f"Đã chọn {count} peer — gửi tin để gửi cho cả nhóm",
                ))
                self._invalidate()
                return
            if self.tab == view.TAB_HISTORY:
                if self.history_rows:
                    row = self.history_rows[
                        max(0, min(self.history_cursor, len(self.history_rows) - 1))
                    ]
                    self.set_tab(view.TAB_CHAT)          # <--- CHỈ THÊM DÒNG NÀY
                    self._dispatch("open_history", row["key"])
                self.focus_input()
                return
            if self.sidebar_cursor is not None:
                self.activate_row(self.sidebar_cursor)
            self.focus_input()

        @bindings.add(" ", filter=navigating & in_chat, eager=True)
        def _tick(event):
            del event
            with state.lock:
                selecting = state.multi_mode
            if selecting and self.sidebar_cursor is not None:
                self.toggle_multi(self.sidebar_cursor)
            # Không ở /multi: Space không tick ai, và KHÔNG tắt nav mode.

        @bindings.add("tab", filter=~any_modal & ~editing & in_chat, eager=True)
        def _next_row(event):
            del event
            if not self._nav_allowed():
                return                   # Tab không bật nav mode nữa (dùng Ctrl+B)
            self.move_cursor(+1)

        @bindings.add("s-tab", filter=~any_modal & ~editing & in_chat, eager=True)
        def _prev_row(event):
            del event
            if not self._nav_allowed():
                return
            self.move_cursor(-1)

        @bindings.add("delete", filter=navigating & (in_chat | in_history))
        def _delete(event):
            del event
            self.delete_history()

        # --- cuộn khung chat ----------------------------------------------
        @bindings.add("pageup", filter=~editing, is_global=True)
        def _scroll_up(event):
            del event
            self._chat.scroll(max(3, self._chat.height // 2))
            self._invalidate()

        @bindings.add("pagedown", filter=~editing, is_global=True)
        def _scroll_down(event):
            del event
            self._chat.scroll(-max(3, self._chat.height // 2))
            self._invalidate()

        @bindings.add("escape", "up", filter=navigating, is_global=True)
        def _alt_up(event):
            del event
            self._chat.scroll(1)
            self._invalidate()

        @bindings.add("escape", "down", filter=navigating, is_global=True)
        def _alt_down(event):
            del event
            self._chat.scroll(-1)
            self._invalidate()

        self._bindings = bindings
        self.sidebar_keys = KeyBindings()

    # == vòng đời ==========================================================
    def style(self) -> Style:
        return Style.from_dict(
            theme.style_dict(
                settings.get("theme"),
                {"minimal": settings.get("bubble_style") == "minimal"},
            )
        )

    def create_application(self, input=None, output=None) -> Application:
        """Dựng Application (tách riêng để test bơm được input/output giả)."""
        application = Application(
            layout=Layout(self._render_root),
            key_bindings=self._bindings,
            style=self.style(),
            include_default_pygments_style=False,
            full_screen=True,
            # Chuột: chỉ để con lăn cuộn khung chat; không có handler click nào.
            mouse_support=True,
            refresh_interval=1 / settings.get("ui_fps"),
            before_render=self._before_render,
            input=input,
            output=output,
        )
        # Esc là phím đơn nhưng cũng là byte đầu của chuỗi điều khiển (mũi tên),
        # nên prompt_toolkit chờ `ttimeoutlen` (mặc định 0.5s) mới dám nhận.
        # Hạ xuống 0.15s để Esc (bật nav mode) phản hồi ngay; terminal hiện đại
        # gửi trọn một chuỗi escape trong một lần đọc nên vẫn tách đúng.
        application.ttimeoutlen = 0.15
        return application

    def run(self, input=None, output=None, pre_run=None) -> None:
        application = self.create_application(input=input, output=output)
        self._app = application
        try:
            application.layout.focus(self.input)
            application.run(pre_run=pre_run)
        finally:
            self._app = None

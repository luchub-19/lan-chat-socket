"""
Giao diện full-screen — owner: Vũ.

Dựng layout bằng prompt_toolkit (không thêm dependency mới):

    ┌─ LAN CHAT · peer-to-peer ────────────────────────────────────┐
    │ Vũ ● online · TCP :5000 · UDP :9999                          │
    │ /list · /chat <tên|số> · /send <file> · /leave · /help · /quit│
    ├─ Online peers (1) ───────┬─ Chat với Tuấn ───────────────────┤
    │ ● Tuấn                  │ ╭─ Tuấn · 21:02 ────────────────╮  │
    │   10.33.89.8:5000       │ │ alo ông                      │  │
    │                         │ ╰──────────────────────────────╯  │
    │                         │          ╭─ Vũ · 21:02 ───────╮   │
    │                         │          │ ừ, thấy rồi        │   │
    │                         │          ╰────────────────────╯   │
    ├─────────────────────────┴───────────────────────────────────┤
    │ [Tuấn] > gõ tin nhắn…                                       │
    └─────────────────────────────────────────────────────────────┘

File này CHỈ hiển thị. Nó đọc `state` (peers, current, unread, me) để vẽ và
nhận sự kiện từ `ui.py`; không mở socket, không sửa state.

Thread-safety: backend gọi ui.* từ thread khác, nên mọi thay đổi đi qua
ChatModel (có lock) rồi `app.invalidate()` được schedule vào event loop.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from prompt_toolkit.application import Application
from prompt_toolkit.data_structures import Size
from prompt_toolkit.filters import Condition
from prompt_toolkit.formatted_text import FormattedText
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
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import Frame, TextArea

try:
    from .. import state
except ImportError:  # chạy `py src/lanchat.py` -> src/ nằm trên sys.path
    import state

# ------------------------------------------------------- Design tokens ----
STYLE = Style.from_dict(
    {
        "frame.border": "#475569",
        "frame.label": "bold #94a3b8",
        "accent": "bold #22c55e",
        "notice": "#38bdf8",
        "warn": "#f59e0b",
        "error": "#ef4444",
        "muted": "#94a3b8",
        "dim": "#64748b",
        "prompt": "bold #22c55e",
        "input": "#f1f5f9",
        "bubble.in.border": "#475569",
        "bubble.out.border": "#22c55e",
        "bubble.in.label": "bold #38bdf8",
        "bubble.out.label": "bold #22c55e",
        "bubble.in.text": "#e2e8f0",
        "bubble.out.text": "#dcfce7",
        "sidebar.active": "bold #22c55e",
        "sidebar.online": "#22c55e",
        "sidebar.away": "#f59e0b",
        "sidebar.addr": "#64748b",
        "dialog": "bg:#0f172a #e2e8f0",
        "dialog.footer": "#94a3b8",
        "progress": "#38bdf8",
        "progress.done": "bold #22c55e",
    }
)

_HELP_FOOTER = "Nhấn phím bất kỳ để quay lại chat…"
_MAX_ENTRIES = 400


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


class ChatModel:
    """Kho dữ liệu cho khung phải: lịch sử từng peer + system log + tiến độ file."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._chats: dict = {}                  # peer_key -> [Entry] (bong bóng)
        self._logs: list[Entry] = []            # system log chung
        self._transfers: dict[str, Entry] = {}  # tên file -> dòng tiến độ
        self.help_rows: list[tuple[str, str]] = []
        self.help_visible = False
        self.on_change = None                   # callable(pin: bool) do TuiApp gắn

    # -- lịch sử chat riêng từng peer --
    def add_chat(self, key, entry: Entry, pin: bool = True) -> None:
        with self._lock:
            history = self._chats.setdefault(key, [])
            history.append(entry)
            if len(history) > _MAX_ENTRIES:
                del history[: len(history) - _MAX_ENTRIES]
        self._notify(pin=pin)

    def chat_for(self, key) -> list[Entry]:
        with self._lock:
            return list(self._chats.get(key, []))

    # -- system log chung --
    def add_log(self, entry: Entry) -> None:
        with self._lock:
            self._logs.append(entry)
            if len(self._logs) > _MAX_ENTRIES:
                del self._logs[: len(self._logs) - _MAX_ENTRIES]
        self._notify(pin=True)

    def logs(self) -> list[Entry]:
        with self._lock:
            return list(self._logs)

    # -- tiến độ file: hiện ở đáy khung phải trong cả 2 chế độ --
    def add_progress(self, name: str, done: int, total: int) -> None:
        done = min(done, total)
        with self._lock:
            entry = self._transfers.get(name)
            if entry is None:
                self._transfers[name] = Entry(
                    "progress", _now(), name=name, done=done, total=total
                )
            else:
                entry.done, entry.total, entry.ts = done, total, _now()
        self._notify(pin=False)

    def transfers(self) -> list[Entry]:
        with self._lock:
            return list(self._transfers.values())

    def _notify(self, pin: bool) -> None:
        callback = self.on_change
        if callback is not None:
            callback(pin)


# ------------------------------------------------------------ Vẽ bong bóng ----
def _wrap(text: str, width: int) -> list[str]:
    """Ngắt dòng theo từ (và cắt từ quá dài), giữ nguyên các dòng trống."""
    if width < 8:
        width = 8
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph:
            lines.append("")
            continue
        current = ""
        for word in paragraph.split(" "):
            candidate = word if not current else current + " " + word
            if len(candidate) <= width:
                current = candidate
                continue
            if current:
                lines.append(current)
            while len(word) > width:
                lines.append(word[:width])
                word = word[width:]
            current = word
        lines.append(current)
    return lines or [""]


def _bubble(entry: Entry, width: int) -> list[FormattedText]:
    """Bong bóng tin nhắn: trái = peer, phải = mình (Messenger style)."""
    outgoing = entry.mine
    border = "class:bubble.out.border" if outgoing else "class:bubble.in.border"
    label = "class:bubble.out.label" if outgoing else "class:bubble.in.label"
    text_style = "class:bubble.out.text" if outgoing else "class:bubble.in.text"

    max_width = max(24, min(width - 2, int(width * 0.72)))
    header = f"{entry.name} · {entry.ts}" if entry.ts else entry.name
    bubble_w = max(len(header) + 6, min(max_width, max(len(line) for line in _wrap(entry.text, max_width - 4)) + 4))
    bubble_w = max(20, min(bubble_w, width - 1))
    inner = bubble_w - 4

    indent = " " * max(0, width - bubble_w) if outgoing else ""
    rows: list[FormattedText] = []
    dashes = max(1, bubble_w - len(header) - 5)
    rows.append(
        FormattedText(
            [
                ("", indent),
                (border, "╭─"),
                (label, f" {header} "),
                (border, "─" * dashes + "╮"),
            ]
        )
    )
    wrapped: list[str] = []
    for paragraph in entry.text.split("\n"):
        wrapped.extend(_wrap(paragraph, inner))
    for line in wrapped:
        rows.append(
            FormattedText(
                [
                    ("", indent),
                    (border, "│ "),
                    (text_style, line.ljust(inner)),
                    (border, " │"),
                ]
            )
        )
    rows.append(
        FormattedText(
            [("", indent), (border, "╰" + "─" * (bubble_w - 2) + "╯")]
        )
    )
    return rows


def _notice_line(entry: Entry) -> FormattedText:
    style = {
        "notice": "class:notice",
        "warn": "class:warn",
        "error": "class:error",
        "history": "class:muted",
    }.get(entry.kind, "class:muted")
    marker = "!" if entry.kind in ("warn", "error") else "·"
    stamp = f"{entry.ts} " if entry.ts else ""
    return FormattedText(
        [("class:dim", f"  {stamp}"), (style, f"{marker} {entry.text}")]
    )


def _progress_line(entry: Entry) -> FormattedText:
    total = max(1, entry.total)
    step = min(10, entry.done * 10 // total)
    bar = "█" * step + "░" * (10 - step)
    percent = f"{step * 10:3d}%"
    done = entry.done >= total
    tail = "  xong" if done else ""
    return FormattedText(
        [
            ("class:dim", f"  {entry.ts} "),
            ("class:progress", f"⇅ {entry.name} "),
            ("class:progress", f"[{bar}] "),
            ("class:progress.done" if done else "class:progress", percent + tail),
        ]
    )


def build_chat_lines(entries: list[Entry], width: int) -> list[FormattedText]:
    """Lịch sử chat của một peer: chỉ bong bóng tin nhắn."""
    lines: list[FormattedText] = [FormattedText([])]
    for entry in entries:
        lines.extend(_bubble(entry, width))
    return lines


def build_system_lines(logs: list[Entry]) -> list[FormattedText]:
    """System log chung: các thông báo online/offline, lỗi, trạng thái gửi file."""
    if not logs:
        return [FormattedText([("class:dim", "  (chưa có hoạt động nào)")])]
    return [_notice_line(entry) for entry in logs]


def _placeholder_lines(name: str, width: int, height: int) -> list[FormattedText]:
    """Khung chat trống: dòng gợi ý mờ ở giữa khung."""
    text = f"Bắt đầu cuộc trò chuyện với {name}…"
    if len(text) > width - 2:
        text = text[: width - 3] + "…"
    pad = max(0, (height - 1) // 2)
    left = max(0, (width - len(text)) // 2)
    return [FormattedText([])] * pad + [
        FormattedText([("", " " * left), ("class:muted", text)])
    ]


def _sidebar_rows() -> list[tuple]:
    """Peer thật (gộp các IP của cùng một máy), sắp theo tên."""
    with state.lock:
        current = state.current
        raw = [(key, dict(info)) for key, info in state.peers.items()]
        unread = dict(state.unread)
    unique = {}
    for key, info in raw:
        identity = (info["name"].casefold(), key[1])
        known = unique.get(identity)
        if known is None or info["last_seen"] > known[1]["last_seen"]:
            unique[identity] = (key, info)
    rows = sorted(unique.values(), key=lambda item: (item[1]["name"].casefold(), item[0]))
    return [(key, info, current == key, unread.get(key, 0)) for key, info in rows]


def sidebar_fragments() -> FormattedText:
    rows = _sidebar_rows()
    if not rows:
        return FormattedText(
            [
                ("class:muted", "  Chưa thấy ai online.\n"),
                ("class:dim", "  Chờ 3 giây hoặc kiểm tra\n"),
                ("class:dim", "  Wi-Fi / Firewall.\n"),
            ]
        )
    fragments = []
    for index, (key, info, active, unread) in enumerate(rows, start=1):
        dot = "●" if info["status"] == "online" else "●"
        status_style = "class:sidebar.online" if info["status"] == "online" else "class:sidebar.away"
        mark = "▸ " if active else "  "
        name_style = "class:sidebar.active" if active else "class:muted"
        fragments.append(("class:dim", f"{mark}{index}."))
        fragments.append((name_style, f" {info['name']}"))
        if unread:
            fragments.append(("class:warn", f" ({unread} tin nhắn mới)"))
        fragments.append(("", "\n"))
        fragments.append(("", f"      {dot} "))
        fragments.append((status_style, f"{info['status']}"))
        fragments.append(("class:sidebar.addr", f"  {key[0]}:{key[1]}"))
        fragments.append(("", "\n"))
    return FormattedText(fragments)


def _header_fragments() -> FormattedText:
    with state.lock:
        name = state.me["name"] or "?"
        status = state.me["status"]
        port = state.me["port"]
        udp_port = state.me["udp_port"]
    status_style = "class:accent" if status == "online" else "class:warn"
    return FormattedText(
        [
            ("class:accent", f" {name} "),
            (status_style, f"● {status}"),
            ("class:dim", "   ·   "),
            ("class:muted", f"TCP :{port}"),
            ("class:dim", "   ·   "),
            ("class:muted", f"UDP :{udp_port}"),
        ]
    )


def _hint_fragments() -> FormattedText:
    parts = ["/list", "/chat <tên|số>", "/send <file>", "/leave", "/help", "/quit"]
    fragments = []
    for index, command in enumerate(parts):
        if index:
            fragments.append(("class:dim", "  ·  "))
        fragments.append(("class:accent", command))
    return FormattedText(fragments)


def _prompt_text() -> str:
    with state.lock:
        current = state.current
        name = None
        if current is not None:
            name = state.peers.get(current, {}).get("name") or state.connections.get(
                current, {}
            ).get("name")
    return f"[{name}] > " if name else "> "


# ---------------------------------------------------------------- Control ----
class ChatControl(UIControl):
    """Khung chat: tự tính bề rộng, bong bóng, cuộn về cuối khi có tin mới."""

    def __init__(self, model: ChatModel) -> None:
        self.model = model
        self.scroll_back = 0
        self.height = 10

    def is_focusable(self) -> bool:
        return False

    def scroll(self, delta: int) -> None:
        self.scroll_back = max(0, self.scroll_back + delta)

    def create_content(self, width: int, height: int) -> UIContent:
        width = max(width, 12)
        self.height = max(height, 1)
        with state.lock:
            current = state.current
            peer_name = None
            if current is not None:
                peer_name = state.peers.get(current, {}).get("name") or state.connections.get(
                    current, {}
                ).get("name")
        if current is None:
            lines = build_system_lines(self.model.logs())          # System Logs
        else:
            entries = self.model.chat_for(current)
            if entries:
                lines = build_chat_lines(entries, width)           # lịch sử của peer
            else:
                lines = _placeholder_lines(peer_name or "peer", width, self.height)
        transfers = self.model.transfers()
        if transfers:
            lines = lines + [FormattedText([])] + [
                _progress_line(entry) for entry in transfers
            ]
        max_back = max(0, len(lines) - self.height)
        self.scroll_back = min(self.scroll_back, max_back)
        start = max(0, len(lines) - self.height - self.scroll_back)
        visible = lines[start : start + self.height]
        if len(visible) < self.height:
            visible += [FormattedText([])] * (self.height - len(visible))
        return UIContent(get_line=lambda index: visible[index], line_count=len(visible))


def _help_fragments(rows: list[tuple[str, str]]) -> FormattedText:
    fragments = []
    for usage, description in rows:
        fragments.append(("class:accent", f"  {usage}"))
        fragments.append(("", " " * max(2, 24 - len(usage)) + description + "\n"))
    return FormattedText(fragments)


# -------------------------------------------------------------------- App ----
class TuiApp:
    """Bọc prompt_toolkit Application quanh ChatModel."""

    def __init__(self, on_line, sync_state=None) -> None:
        self.on_line = on_line
        self._sync_state = sync_state
        self.model = ChatModel()
        self.model.on_change = self._on_model_change
        self._app: Application | None = None
        self._chat = ChatControl(self.model)
        self._build_layout()
        self._build_keys()

    # -- layout ---------------------------------------------------------
    def _build_layout(self) -> None:
        self.header_frame = Frame(
            HSplit(
                [
                    Window(FormattedTextControl(_header_fragments), height=Dimension.exact(1)),
                    Window(FormattedTextControl(_hint_fragments), height=Dimension.exact(1)),
                ]
            ),
            title="LAN CHAT · peer-to-peer",
        )
        self.sidebar_frame = Frame(
            Window(FormattedTextControl(sidebar_fragments), wrap_lines=False),
            title="Online peers",
            width=Dimension(weight=27, min=24, max=34),
        )
        self.chat_frame = Frame(
            Window(self._chat, wrap_lines=False),
            title="Chat",
        )
        self.body = VSplit([self.sidebar_frame, self.chat_frame], height=Dimension(weight=1))
        self.prompt_window = Window(
            FormattedTextControl(_prompt_text), width=Dimension.exact(12), height=1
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
        )
        self.root = HSplit(
            [
                self.header_frame,
                self.body,
                self.input_frame,
            ]
        )
        self.float_container = FloatContainer(content=self.root, floats=[])

    def _build_keys(self) -> None:
        bindings = KeyBindings()
        modal_open = Condition(lambda: self.model.help_visible)

        @bindings.add(Keys.Any, filter=modal_open, is_global=True)
        def _dismiss_modal(event) -> None:
            if event.key_sequence[0].key == Keys.ControlC:
                state.shutdown.set()
                event.app.exit()
                return
            self.hide_help()

        @bindings.add(Keys.ControlC, is_global=True)
        def _quit(event) -> None:
            state.shutdown.set()
            event.app.exit()

        @bindings.add("pageup")
        def _scroll_up(event) -> None:
            self._chat.scroll(self._chat.height // 2)
            self._invalidate()

        @bindings.add("pagedown")
        def _scroll_down(event) -> None:
            self._chat.scroll(-(self._chat.height // 2))
            self._invalidate()

        self._bindings = bindings

    # -- modal ----------------------------------------------------------
    def show_help(self, rows: list[tuple[str, str]]) -> None:
        self.model.help_rows = rows
        self.model.help_visible = True
        self._layout_modal()
        self._invalidate()

    def hide_help(self) -> None:
        if not self.model.help_visible:
            return
        self.model.help_visible = False
        self.float_container.floats = []
        app = self._app
        if app is not None:
            app.layout.focus(self.input)
        self._invalidate()

    def _layout_modal(self) -> None:
        if not self.model.help_visible:
            self.float_container.floats = []
            return
        rows = self.model.help_rows
        size = self._app.output.get_size() if self._app is not None else Size(24, 80)
        width = min(74, max(52, size.columns - 6))
        height = len(rows) + 4
        top = max(0, (size.rows - height) // 2)
        left = max(0, (size.columns - width) // 2)
        body = HSplit(
            [
                Window(
                    FormattedTextControl(_help_fragments(rows)),
                    height=Dimension.exact(len(rows) + 1),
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
            title="Commands",
            width=Dimension.exact(width),
            height=Dimension.exact(height),
            style="class:dialog",
        )
        self.float_container.floats = [
            Float(
                content=frame,
                top=top,
                left=left,
                width=width,
                height=height,
                z_index=10,
            )
        ]

    # -- vòng lặp ------------------------------------------------------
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
            self.model.add(Entry("error", _now(), text=f"Lỗi không mong đợi: {exc}"))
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

    def _on_model_change(self, pin: bool) -> None:
        if pin:
            self._chat.scroll_back = 0
        self._invalidate()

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

    def _before_render(self, *args) -> None:
        if self._app is None:
            return
        if self._sync_state is not None:
            self._sync_state()                 # nạp tin backend đã lưu khi chat đóng
        rows = _sidebar_rows()
        self.sidebar_frame.title = f"Online peers ({len(rows)})"
        prompt = _prompt_text()
        with state.lock:
            current = state.current
            peer_name = None
            if current is not None:
                peer_name = state.peers.get(current, {}).get("name") or state.connections.get(
                    current, {}
                ).get("name")
        self.chat_frame.title = (
            f"Chat với {peer_name}"
            if peer_name
            else "System Logs · Chưa chọn ai (/chat <tên|số>)"
        )
        self.prompt_window.width = Dimension.exact(min(34, len(prompt)))
        if self.model.help_visible:
            self._layout_modal()

    def run(self, input=None, output=None) -> None:
        application = Application(
            layout=Layout(self.float_container),
            key_bindings=self._bindings,
            style=STYLE,
            include_default_pygments_style=False,
            full_screen=True,
            refresh_interval=0.5,
            before_render=self._before_render,
            input=input,
            output=output,
        )
        self._app = application
        try:
            application.layout.focus(self.input)
            application.run()
        finally:
            self._app = None

"""
Facade trình bày thuần của TUI — owner: Vũ.

Toàn bộ logic dựng thành phần giao diện đã được tách gọn vào `src/UI/components/`
(`header.py`, `sidebar.py`, `chat_view.py`, `transfer_bar.py`, `keybar.py`).
File này giữ nguyên toàn bộ chữ ký hàm công khai để đảm bảo tương thích ngược
100% với `tui.py`, `ui.py` và bộ kiểm thử.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

try:
    from .. import state, storage
    from .components.chat_view import (
        bubble,
        empty_chat_lines,
        notice_line,
        progress_line,
        wrap_text as _wrap,
    )
    from .components.header import (
        TAB_CHAT,
        TAB_DOWNLOADS,
        TAB_HISTORY,
        TAB_ORDER,
        TAB_SETTINGS,
        TAB_TITLES,
        status_fragments,
        tab_fragments,
    )
    from .components.keybar import keybar_fragments
    from .components.sidebar import (
        PeerRow,
        offline_rows,
        peer_rows,
        sidebar_blocks,
        sidebar_lines,
    )
    from .components.transfer_bar import (
        TransferRow,
        bar_fragments,
        transfer_popup_lines,
        transfer_rows,
    )
except ImportError:
    import state
    import storage
    from UI.components.chat_view import (  # type: ignore[no-redef]
        bubble,
        empty_chat_lines,
        notice_line,
        progress_line,
        wrap_text as _wrap,
    )
    from UI.components.header import (  # type: ignore[no-redef]
        TAB_CHAT,
        TAB_DOWNLOADS,
        TAB_HISTORY,
        TAB_ORDER,
        TAB_SETTINGS,
        TAB_TITLES,
        status_fragments,
        tab_fragments,
    )
    from UI.components.keybar import keybar_fragments  # type: ignore[no-redef]
    from UI.components.sidebar import (  # type: ignore[no-redef]
        PeerRow,
        offline_rows,
        peer_rows,
        sidebar_blocks,
        sidebar_lines,
    )
    from UI.components.transfer_bar import (  # type: ignore[no-redef]
        TransferRow,
        bar_fragments,
        transfer_popup_lines,
        transfer_rows,
    )


def clock(stamp: float | None = None) -> str:
    return time.strftime("%H:%M", time.localtime(stamp) if stamp else None)


def human_size(nbytes: float) -> str:
    value = float(max(0, int(nbytes or 0)))
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "B":
                return f"{value:.0f} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def when(stamp: float) -> str:
    if not stamp:
        return "?"
    now = time.localtime()
    then = time.localtime(stamp)
    if (now.tm_year, now.tm_yday) == (then.tm_year, then.tm_yday):
        return "hôm nay " + time.strftime("%H:%M", then)
    yesterday = time.localtime(time.time() - 86400)
    if (then.tm_year, then.tm_yday) == (yesterday.tm_year, yesterday.tm_yday):
        return "hôm qua " + time.strftime("%H:%M", then)
    return time.strftime("%d/%m %H:%M", then)


def truncate(text: str, width: int) -> str:
    text = " ".join((text or "").split())
    if width <= 1:
        return "…"[:width]
    if len(text) <= width:
        return text
    return text[: width - 1] + "…"


def fit(text: str, width: int) -> str:
    if width <= 0:
        return ""
    return truncate(text, width).ljust(width) if len(text) > width else text.ljust(width)


def _peer_name(key, fallback: str = "") -> str:
    with state.lock:
        info = state.peers.get(key)
        if info and info.get("name"):
            return info["name"]
        entry = state.connections.get(key)
        if entry and entry.get("name"):
            return entry["name"]
    return fallback or storage.known_name(storage.key_for(key))


def _storage_key(key) -> str:
    return key if isinstance(key, str) else storage.key_for(key)


@dataclass
class Toast:
    text: str
    icon: str = "💬"
    stamp: float = field(default_factory=time.monotonic)

    def alive(self, ttl: float = 4.5) -> bool:
        return time.monotonic() - self.stamp < ttl


def scrollbar_lines(total: int, height: int, offset: int, width: int = 1,
                    *, thumb: str = "█", track: str = "░") -> list:
    height = max(1, height)
    if total <= 0:
        return [("class:dim", " " * width)] * height
    thumb_size = max(1, round(height * min(height, total) / total))
    max_top = max(0, total - height)
    top = 0 if max_top == 0 else round(offset * (height - thumb_size) / max_top)
    top = max(0, min(top, height - thumb_size))
    lines = []
    for index in range(height):
        if top <= index < top + thumb_size:
            lines.append(("class:accent", (thumb * width)[:width]))
        else:
            lines.append(("class:dim", (track * width)[:width]))
    return lines


def recipient_list() -> list:
    with state.lock:
        selected = sorted(state.multi, key=lambda key: (str(key[0]), key[1]))
    return [(_peer_name(key, key[0]), key) for key in selected]


def prompt_text(*, tab: str = TAB_CHAT, nav_mode: bool = False,
                multi_mode: bool = False) -> str:
    text = _prompt_base(tab=tab)
    if multi_mode:
        return f"MULTI {text}"
    return f"NAV {text}" if nav_mode else text


def _prompt_base(*, tab: str) -> str:
    if tab == TAB_HISTORY:
        return "[History] > "
    if tab == TAB_SETTINGS:
        return "[Settings] > "
    if tab == TAB_DOWNLOADS:
        return "[Downloads] > "
    recipients = recipient_list()
    if len(recipients) >= 2:
        return ",".join(f"[{name}]" for name, _key in recipients) + " > "
    if len(recipients) == 1:
        return f"[{recipients[0][0]}] > "
    with state.lock:
        current = state.current
    if current is not None:
        return f"[{_peer_name(current, '?')}] > "
    return "> "


def plain(text: str) -> str:
    text = (text or "").replace("&", "va").replace("<", "(").replace(">", ")")
    return text[:56]


def title_for_grid(tab: str) -> str:
    if tab == TAB_HISTORY:
        return "History · mọi peer (↑↓ chọn)"
    if tab == TAB_SETTINGS:
        return "Settings — .chat_data/config.json"
    if tab == TAB_DOWNLOADS:
        return "Downloads · file đã gửi / đã nhận"
    with state.lock:
        selected = list(state.multi)
        current = state.current
    names = [_peer_name(key) for key in selected]
    if len(names) >= 2:
        return "Multi-Peer · " + ", ".join(names)
    if current is not None:
        name = storage.display_name(storage.key_for(current), _peer_name(current))
        return f"Chat với {name}"
    return "System Logs · Chưa chọn ai"


__all__ = [
    "TAB_CHAT",
    "TAB_HISTORY",
    "TAB_SETTINGS",
    "TAB_DOWNLOADS",
    "TAB_ORDER",
    "TAB_TITLES",
    "PeerRow",
    "TransferRow",
    "Toast",
    "clock",
    "human_size",
    "when",
    "truncate",
    "fit",
    "tab_fragments",
    "status_fragments",
    "peer_rows",
    "offline_rows",
    "sidebar_blocks",
    "sidebar_lines",
    "bubble",
    "empty_chat_lines",
    "notice_line",
    "progress_line",
    "transfer_rows",
    "bar_fragments",
    "transfer_popup_lines",
    "scrollbar_lines",
    "recipient_list",
    "prompt_text",
    "plain",
    "title_for_grid",
    "keybar_fragments",
]

"""
Bảng màu (design tokens) cho TUI — owner: Vũ.

Tên class giữ nguyên giữa các theme; chỉ mã màu đổi, nên phần vẽ trong
`tui.py` không cần biết theme nào đang bật. `palette()` trả một dict đủ 4 theme
trong Settings (mặc định: Dark Green như thiết kế cũ).

Đây là file thuần dữ liệu: không import prompt_toolkit, không đọc state.
"""

from __future__ import annotations

# Mỗi theme: accent (mình/viền phải), notice (peer/nhãn trái), warn, error,
# muted, dim, border, dialog_bg, bubble_in (nền bong bóng nhận), mine_bg.
THEMES = {
    "dark-green": {
        "label": "Dark Green (mặc định)",
        "accent": "#22c55e",
        "notice": "#38bdf8",
        "warn": "#f59e0b",
        "error": "#ef4444",
        "muted": "#94a3b8",
        "dim": "#7c8aa0",
        "border": "#475569",
        "text": "#f1f5f9",
        "peer_text": "#e2e8f0",
        "mine_text": "#dcfce7",
        "dialog_bg": "#0f172a",
        "highlight": "#14532d",
        "toast_bg": "#0f2a1d",
        "tab_active_bg": "#14532d",
        "row_bg": "#0b1220",
    },
    "cyan-blue": {
        "label": "Cyan Blue",
        "accent": "#06b6d4",
        "notice": "#60a5fa",
        "warn": "#fbbf24",
        "error": "#f87171",
        "muted": "#9ca3af",
        "dim": "#7d8ea4",
        "border": "#334155",
        "text": "#e5f9ff",
        "peer_text": "#dbeafe",
        "mine_text": "#cffafe",
        "dialog_bg": "#082f49",
        "highlight": "#0e7490",
        "toast_bg": "#082f49",
        "tab_active_bg": "#155e75",
        "row_bg": "#0b1a26",
    },
    "dracula": {
        "label": "Dracula / Purple",
        "accent": "#bd93f9",
        "notice": "#8be9fd",
        "warn": "#f1fa8c",
        "error": "#ff5555",
        "muted": "#b6b6d6",
        "dim": "#8b98c8",
        "border": "#44475a",
        "text": "#f8f8f2",
        "peer_text": "#eaeaf5",
        "mine_text": "#f3e9ff",
        "dialog_bg": "#282a36",
        "highlight": "#4c3a73",
        "toast_bg": "#332a4d",
        "tab_active_bg": "#4c3a73",
        "row_bg": "#1f2130",
    },
    "monochrome": {
        "label": "Monochrome",
        "accent": "#e5e7eb",
        "notice": "#d4d4d8",
        "warn": "#a1a1aa",
        "error": "#fca5a5",
        "muted": "#a1a1aa",
        "dim": "#8f8f9a",
        "border": "#3f3f46",
        "text": "#fafafa",
        "peer_text": "#e4e4e7",
        "mine_text": "#ffffff",
        "dialog_bg": "#18181b",
        "highlight": "#3f3f46",
        "toast_bg": "#27272a",
        "tab_active_bg": "#3f3f46",
        "row_bg": "#111113",
    },
}

DEFAULT_THEME = "dark-green"

# Tên class -> khóa trong palette. Thêm class mới = thêm một dòng ở đây.
_CLASSES = {
    "frame.border": "border",
    "frame.label": "muted",
    "accent": "accent",
    "notice": "notice",
    "warn": "warn",
    "error": "error",
    "muted": "muted",
    "dim": "dim",
    "prompt": "accent",
    "input": "text",
    "bubble.in.border": "border",
    "bubble.out.border": "accent",
    "bubble.in.label": "notice",
    "bubble.out.label": "accent",
    "bubble.in.text": "peer_text",
    "bubble.out.text": "mine_text",
    "bubble.in.body": "peer_text",
    "bubble.out.body": "mine_text",
    "sidebar.active": "accent",
    "sidebar.online": "accent",
    "sidebar.away": "warn",
    "sidebar.addr": "dim",
    "sidebar.preview": "dim",
    "sidebar.cursor": "highlight",
    "sidebar.unread": "warn",
    "sidebar.checked": "accent",
    "dialog": "text",
    "dialog.footer": "muted",
    "progress": "notice",
    "progress.done": "accent",
    "toast": "text",
    "tab.active": "accent",
    "tab.inactive": "dim",
    "tab.hint": "muted",
    "pane.title": "accent",
    "pane.hint": "dim",
    "status.ok": "accent",
    "status.warn": "warn",
    "status.bad": "error",
    "status.label": "dim",
    "status.value": "muted",
    "grid.header": "notice",
    "grid.mine": "mine_text",
    "grid.peer": "peer_text",
    "grid.meta": "dim",
    "grid.sel": "accent",
    "grid.checked": "accent",
    "history.title": "accent",
    "history.peer": "notice",
    "history.time": "dim",
    "settings.label": "muted",
    "settings.value": "accent",
    "settings.sel": "accent",
    "settings.help": "dim",
    "scrollbar": "border",
    "scrollbar.button": "dim",
    "pane.active": "accent",
    "transfer.active": "highlight",
}


def _merge(**extra) -> str:
    """Ghép các thuộc tính style; `bold=True` -> thêm token `bold` (không `bold:True`)."""
    parts = []
    for key, value in extra.items():
        if value is True:
            parts.append(key)
        elif value not in (None, False, ""):
            parts.append(f"{key}:{value}")
    return " ".join(parts)


def style_dict(theme_name: str, effect: dict | None = None) -> dict:
    """Dict cho `Style.from_dict` ứng với một theme + vài hiệu ứng phụ.

    `effect` (do Settings bật/tắt): `{"minimal": bool, "unit": bool}`.
      * minimal  — bong bóng không viền: tắt màu viền của bong bóng
      * unit     — dùng đơn vị ô terminal (kiểu "cell") cho viền khung
    """
    palette = THEMES.get(theme_name, THEMES[DEFAULT_THEME])
    effect = effect or {}
    style: dict = {}
    for class_name, token in _CLASSES.items():
        style[class_name] = palette.get(token, palette["muted"])
    # Nền dialog/toast/hàng đang chọn.
    style["dialog"] = _merge(bg=palette["dialog_bg"], fg=palette["text"])
    style["toast"] = _merge(bg=palette["toast_bg"], fg=palette["text"])
    style["sidebar.cursor"] = _merge(bg=palette["highlight"], fg=palette["text"])
    style["tab.active"] = _merge(bg=palette["tab_active_bg"], fg=palette["accent"], bold=True)
    style["grid.header"] = _merge(bg=palette["row_bg"], fg=palette["notice"], bold=True)
    style["settings.sel"] = _merge(bg=palette["highlight"], fg=palette["accent"], bold=True)
    style["history.title"] = _merge(fg=palette["accent"], bold=True)
    style["pane.active"] = _merge(fg=palette["accent"], bold=True)
    style["transfer.active"] = _merge(bg=palette["highlight"], fg=palette["text"], bold=True)
    style["grid.mine"] = palette["mine_text"]
    if effect.get("minimal"):
        style["bubble.in.border"] = palette["muted"]
        style["bubble.out.border"] = palette["accent"]
    if effect.get("unit"):
        style.update(
            {
                "frame.border": f"{palette['border']}",
                "input": f"{palette['text']}",
            }
        )
    return style


def label(theme_name: str) -> str:
    return THEMES.get(theme_name, THEMES[DEFAULT_THEME])["label"]

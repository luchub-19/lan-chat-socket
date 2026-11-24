"""Context-sensitive shortcut bar for TUI footer."""
from __future__ import annotations


def keybar_fragments(focused_pane: str, tab: str, has_transfers: bool = False) -> list[tuple[str, str]]:
    """Trả về danh sách phím tắt ngắn gọn phù hợp với vùng đang được chọn."""
    common = [
        ("class:accent", " Ctrl+↑↓←→"),
        ("class:dim", " chuyển ô · "),
        ("class:accent", "F1"),
        ("class:dim", " trợ giúp · "),
        ("class:accent", "F2"),
        ("class:dim", " cài đặt"),
    ]
    if focused_pane == "peers":
        ctx = [
            ("class:pane.active", " [Peers] "),
            ("class:accent", "↑↓"),
            ("class:dim", " chọn · "),
            ("class:accent", "Enter"),
            ("class:dim", " mở chat · "),
            ("class:accent", "Space"),
            ("class:dim", " chọn nhiều · "),
            ("class:accent", "Esc"),
            ("class:dim", " về ô nhập"),
        ]
    elif focused_pane == "chat":
        if tab == "settings":
            ctx = [
                ("class:pane.active", " [Settings] "),
                ("class:accent", "↑↓"),
                ("class:dim", " mục · "),
                ("class:accent", "←→"),
                ("class:dim", " trang · "),
                ("class:accent", "Enter"),
                ("class:dim", " sửa · "),
                ("class:accent", "Esc"),
                ("class:dim", " về ô nhập"),
            ]
        elif tab in ("history", "downloads"):
            ctx = [
                ("class:pane.active", f" [{tab.capitalize()}] "),
                ("class:accent", "↑↓"),
                ("class:dim", " chọn · "),
                ("class:accent", "Enter"),
                ("class:dim", " mở · "),
                ("class:accent", "Esc"),
                ("class:dim", " về ô nhập"),
            ]
        else:
            ctx = [
                ("class:pane.active", " [Chat] "),
                ("class:accent", "↑↓"),
                ("class:dim", " cuộn · "),
                ("class:accent", "PgUp/PgDn"),
                ("class:dim", " trang · "),
                ("class:accent", "Esc"),
                ("class:dim", " về ô nhập"),
            ]
    elif focused_pane == "transfer":
        ctx = [
            ("class:pane.active", " [Transfer] "),
            ("class:accent", "Enter/F7"),
            ("class:dim", " danh sách · "),
            ("class:accent", "C"),
            ("class:dim", " ẩn thanh · "),
            ("class:accent", "Esc"),
            ("class:dim", " về ô nhập"),
        ]
    else:
        ctx = [
            ("class:pane.active", " [Input] "),
            ("class:accent", "Enter"),
            ("class:dim", " gửi · "),
            ("class:accent", "/help"),
            ("class:dim", " lệnh · "),
            ("class:accent", "/send"),
            ("class:dim", " gửi file"),
        ]
        if has_transfers:
            ctx.extend([("class:dim", " · "), ("class:accent", "F7"), ("class:dim", " file")])

    return ctx + [("class:dim", " │")] + common

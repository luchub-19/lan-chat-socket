"""Chat message bubble, wrapping, and empty state rendering."""
from __future__ import annotations


def wrap_text(text: str, width: int) -> list[str]:
    if width < 8:
        width = 8
    lines = []
    for paragraph in (text or "").split("\n"):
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


def empty_chat_lines(peer_name: str | None = None) -> list:
    """Hiển thị hướng dẫn thân thiện khi khung chat chưa có tin nhắn."""
    if peer_name:
        return [
            [("class:dim", "")],
            [("class:accent", f"  Bắt đầu cuộc trò chuyện với {peer_name}")],
            [("class:dim", "  • Gõ tin nhắn bên dưới rồi nhấn Enter để gửi.")],
            [("class:dim", "  • Dùng /send <đường_dẫn_file> để gửi tệp trực tiếp P2P.")],
            [("class:dim", "  • Nhấn Ctrl+↑↓←→ để di chuyển giữa các khung · F1 xem trợ giúp.")],
        ]
    return [
        [("class:dim", "")],
        [("class:accent", "  Chào mừng đến với LAN Chat P2P")],
        [("class:dim", "  • Chọn một peer ở cột bên trái (Ctrl+← rồi ↑↓ + Enter) hoặc gõ /chat <tên>.")],
        [("class:dim", "  • Gõ /reload để quét lại mạng LAN · /multi để gửi tin cho nhiều người.")],
        [("class:dim", "  • Nhấn F1 để xem toàn bộ danh sách lệnh và phím tắt.")],
    ]


def bubble(entry, width: int, *, timestamps: bool = True, style: str = "rounded",
           show_name: bool = True) -> list:
    """Bong bóng tin nhắn: trái = peer, phải = mình, tách rõ sender & timestamp."""
    outgoing = getattr(entry, "mine", False)
    border = "class:bubble.out.border" if outgoing else "class:bubble.in.border"
    label_style = "class:bubble.out.label" if outgoing else "class:bubble.in.label"
    text_style = "class:bubble.out.text" if outgoing else "class:bubble.in.text"
    text = getattr(entry, "text", "")
    name = getattr(entry, "name", "") or ("Bạn" if outgoing else "Peer")
    ts = getattr(entry, "ts", "")

    max_width = max(24, min(width - 2, int(width * 0.76)))
    inner = max(12, max_width - 4)
    wrapped = wrap_text(text, inner)
    longest = max((len(line) for line in wrapped), default=0)

    header_len = len(name) + (len(ts) + 3 if (timestamps and ts) else 0)
    bubble_w = max(header_len + 6, min(max_width, longest + 4))
    bubble_w = max(20, min(bubble_w, max(21, width - 1)))
    inner = bubble_w - 4

    indent = " " * max(0, width - bubble_w) if outgoing else ""
    rows = []

    if style == "minimal":
        if not outgoing:
            hdr = [("class:dim", indent + " "), (label_style, name)]
            if timestamps and ts:
                hdr.append(("class:dim", f" · {ts}"))
            rows.append(hdr)
            for line in wrapped:
                rows.append([("", indent + "  "), (text_style, line)])
        else:
            pad = max(0, width - header_len - 2)
            hdr = [("", " " * pad), (label_style, name)]
            if timestamps and ts:
                hdr.append(("class:dim", f" · {ts}"))
            rows.append(hdr)
            for line in wrapped:
                rows.append([("", " " * max(0, width - len(line) - 1)), (text_style, line)])
        rows.append([])
        return rows

    dashes = max(1, bubble_w - header_len - 5)
    top_row = [("", indent), (border, "╭─ "), (label_style, name)]
    if timestamps and ts:
        top_row.extend([("class:dim", f" · {ts}"), (border, " " + "─" * dashes + "╮")])
    else:
        top_row.append((border, " " + "─" * dashes + "╮"))
    rows.append(top_row)

    for line in wrap_text(text, inner):
        rows.append(
            [
                ("", indent),
                (border, "│ "),
                (text_style, line.ljust(inner)),
                (border, " │"),
            ]
        )
    rows.append([("", indent), (border, "╰" + "─" * (bubble_w - 2) + "╯")])
    return rows


def notice_line(entry) -> list:
    kind = getattr(entry, "kind", "notice")
    style = {
        "notice": "class:notice",
        "warn": "class:warn",
        "error": "class:error",
        "history": "class:muted",
        "progress": "class:progress",
    }.get(kind, "class:muted")
    marker = {"warn": "▲", "error": "✖", "notice": "•"}.get(kind, "·")
    ts = getattr(entry, "ts", "")
    stamp = f"{ts} " if ts else ""
    return [("class:dim", f"  {stamp}"), (style, f"{marker} {entry.text}")]


def progress_line(entry, *, width: int = 10) -> list:
    total = max(1, getattr(entry, "total", 1) or 1)
    done = getattr(entry, "done", 0) or 0
    step = min(width, int(done * width / total))
    bar = "█" * step + "░" * (width - step)
    percent = f"{int(done * 100 / total):3d}%"
    finished = done >= total
    return [
        ("class:dim", f"  {getattr(entry, 'ts', '')} "),
        ("class:progress", f"⇅ {getattr(entry, 'name', '')} "),
        ("class:progress", f"[{bar}] "),
        ("class:progress.done" if finished else "class:progress", percent + ("  ✓ xong" if finished else "")),
    ]

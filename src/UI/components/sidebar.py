"""Sidebar Peer List rendering component."""
from __future__ import annotations

from dataclasses import dataclass, field

try:
    from ... import state, storage
except ImportError:
    import state
    import storage


def _truncate(text: str, width: int) -> str:
    text = " ".join((text or "").split())
    if width <= 1:
        return "…"[:width]
    return text if len(text) <= width else text[: width - 1] + "…"


@dataclass
class PeerRow:
    """Một dòng trong cột `Online peers` (một peer thật, gộp mọi IP của nó)."""

    key: tuple
    name: str
    status: str
    addr: str
    online: bool
    cursor: bool = False
    checked: bool = False
    active: bool = False
    unread: int = 0
    preview: str = ""
    meta: list = field(default_factory=list)


def peer_rows(*, cursor_key=None, meta_mode: str = "", offline: list | None = None,
              previews: dict | None = None) -> list[PeerRow]:
    """Danh sách peer: online trước (mới thấy gần đây), kèm peer offline nếu có."""
    del meta_mode
    with state.lock:
        current = state.current
        multi = set(state.multi)
        unread = dict(state.unread)
        raw = [(key, dict(info)) for key, info in state.peers.items()]
    unique = {}
    for key, info in raw:
        identity = (info["name"].casefold(), key[1])
        known = unique.get(identity)
        if known is None or info["last_seen"] > known[1]["last_seen"]:
            unique[identity] = (key, info)
    ordered = sorted(unique.values(), key=lambda item: item[1]["name"].casefold())
    rows: list[PeerRow] = []
    for key, info in ordered:
        preview, _owner = _preview_for(key, info["name"], (previews or {}).get(key))
        rows.append(
            PeerRow(
                key=key,
                name=info["name"],
                status=info["status"],
                addr=f"{key[0]}:{key[1]}",
                online=True,
                cursor=key == cursor_key,
                checked=key in multi,
                active=key == current,
                unread=unread.get(key, 0),
                preview=preview,
                meta=_meta_values(key, "online"),
            )
        )
    for entry in offline or []:
        key = entry["key"]
        name = entry["name"]
        preview, _owner = _preview_for(key, name, (previews or {}).get(key))
        rows.append(
            PeerRow(
                key=key,
                name=name,
                status="offline",
                addr=entry.get("addr", ""),
                online=False,
                cursor=key == cursor_key,
                checked=False,
                active=key == current,
                unread=0,
                preview=preview,
                meta=_meta_values(key, "history"),
            )
        )
    return rows


def _preview_for(key, name: str, entries=None):
    owner = text = ""
    if entries:
        last = entries[-1]
        owner = "Bạn" if getattr(last, "mine", False) else (getattr(last, "name", "") or name)
        text = (getattr(last, "text", "") or "").replace("\n", " ")
    if not text:
        message = storage.last_message(storage.key_for(key))
        if not message:
            return "", ""
        owner = "Bạn" if message.get("mine") else (message.get("name") or name)
        text = (message.get("text") or "").replace("\n", " ")
    return f"{owner}: {text}", owner


def _meta_values(key, mode: str) -> list:
    with state.lock:
        connected = key in state.connections
    stored = storage.history_for(storage.key_for(key), limit=1)
    sent = storage.message_count(storage.key_for(key))
    if mode == "online":
        return [1 if connected else 0, sent, 0]
    return [1 if connected else 0, sent, len(stored)]


def offline_rows(known_keys=()) -> list:
    del known_keys
    with state.lock:
        online = set(state.peers)
    rows = []
    for key, record in storage.all_peers():
        if not record.get("messages"):
            continue
        if any(key == real for real in online):
            continue
        names = record.get("names") or []
        name = storage.display_name(key, names[-1] if names else "?")
        addr = f"{record.get('ip', '')}:{record.get('tcp_port', '')}" if record.get("ip") else "cùng máy"
        rows.append({"key": key, "name": name, "addr": addr, "record": record})
    return rows


def sidebar_blocks(rows: list[PeerRow], *, show_preview: bool = True, width: int = 28) -> list:
    """Mỗi peer một khối 2–3 dòng rõ ràng với badge Unread và trạng thái ●/◐/○."""
    if not rows:
        return []
    with state.lock:
        selecting = state.multi_mode
    blocks = []
    inner_w = max(18, width - 2)
    for index, row in enumerate(rows, start=1):
        if row.cursor:
            base = "class:sidebar.cursor"
        elif row.active:
            base = "class:sidebar.active"
        else:
            base = ""

        checkbox = "[✓] " if row.checked else (
            "[ ] " if (row.cursor or selecting) else "    "
        )
        badge = f" ({row.unread})" if row.unread else ""
        name_budget = max(8, inner_w - 6 - len(badge))
        title_str = _truncate(f"{index}. {row.name}", name_budget)
        pad = " " * max(1, inner_w - 5 - len(title_str) - len(badge))

        if not row.online:
            dot, dot_cls, st_cls = "○ ", "class:dim", "class:dim"
        elif row.status == "online":
            dot, dot_cls, st_cls = "● ", "class:sidebar.online", "class:muted"
        else:
            dot, dot_cls, st_cls = "◐ ", "class:sidebar.away", "class:sidebar.away"

        block = [
            [
                (base, "▸" if row.active else " "),
                (base or ("class:sidebar.checked" if row.checked else "class:dim"), checkbox),
                (base or "class:muted", title_str),
                (base, pad),
                (base or "class:sidebar.unread", badge),
            ],
            [
                (base, "    "),
                (base or dot_cls, dot),
                (base or st_cls, row.status),
                (base or "class:sidebar.addr", _truncate(f" · {row.addr}" if row.addr else "", max(6, inner_w - 12))),
            ],
        ]
        if show_preview:
            block.append(
                [
                    (base, "    "),
                    (base or "class:sidebar.preview", _truncate(row.preview or "", max(10, inner_w - 4))),
                ]
            )
        blocks.append((row, block))
    return blocks


def sidebar_lines(rows: list[PeerRow], *, show_preview: bool = True,
                  columns: list | None = None, width: int = 28) -> list:
    del columns
    if not rows:
        return [
            [("class:muted", "  Chưa thấy ai online.")],
            [("class:dim", "  • /reload để quét mạng")],
            [("class:dim", "  • Ctrl+←→ chuyển khung")],
        ]
    lines = []
    for _row, block in sidebar_blocks(rows, show_preview=show_preview, width=width):
        lines.extend(block)
    checked_count = sum(1 for r in rows if r.checked)
    if checked_count:
        lines.append([("class:dim", "  " + "─" * max(10, width - 4))])
        lines.append([("class:sidebar.checked", f"  ✓ Đã chọn {checked_count} peer (Enter gửi chung)")])
    return lines

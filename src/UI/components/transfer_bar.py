"""File transfer progress bar & modal popup list."""
from __future__ import annotations

import time
from dataclasses import dataclass

try:
    from ... import storage
except ImportError:
    import storage


def _clock(stamp: float | None = None) -> str:
    return time.strftime("%H:%M", time.localtime(stamp) if stamp else None)


def _human_size(nbytes: float) -> str:
    value = float(max(0, int(nbytes or 0)))
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} B" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _truncate(text: str, width: int) -> str:
    text = " ".join((text or "").split())
    if width <= 1:
        return "…"[:width]
    return text if len(text) <= width else text[: width - 1] + "…"


@dataclass
class TransferRow:
    """Một dòng trong thanh tiến độ / popup `[▼ (+N)]`."""

    id: str
    file: str
    direction: str        # in | out
    peer: str
    done: int
    total: int
    status: str           # sending | receiving | done | failed | stopped | running
    ts: str

    @property
    def percent(self) -> int:
        total = max(1, self.total)
        return min(100, int(self.done * 100 / total))

    @property
    def direction_label(self) -> str:
        return "↓ nhận" if self.direction == "in" else "↑ gửi"


def transfer_rows(overlay: list | None = None) -> list[TransferRow]:
    rows: dict[str, TransferRow] = {}
    for item in storage.transfers():
        status = item.get("status", "done")
        if status in ("sending", "receiving") and not item.get("live"):
            status = "stopped"
        name = item.get("file") or "?"
        rows[item.get("id") or name] = TransferRow(
            id=item.get("id") or name,
            file=name,
            direction=item.get("direction", "in"),
            peer=item.get("peer_name") or item.get("peer") or "peer",
            done=int(item.get("done") or 0),
            total=int(item.get("size") or 0),
            status=status,
            ts=_clock(item.get("updated") or item.get("ts")),
        )
    for entry in overlay or []:
        tid = getattr(entry, "transfer_id", None) or getattr(entry, "name", "?")
        total = getattr(entry, "total", 0) or 0
        done = getattr(entry, "done", 0) or 0
        status = "done" if done >= total else "running"
        rows[tid] = TransferRow(
            id=tid,
            file=getattr(entry, "name", "?"),
            direction=getattr(entry, "direction", "in"),
            peer=getattr(entry, "peer_name", "peer"),
            done=done,
            total=total,
            status=status,
            ts=getattr(entry, "ts", ""),
        )
    ordered = list(rows.values())
    ordered.sort(key=lambda row: (row.ts, row.id), reverse=True)
    return ordered


def bar_fragments(rows: list[TransferRow], *, width: int = 60, open_popup: bool = False, focused: bool = False):
    if not rows:
        return [("class:dim", "  (chưa có file nào được truyền)")]
    latest = rows[0]
    extra = max(0, len(rows) - 1)
    total = max(1, latest.total)
    bar_w = max(8, min(18, width - len(latest.file) - 34))
    step = min(bar_w, int(latest.done * bar_w / total))
    bar = "█" * step + "░" * (bar_w - step)
    icon = "↓" if latest.direction == "in" else "↑"
    base = "class:transfer.active" if focused else ""
    style = base or ("class:progress.done" if latest.percent >= 100 else "class:progress")
    prefix = "▸ " if focused else " "
    fragments = [
        (base or "class:dim", prefix),
        (style, f"⇅ {icon} {_truncate(latest.file, max(8, width - 52))} "),
        (style, f"[{bar}] "),
        (style, f"{latest.percent:3d}% "),
        (base or "class:dim", f"· {latest.peer} "),
    ]
    if latest.status == "failed":
        fragments.append((base or "class:error", "✖ lỗi "))
    elif latest.status == "stopped":
        fragments.append((base or "class:warn", "▲ dừng "))
    elif latest.percent >= 100:
        fragments.append((base or "class:progress.done", "✓ "))
    toggle = "[▲ ẩn · F7]" if open_popup else (f"[▼ (+{extra}) · F7]" if extra else "[▼ · F7]")
    fragments.append((base or "class:accent", toggle))
    return fragments


def transfer_popup_lines(rows: list[TransferRow], width: int, cursor: int = 0) -> list:
    if not rows:
        return [[("class:dim", "  Chưa có file nào trong phiên này.")]]
    lines = []
    for idx, row in enumerate(rows):
        selected = idx == cursor
        base = "class:settings.sel" if selected else ""
        prefix = " ▸ " if selected else "   "
        style = base or ("class:progress.done" if row.percent >= 100 else "class:progress")
        status = {
            "failed": "✖ lỗi",
            "stopped": "▲ dừng",
            "done": "✓ xong",
            "running": f"{row.percent}%",
        }.get(row.status, row.status)
        name_w = max(10, width - 42)
        lines.append(
            [
                (base, prefix),
                (style, f"{row.direction_label:<7}"),
                (base or "class:muted", f"{_truncate(row.file, name_w):<{name_w}}"),
                (base or "class:dim", f" {_human_size(row.done)}/{_human_size(row.total)} "),
                (style, f"{status:>6}"),
                (base or "class:dim", f"  {row.peer} · {row.ts}"),
            ]
        )
    return lines

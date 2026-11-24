"""
Lưu trữ cục bộ — owner: Vũ.

Ba file trong `.chat_data/` (đã ignore):

    history.json   lịch sử chat của mọi peer  (file này quản lý)
    transfers.json metadata file đã gửi/nhận  (file này quản lý)
    config.json    do settings.py quản lý

**Khóa khôi phục lịch sử** bắt buộc khớp bộ ba `ip_address + tcp_port +
udp_port` (kèm `peer_id` khi có):

    "10.33.89.8|5000|9999"          peer bình thường
    "10.33.89.8|5000|9999#abc123"   peer có peer_id

Tên peer **không** tham gia khóa: peer đổi tên giữa hai phiên vẫn khớp lịch
sử cũ, UI hiển thị thêm tên cũ ("Tuấn Dev (phiên trước: Tuấn)").

Module này chỉ đọc/ghi file: không mở socket, không gọi UI, không sửa state
mạng. Mọi thứ diễn ra sau `state.lock` riêng ở đây nên thread mạng gọi được.
"""

from __future__ import annotations

import os
import re
import threading
import time

try:
    from . import localstore, settings
except ImportError:  # chạy `py src/lanchat.py`
    import localstore
    import settings

MAX_TEXT = 4000          # một tin dài hơn thế bị cắt khi lưu (giữ file nhẹ)
MAX_MESSAGES = 2000      # mỗi peer giữ tối đa ngần này tin
MAX_TRANSFERS = 500

_lock = threading.RLock()
_peers: dict = {}        # network_key -> {ip, tcp_port, udp_port, peer_id, names, ...}
_messages: dict = {}     # network_key -> [{id, ts, name, text, mine}, ...]
_transfers: list = []    # [{id, file, direction, peer, peer_name, size, ...}]
_loaded = False
_paths: tuple = ()
_unsafe = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


# ------------------------------------------------------------------ Khóa ----
def norm_ip(ip: str) -> str:
    """`0.0.0.0` / `*` = chưa biết IP (bản chạy trên chính máy này)."""
    ip = (ip or "").strip()
    return "" if ip in ("0.0.0.0", "*", "localhost") else ip


def network_key(ip: str, tcp_port: int, udp_port: int, peer_id: str = "") -> str:
    """`ip|tcp|udp` + `#peer_id` khi có — bộ ba định danh bắt buộc."""
    base = f"{norm_ip(ip)}|{int(tcp_port or 0)}|{int(udp_port or 0)}"
    return f"{base}#{peer_id}" if peer_id else base


def key_for(peer_key, peer_id: str = "") -> str:
    """Khóa lưu trữ cho peer key `(ip, tcp_port)` của `state.peers`."""
    return network_key(peer_key[0], peer_key[1], settings.get("udp_port"), peer_id)


def split_key(key: str) -> tuple:
    base, _, peer_id = key.partition("#")
    ip, tcp, udp = (base.split("|") + ["", "", ""])[:3]
    return ip, tcp, udp, peer_id


def _match(ip: str, tcp: int, udp: int) -> str | None:
    """Tìm khóa đã lưu cho cùng bộ ba (bỏ qua peer_id nếu không khai báo).

    `ip == ""` (peer chạy cùng máy) chỉ khớp với khóa ip rỗng — cổng vẫn phân
    biệt các bản chạy song song trên một máy.
    """
    ip = norm_ip(ip)
    exact = f"{ip}|{int(tcp)}|{int(udp)}"
    if exact in _peers:
        return exact
    for key in _peers:
        kip, ktcp, kudp, _pid = split_key(key)
        if kip == ip and ktcp == str(int(tcp)) and kudp == str(int(udp)):
            return key
    return None


# ------------------------------------------------------------- Nạp/ghi file ----
def _ensure_loaded() -> None:
    global _loaded, _paths
    if _loaded:
        return
    paths = (settings.HISTORY_PATH, settings.TRANSFERS_PATH)
    if paths != _paths:  # settings có thể đổi thư mục dữ liệu trước lần nạp đầu
        _peers.clear()
        _messages.clear()
        _transfers.clear()
        _paths = paths
    raw = localstore.read_json(settings.HISTORY_PATH, {})
    for key, record in (raw.get("peers") or {}).items():
        if not isinstance(record, dict):
            continue
        record.setdefault("ip", split_key(key)[0])
        record.setdefault("tcp_port", int(split_key(key)[1] or 0))
        record.setdefault("udp_port", int(split_key(key)[2] or 0))
        record.setdefault("peer_id", split_key(key)[3])
        names = record.get("names")
        record["names"] = [n for n in names if isinstance(n, str)] if isinstance(names, list) else []
        _peers[key] = record
        lines = raw.get("messages", {}).get(key, [])
        _messages[key] = [m for m in lines if isinstance(m, dict)] if isinstance(lines, list) else []
    raw_t = localstore.read_json(settings.TRANSFERS_PATH, {})
    items = raw_t.get("transfers")
    if isinstance(items, list):
        _transfers.extend(item for item in items if isinstance(item, dict))
    _loaded = True


def flush() -> bool:
    """Ghi history.json + transfers.json ngay (atomic; trả False nếu IO lỗi)."""
    with _lock:
        if not _loaded:
            return True
        messages = {}
        for key, lines in _messages.items():
            if lines:
                messages[key] = lines[-MAX_MESSAGES:]
        ok = localstore.write_json(
            settings.HISTORY_PATH, {"version": 1, "peers": _peers, "messages": messages}
        )
        ok = localstore.write_json(
            settings.TRANSFERS_PATH,
            {"version": 1, "transfers": _transfers[-MAX_TRANSFERS:]},
        ) and ok
        return ok


def _autosave() -> None:
    if settings.get("auto_save_history"):
        flush()


# --------------------------------------------------------------- Đăng ký ----
def register(key: str, name: str, peer_id: str = "") -> bool:
    """Ghi peer vào sổ (tạo mới hoặc cập nhật `last_seen` + tên mới).

    Trả True nếu đây là lần đầu thấy bộ ba mạng này (peer "mới" của lịch sử).
    """
    name = (name or "").strip()
    if not name:
        return False
    ip, tcp, udp, _pid = split_key(key)
    now = time.time()
    with _lock:
        _ensure_loaded()
        canonical = _match(ip, tcp, udp)
        if canonical is not None and canonical != key:
            key = canonical if not peer_id else network_key(ip, tcp, udp, peer_id)
        record = _peers.get(key)
        fresh = False
        if record is None:
            record = _peers[key] = {
                "ip": ip,
                "tcp_port": int(tcp or 0),
                "udp_port": int(udp or 0),
                "peer_id": peer_id,
                "names": [],
                "first_seen": now,
                "last_seen": now,
            }
            fresh = True
        if name not in record["names"]:
            record["names"].append(name)
        record["last_seen"] = now
        if peer_id:
            record["peer_id"] = peer_id
        _messages.setdefault(key, [])
        _autosave()
    return fresh


# --------------------------------------------------------------- Tin nhắn ----
def append_message(key: str, peer_name: str, text: str, mine: bool,
                   ts: float | None = None, mid: str | None = None) -> str:
    """Thêm một tin vào lịch sử của peer `key`; trả id của tin ("" nếu bỏ qua)."""
    text = (text or "")[:MAX_TEXT]
    if not text:
        return ""
    now = time.time()
    with _lock:
        _ensure_loaded()
        if key not in _peers:
            ip, tcp, udp, pid = split_key(key)
            _peers[key] = {
                "ip": ip,
                "tcp_port": int(tcp or 0),
                "udp_port": int(udp or 0),
                "peer_id": pid,
                "names": [peer_name] if peer_name else [],
                "first_seen": now,
                "last_seen": now,
            }
            _messages.setdefault(key, [])
        lines = _messages.setdefault(key, [])
        message = {
            "id": mid or f"{int(now * 1e6)}-{len(lines)}",
            "ts": float(ts if ts is not None else now),
            "name": peer_name or "",
            "text": text,
            "mine": bool(mine),
        }
        lines.append(message)
        if len(lines) > MAX_MESSAGES:
            del lines[: len(lines) - MAX_MESSAGES]
        _autosave()
        return message["id"]


def history_for(key: str, limit: int | None = None) -> list:
    """Tin nhắn của peer `key`, cũ -> mới (bản copy)."""
    with _lock:
        _ensure_loaded()
        lines = list(_messages.get(key, []))
    return lines[-limit:] if limit else lines


def last_message(key: str) -> dict | None:
    with _lock:
        _ensure_loaded()
        lines = _messages.get(key) or []
        return dict(lines[-1]) if lines else None


def message_count(key: str) -> int:
    with _lock:
        _ensure_loaded()
        return len(_messages.get(key, []))


# ------------------------------------------------------------- Tên hiển thị ----
def display_name(key: str, current: str = "") -> str:
    """Tên để hiển thị; kèm tên cũ trong ngoặc nếu peer đã đổi tên.

    `Tuấn Dev (phiên trước: Tuấn)` — đúng yêu cầu mục 6.
    """
    with _lock:
        _ensure_loaded()
        record = _peers.get(key) or {}
        names = list(record.get("names") or [])
    current = (current or (names[-1] if names else "")).strip()
    older = [n for n in names if n.casefold() != current.casefold()]
    if not older:
        return current
    if len(older) == 1:
        return f"{current} (phiên trước: {older[0]})"
    return f"{current} (phiên trước: {', '.join(older[-2:])})"


def known_name(key: str) -> str:
    with _lock:
        _ensure_loaded()
        names = (_peers.get(key) or {}).get("names") or []
    return names[-1] if names else ""


# ---------------------------------------------------------------- Tổng hợp ----
def all_peers() -> list:
    """[(key, {..., "messages": n})] của mọi peer từng gặp, mới nhất trước."""
    with _lock:
        _ensure_loaded()
        rows = []
        for key, record in _peers.items():
            row = dict(record)
            row["key"] = key
            row["messages"] = len(_messages.get(key, []))
            rows.append((key, row))
    rows.sort(key=lambda item: item[1].get("last_seen", 0), reverse=True)
    return rows


def last_seen(key: str) -> float:
    with _lock:
        _ensure_loaded()
        return float((_peers.get(key) or {}).get("last_seen", 0) or 0)


def totals() -> dict:
    with _lock:
        _ensure_loaded()
        return {
            "peers": len(_peers),
            "messages": sum(len(lines) for lines in _messages.values()),
            "transfers": len(_transfers),
        }


def delete_peer(key: str) -> int:
    """Xoá lịch sử của MỘT peer (khóa lưu trữ); trả số tin đã xoá."""
    with _lock:
        _ensure_loaded()
        removed = len(_messages.pop(key, []) or [])
        _peers.pop(key, None)
    _autosave()
    return removed


def clear_all() -> None:
    """Xóa toàn bộ lịch sử + metadata truyền file (nút trong Settings)."""
    global _loaded
    with _lock:
        _peers.clear()
        _messages.clear()
        _transfers.clear()
        _loaded = True
        localstore.write_json(settings.HISTORY_PATH, {"version": 1, "peers": {}, "messages": {}})
        localstore.write_json(settings.TRANSFERS_PATH, {"version": 1, "transfers": []})


# -------------------------------------------------------------- Truyền file ----
def transfer_upsert(**fields) -> None:
    """Thêm/cập nhật một dòng metadata truyền file (khóa: `id`, hoặc `file`)."""
    with _lock:
        _ensure_loaded()
        rid = fields.get("id")
        found = None
        for item in _transfers:
            if rid is not None and item.get("id") == rid:
                found = item
                break
        if found is None:
            found = {"id": rid or f"{time.time():.6f}"}
            _transfers.append(found)
        found.update(fields)
        found["updated"] = time.time()
        del _transfers[:-MAX_TRANSFERS]
        _autosave()


def transfers() -> list:
    with _lock:
        _ensure_loaded()
        return [dict(item) for item in _transfers]


def safe_dirname(name: str) -> str:
    """Tên thư mục con an toàn cho mọi OS (peer "Tuấn" -> "Tuấn", "a/b" -> "a_b")."""
    cleaned = _unsafe.sub("_", (name or "").strip()).strip(". ")
    return cleaned[:48] or "peer"


def downloads_size() -> int:
    """Tổng dung lượng file trong thư mục tải về (hiển thị trong Settings)."""
    total = 0
    try:
        for base, _dirs, files in os.walk(settings.downloads_dir()):
            for name in files:
                try:
                    total += os.path.getsize(os.path.join(base, name))
                except OSError:
                    continue
    except OSError:
        return 0
    return total

def deduplicate_peers() -> dict:
    """Gộp các bản ghi trùng tên (case-insensitive):
    - Bản ghi rỗng (0 tin) trùng tên với bản mới nhất -> tự động xóa/gộp.
    - Bản ghi có tin nhắn nhưng trùng tên -> giữ lại và gắn cờ (1), (2)...
    """
    with _lock:
        _ensure_loaded()
        by_name: dict[str, list[tuple[str, dict]]] = {}
        for k, rec in _peers.items():
            names = rec.get("names") or []
            latest_name = (names[-1] if names else "").strip()
            if not latest_name:
                continue
            by_name.setdefault(latest_name.casefold(), []).append((k, rec))

        removed = 0
        flagged = 0
        for _, group in by_name.items():
            if len(group) <= 1:
                continue
            # Sắp xếp mới nhất lên đầu
            group.sort(key=lambda item: float(item[1].get("last_seen") or 0), reverse=True)
            newest_key, newest_rec = group[0]
            flag_idx = 1
            for old_key, old_rec in group[1:]:
                msgs = _messages.get(old_key) or []
                if not msgs:
                    # Không có dữ liệu chat -> ghi đè/gộp thoải mái vào địa chỉ mới nhất
                    for n in old_rec.get("names") or []:
                        if n not in newest_rec["names"]:
                            newest_rec["names"].insert(0, n)
                    _messages.pop(old_key, None)
                    _peers.pop(old_key, None)
                    removed += 1
                else:
                    # Có dữ liệu chat -> gắn cờ (1), (2)... để phân biệt
                    old_rec["flag"] = flag_idx
                    flag_idx += 1
                    flagged += 1
            newest_rec.pop("flag", None)
        if removed or flagged:
            _autosave()
        return {"removed": removed, "flagged": flagged}
def load_settings() -> dict:
    """Lấy bản sao cấu hình hiện hành từ module settings."""
    try:
        from . import settings as _settings_mod
        if hasattr(_settings_mod, "snapshot") and callable(_settings_mod.snapshot):
            snap = _settings_mod.snapshot()
            if isinstance(snap, dict):
                return dict(snap)
    except Exception:
        pass
    return {}


def save_settings(data: dict) -> None:
    """Lưu dict cấu hình vào module settings và ghi ra đĩa."""
    if not isinstance(data, dict):
        return
    try:
        from . import settings as _settings_mod
        if hasattr(_settings_mod, "set_many") and callable(_settings_mod.set_many):
            _settings_mod.set_many(data)
        if hasattr(_settings_mod, "save") and callable(_settings_mod.save):
            _settings_mod.save()
    except Exception:
        pass

"""
Cấu hình người dùng — owner: Vũ.

Mọi thiết lập của giao diện nằm trong `.chat_data/config.json` (đã ignore trong
`.gitignore`). File này KHÔNG đụng tới socket, giao thức hay state mạng: nó chỉ
đọc/ghi một dict thuần và giữ vài giá trị phái sinh (port lắng nghe, cổng UDP)
để phần lưu lịch sử biết "danh tính mạng" của mình.

Cấu trúc:

    {
      "display_name": "Vũ",
      "theme": "dark-green",            # dark-green | cyan-blue | dracula | monochrome
      "bubble_style": "rounded",        # rounded | minimal
      "show_timestamps": true,
      "show_preview": true,
      "toast": true,
      "sound": true,
      "notify_presence": true,
      "desktop_notify": false,
      "downloads_dir": "./downloads",
      "per_peer_dirs": true,
      "auto_save_history": true,
      "nav_mode": "ctrl_b",             # ctrl_b | auto (cách phím điều hướng)
      "key_downloads": "c-j",
      "key_settings": "c-p",
      "key_history": "c-h",             # '' = tắt phím tắt
      ...
    }

`PERSISTED` là danh sách các khóa được ghi ra file; vài khóa chỉ sống trong RAM
(`name`, `tcp_port`, `udp_port`) vì chúng là tham số dòng lệnh, không phải tùy
chọn của người dùng.
"""

from __future__ import annotations

import copy
import threading
from pathlib import Path

try:
    from . import localstore
except ImportError:  # chạy `py src/lanchat.py`
    import localstore

# --------------------------------------------------------------- Hằng số ----
DATA_DIR = Path(".chat_data")
CONFIG_PATH = DATA_DIR / "config.json"
HISTORY_PATH = DATA_DIR / "history.json"
TRANSFERS_PATH = DATA_DIR / "transfers.json"

THEMES = {
    "dark-green": "Dark Green (mặc định)",
    "cyan-blue": "Cyan Blue",
    "dracula": "Dracula / Purple",
    "monochrome": "Monochrome",
}
BUBBLE_STYLES = {
    "rounded": "Bo góc đầy đủ",
    "minimal": "Tối giản không viền",
}
# Cách phím điều hướng (↑↓/Tab/Space/Enter) giành quyền với ô nhập liệu:
# - ctrl_b: nav mode thủ công — CHỈ Ctrl+B bật/tắt, phím khác không tắt.
# - auto:   như cũ — ô nhập rỗng thì phím là điều hướng, đang gõ thì thuộc ô nhập.
NAV_MODES = {
    "ctrl_b": "Ctrl+B (thủ công)",
    "auto": "Ô nhập rỗng (tự động)",
}

# Hàng đợi phím tắt gợi ý trong Settings (prompt_toolkit key name).
KEYBIND_CHOICES = ("c-j", "c-p", "c-h", "c-r", "c-t", "c-o", "f2", "f3", "f4", "", "")

BROADCAST_BAR_STYLES = {
    "blocks": "Khối vuông [██░]",
    "dots": "Chấm tròn [●●○]",
    "text": "Số giây (2.1s/3s)",
}

DEFAULTS = {
    "broadcast_decimals": 1,
    "show_fps": False,
    "ui_fps": 24,
    # Danh tính (RAM — lấy từ --name và --port khi khởi động)
    "name": "",
    "tcp_port": 5000,
    "udp_port": 9999,
    "broadcast_interval": 3,          # mặc định 3s
    "broadcast_bar_style": "blocks",  # blocks | dots | text
    # 1. Hiển thị
    "theme": "dark-green",
    "bubble_style": "rounded",
    "show_timestamps": True,
    "show_preview": True,
    "show_grid": True,
    # 2. Thông báo
    "toast": True,
    "sound": True,
    "notify_presence": True,
    "desktop_notify": False,
    # 3. Lưu trữ
    "downloads_dir": "./downloads",
    "per_peer_dirs": True,
    "auto_save_history": True,
    # 4. Phím tắt
    "nav_mode": "ctrl_b",
    "key_downloads": "c-j",
    "key_settings": "c-p",
    "key_history": "c-h",
}

PERSISTED = (
    "theme",
    "bubble_style",
    "show_timestamps",
    "show_preview",
    "show_grid",
    "toast",
    "sound",
    "notify_presence",
    "desktop_notify",
    "downloads_dir",
    "per_peer_dirs",
    "auto_save_history",
    "nav_mode",
    "key_downloads",
    "key_settings",
    "key_history",
    "broadcast_interval",
    "broadcast_bar_style",
    "broadcast_decimals",
    "ui_fps",
    "show_fps",
)

UI_FPS_CHOICES = (12, 24, 60)

ENCODING = "utf-8"

_lock = threading.RLock()
_data: dict = copy.deepcopy(DEFAULTS)
_loaded = False


# --------------------------------------------------------------- Cài đặt ----
def _coerce(key: str, value):
    """Ép giá trị đọc từ JSON về đúng kiểu của DEFAULTS; sai kiểu -> None."""
    default = DEFAULTS[key]
    if isinstance(default, bool):
        return value if isinstance(value, bool) else None
    if isinstance(default, int):
        return value if isinstance(value, int) and not isinstance(value, bool) else None
    if isinstance(default, str):
        return value if isinstance(value, str) else None
    return None


def sanitize(raw: dict) -> dict:
    """Áp DEFAULTS + kiểm tra từng khóa đã lưu; khóa lạ/bẩn bị bỏ qua."""
    data = copy.deepcopy(DEFAULTS)
    for key in PERSISTED:
        if key not in raw:
            continue
        value = _coerce(key, raw[key])
        if value is None:
            continue
        if key in ("theme", "bubble_style") and value not in (
            THEMES if key == "theme" else BUBBLE_STYLES
        ):
            continue
        if key == "nav_mode" and value not in NAV_MODES:
            continue
        if key == "ui_fps" and value not in UI_FPS_CHOICES:
            continue
        if key == "broadcast_decimals" and not 0 <= value <= 3:
            continue
        if key == "broadcast_bar_style" and value not in BROADCAST_BAR_STYLES:
            continue
        if key in ("key_downloads", "key_settings", "key_history"):
            value = " ".join(str(value).split())[:24]
        if key == "downloads_dir":
            value = value.strip() or DEFAULTS["downloads_dir"]
        data[key] = value
    return data


def load() -> None:
    """Nạp `.chat_data/config.json` (thiếu file = dùng mặc định). Idempotent."""
    global _data, _loaded
    with _lock:
        _data = sanitize(localstore.read_json(CONFIG_PATH, {}))
        _loaded = True


def _ensure_loaded() -> None:
    if not _loaded:
        load()


def save() -> bool:
    """Ghi các khóa PERSISTED. `name`/cổng không nằm trong file."""
    with _lock:
        payload = {key: _data[key] for key in PERSISTED}
    return localstore.write_json(CONFIG_PATH, payload)


def get(key: str):
    with _lock:
        _ensure_loaded()
        return _data.get(key, DEFAULTS.get(key))


def snapshot() -> dict:
    with _lock:
        _ensure_loaded()
        return dict(_data)


def set(key: str, value) -> None:
    if key not in DEFAULTS:
        raise KeyError(key)
    with _lock:
        _ensure_loaded()
        _data[key] = value


def set_many(values: dict) -> list:
    """Ghi nhiều khóa; trả danh sách khóa THẬT SỰ thay đổi (để UI biết áp dụng)."""
    changed = []
    with _lock:
        _ensure_loaded()
        for key, value in values.items():
            if key not in DEFAULTS:
                continue
            coerced = _coerce(key, value)
            if coerced is None:
                continue
            if _data.get(key) != coerced:
                _data[key] = coerced
                changed.append(key)
        return changed


def restore(values: dict) -> list:
    """Như set_many nhưng nhận cả dict đã sanitize (cho nút Hủy trong Settings)."""
    return set_many(values)


# --------------------------------------------------- Danh tính mạng (RAM) ----
def set_identity(name: str, tcp_port: int, udp_port: int) -> None:
    """Ghi danh tính mạng; lanchat.main() gọi ngay sau parse_args()."""
    with _lock:
        _ensure_loaded()
        _data["name"] = name
        _data["tcp_port"] = int(tcp_port)
        _data["udp_port"] = int(udp_port)


def identity() -> dict:
    """ip/tcp_port/udp_port/peer_id dùng làm khóa khôi phục lịch sử.

    `ip` để trống ("") nghĩa là "bất kỳ IP nào của máy này": lịch sử vẫn khớp
    khi Wi-Fi đổi địa chỉ, nhưng hai bản chạy cùng máy với cổng khác nhau vẫn
    tách dữ liệu đúng.
    """
    return {"ip": "", "tcp_port": get("tcp_port"), "udp_port": get("udp_port")}


def downloads_dir() -> Path:
    """Thư mục tải về (tương đối = tính từ thư mục chạy, như `downloads/` cũ)."""
    return Path(str(get("downloads_dir") or DEFAULTS["downloads_dir"])).expanduser()

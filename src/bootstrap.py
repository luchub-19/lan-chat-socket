"""
Khởi tạo dữ liệu cục bộ — owner: Vũ.

Chạy một lần lúc mở chương trình (trước khi bật UI):

1. Nạp `.chat_data/config.json`; nếu chưa có thì tạo từ mặc định + tên/cổng
   đang chạy (người dùng mở file ra là thấy ngay).
2. Bảo đảm `.gitignore` ở thư mục gốc có `.chat_data/`, `downloads/`, `*.db`,
   `history.json`, `config.json` — thêm dòng còn thiếu, không ghi đè file có sẵn.
3. Tạo `.chat_data/` với quyền hạn chế trên POSIX (chỉ mình đọc được) vì lịch
   sử chat có thể chứa nội dung riêng tư.

File này không đụng tới socket/giao thức; lanchat.main() gọi nó sau parse_args().
"""

from __future__ import annotations

import os

try:
    from . import settings
except ImportError:  # chạy `py src/lanchat.py`
    import settings

GITIGNORE_LINES = (".chat_data/", "downloads/", "*.db", "history.json", "config.json")


def _ensure_gitignore(root: str = ".") -> None:
    """Thêm các dòng còn thiếu vào `.gitignore` (giữ nguyên nội dung cũ)."""
    path = os.path.join(root, ".gitignore")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            existing = handle.read()
    except OSError:
        existing = ""
    known = {line.strip() for line in existing.splitlines()}
    missing = [line for line in GITIGNORE_LINES if line not in known]
    if not missing:
        return
    try:
        with open(path, "a", encoding="utf-8") as handle:
            if existing and not existing.endswith("\n"):
                handle.write("\n")
            header_needed = "# Dữ liệu cục bộ của LAN Chat" not in known
            if header_needed:
                handle.write("\n# Dữ liệu cục bộ của LAN Chat\n")
            for line in missing:
                handle.write(line + "\n")
    except OSError:
        return


def _ensure_data_dir() -> None:
    directory = settings.DATA_DIR
    try:
        directory.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            os.chmod(directory, 0o700)
    except OSError:
        return


def prepare(name: str, tcp_port: int, udp_port: int) -> None:
    """Nạp/tạo config, tạo `.chat_data/`, cập nhật `.gitignore`."""
    _ensure_data_dir()
    settings.load()
    settings.set_identity(name, tcp_port, udp_port)
    if not settings.CONFIG_PATH.exists():
        settings.save()
    _ensure_gitignore()

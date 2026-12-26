"""
Đọc/ghi JSON cục bộ an toàn cho Settings & Storage — owner: Vũ.

Hai module `settings.py` và `storage.py` đều cần một chỗ ghi file "an toàn":
ghi ra file tạm rồi `os.replace()` để không bao giờ để lại `config.json` /
`history.json` bị cắt ngang (mất điện, Ctrl+C giữa lúc ghi...).

File này KHÔNG đụng tới mạng, không import module nào khác của chương trình.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def read_json(path: Path, default: dict) -> dict:
    """Đọc `path`; file thiếu/hỏng/không phải object -> trả bản `default` mới."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return dict(default)
    return data if isinstance(data, dict) else dict(default)


def write_json(path: Path, data: dict) -> bool:
    """Ghi `data` ra `path` theo kiểu atomic. Trả False nếu IO lỗi (không ném)."""
    tmp_name = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(path.parent), prefix=".tmp-", suffix=".json"
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
        return True
    except OSError:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        return False

"""
Quyết định có thông báo hay không — owner: Vũ.

Tách khỏi UI để test được mà không cần terminal: hàm `wants(...)` trả về
"có nên bíp / có nên toast / có nên gửi OS notification" dựa trên Settings và
trạng thái hiện tại (đang ở tab nào, peer nào đang mở, mình đang away?).

Mọi thứ gọi ra OS (`winsound`, `notify-send`, …) nằm trong
`UI/systeminfo.py` và luôn chạy ở thread nền — file này không chặn UI.
"""

from __future__ import annotations

try:
    from . import settings
except ImportError:  # chạy `py src/lanchat.py`
    import settings


def wants(*, kind: str, focused_chat: bool, tab: str = "chat", away: bool = False,
          app_focused: bool = True) -> dict:
    """Trả {"toast": bool, "sound": bool, "desktop": bool} cho một sự kiện.

    kind: msg | file | presence
    Quy tắc (theo yêu cầu mục 4):
      * Tin của chính peer đang mở ở tab Chat và cửa sổ đang focus  -> im lặng.
      * Người dùng đang `/status away`                              -> tắt hết.
      * Settings bật/tắt từng kênh; presence chỉ có toast/desktop nếu bật
        "thông báo peer mới online/offline".
    """
    result = {"toast": False, "sound": False, "desktop": False}
    if away:
        return result
    if kind == "presence":
        if not settings.get("notify_presence"):
            return result
        result["toast"] = bool(settings.get("toast"))
        result["desktop"] = bool(settings.get("desktop_notify"))
        return result
    interrupting = (not focused_chat) or tab != "chat" or not app_focused
    if not interrupting:
        return result
    result["toast"] = bool(settings.get("toast"))
    result["sound"] = bool(settings.get("sound"))
    result["desktop"] = bool(settings.get("desktop_notify"))
    return result

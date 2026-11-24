"""
Thông tin hệ thống cho Top Status Bar — owner: Vũ.

Mọi thứ "gọi ra ngoài" (netsh, ping, notify-send, osascript, xdg-open) nằm ở
đây và **chạy trong thread riêng**: UI chỉ đọc giá trị đã cache, không bao giờ
chờ một lệnh hệ thống. Không có gì trong file này đụng tới socket của chương
trình hay sửa state mạng.

Phần "Broadcast" là một watchdog thuần Python (đọc `state.peers` + đồng hồ),
không mở socket: discovery.py vẫn là nơi duy nhất phát UDP.
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

def _fmt_broadcast_sec(val: float) -> str:
    try:
        _raw_d = settings.get("broadcast_decimals") if "settings" in globals() else None
        if _raw_d is None and "storage" in globals() and hasattr(storage, "load_settings"):
            _raw_d = storage.load_settings().get("broadcast_decimals")
        d = int(_raw_d if _raw_d is not None else 2)
    except Exception:
        d = 2
    d = max(0, min(3, d))
    return f"{max(0.0, float(val)):.{d}f}"


try:
    from .. import config, discovery, settings, state, storage
except ImportError:  # chạy `py src/lanchat.py`
    import config
    import discovery
    import settings
    import state
    import storage

IS_WINDOWS = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0


def _quiet_kwargs() -> dict:
    """Không bật cửa sổ console phụ trên Windows khi chạy lệnh nền."""
    if IS_WINDOWS:
        return {"creationflags": CREATE_NO_WINDOW}
    return {}


# --------------------------------------------------------------- Firewall ----
# Windows: kiểm tra bất đồng bộ bằng `netsh advfirewall`. Trên Linux/macOS
# hiển thị "N/A" như yêu cầu (không chạy lệnh hệ thống nào).
_firewall_state = {"value": "N/A", "checked": 0.0, "busy": False}
_firewall_lock = threading.Lock()
FIREWALL_TTL = 45.0
FIREWALL_TEXT = {
    "allowed": "ON (Allowed)",
    "check": "ON (Check!)",
    "off": "OFF",
    "na": "N/A",
    "wait": "checking…",
}


def _run(cmd: list[str], timeout: float = 4.0) -> str | None:
    try:
        done = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
            **_quiet_kwargs(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return (done.stdout or "") + "\n" + (done.stderr or "")


def _firewall_worker(port: int) -> None:
    value = "na"
    if IS_WINDOWS:
        raw = _run(["netsh", "advfirewall", "show", "currentprofile"])
        if raw is None:
            value = "na"
        else:
            state_match = re.search(r"State\s+(ON|OFF)", raw, re.IGNORECASE)
            if state_match and state_match.group(1).upper() == "OFF":
                value = "off"
            else:
                rules = _run(["netsh", "advfirewall", "firewall", "show", "rule", "name=all"])
                allowed = False
                if rules:
                    # Quy tắc Allow cho đúng cổng TCP của mình?
                    pattern = rf"LocalPort:\s+.*\b{port}\b"
                    for block in re.split(r"\n\s*\n", rules):
                        if (
                            "Allow" in block
                            and re.search(pattern, block)
                            and re.search(r"Protocol:\s+TCP", block, re.IGNORECASE)
                        ):
                            allowed = True
                            break
                    if not allowed:
                        # Quy tắc Allow cho cả chương trình python đang chạy?
                        exe = Path(sys.executable).name.lower()
                        allowed = any(
                            "Allow" in block
                            and exe
                            and exe in block.lower()
                            and "Program:" in block
                            for block in re.split(r"\n\s*\n", rules)
                        )
                value = "allowed" if allowed else "check"
    with _firewall_lock:
        _firewall_state["value"] = value
        _firewall_state["checked"] = time.monotonic()
        _firewall_state["busy"] = False


def refresh_firewall(force: bool = False) -> None:
    """Chạy kiểm tra ở background nếu cache cũ (> 45 s) hoặc `force`."""
    if not IS_WINDOWS:
        with _firewall_lock:
            _firewall_state["value"] = "na"
        return
    with _firewall_lock:
        if _firewall_state["busy"]:
            return
        age = time.monotonic() - _firewall_state["checked"]
        if not force and _firewall_state["checked"] and age < FIREWALL_TTL:
            return
        _firewall_state["busy"] = True
        if not _firewall_state["checked"]:
            _firewall_state["value"] = "wait"
    with state.lock:
        port = state.me["port"]
    threading.Thread(
        target=_firewall_worker, args=(port,), daemon=True, name="firewall-check"
    ).start()


def firewall_text() -> str:
    with _firewall_lock:
        return FIREWALL_TEXT.get(_firewall_state["value"], "N/A")


# ----------------------------------------------------------------- Signal ----
# RTT (ms) tới peer đang chọn: một lệnh `ping` ngắn ở background, cache 30 s.
_signal = {"peer": None, "rtt": None, "checked": 0.0, "busy": False}
_signal_lock = threading.Lock()
SIGNAL_TTL = 30.0


def _ping_worker(peer_key, count: int = 1) -> None:
    rtt = None
    target = str(peer_key[0])
    try:
        if IS_WINDOWS:
            raw = _run(["ping", "-n", str(count), "-w", "1200", target], timeout=4)
            found = re.findall(r"[=<]\s*(\d+)\s*ms", raw or "")
            rtt = int(found[-1]) if found else None
        else:
            raw = _run(["ping", "-c", str(count), "-W", "2", target], timeout=5)
            found = re.search(r"time[=<]\s*([\d.]+)\s*ms", raw or "")
            rtt = int(float(found.group(1))) if found else None
    except (OSError, ValueError, subprocess.SubprocessError):
        rtt = None
    with _signal_lock:
        _signal.update(peer=peer_key, rtt=rtt, checked=time.monotonic(), busy=False)


def refresh_signal(peer_key, force: bool = False) -> None:
    """Đo RTT tới `peer_key` ở background (tối đa 1 lệnh cùng lúc)."""
    if peer_key is None:
        return
    with _signal_lock:
        if _signal["busy"]:
            return
        fresh = (
            _signal["peer"] == peer_key
            and _signal["checked"]
            and time.monotonic() - _signal["checked"] < SIGNAL_TTL
        )
        if fresh and not force:
            return
        _signal["busy"] = True
    threading.Thread(target=_ping_worker, args=(peer_key,), daemon=True, name="signal-ping").start()


def signal_text(peer_key) -> str:
    """`Strong (4ms)` / `Fair (38ms)` / `Weak (120ms)` / `Idle`."""
    if peer_key is None:
        return "Idle"
    with _signal_lock:
        same_peer = _signal["peer"] == peer_key
        rtt = _signal["rtt"] if same_peer else None
    if rtt is None:
        return "Measuring…" if same_peer else "Idle"
    if rtt < 15:
        label = "Strong"
    elif rtt < 60:
        label = "Fair"
    else:
        label = "Weak"
    return f"{label} ({rtt}ms)"


# -------------------------------------------------------------- Broadcast ----
class BroadcastWatch:
    """Theo dõi nhịp phát UDP discovery mà không đụng vào socket.

    - Có HELLO mới từ bất kỳ peer nào  -> `Active (<n>s)`, n = số giây kể từ
      HELLO gần nhất (HELLO được phát mỗi `config.BROADCAST_INTERVAL` giây).
    - Không nghe được ai              -> `Listening` nếu vừa khởi động,
      `Quiet` khi đã im lặng vài chu kỳ.
    """

    def __init__(self) -> None:
        self.started = time.monotonic()
        self._lock = threading.Lock()
        self._seen = dict()
        self._last_hello = 0.0

    def tick(self) -> None:
        now = time.monotonic()
        with state.lock:
            snapshot = {
                key: info.get("last_seen", 0.0) for key, info in state.peers.items()
            }
        with self._lock:
            for key, stamp in snapshot.items():
                if self._seen.get(key) != stamp:
                    self._last_hello = now
                self._seen[key] = stamp
            for key in list(self._seen):
                if key not in snapshot:
                    self._seen.pop(key, None)

    def text(self) -> str:
        self.tick()
        with state.lock:
            has_peers = bool(state.peers)
        # Alive nếu socket discovery đang chạy hoặc có peer online; Offline nếu đã dừng
        alive = discovery._running() and (has_peers or (time.monotonic() - self.started >= 0))
        status_word = "Alive" if alive else "Offline"

        rem, total = discovery.broadcast_countdown()
        style = settings.get("broadcast_bar_style") or "blocks"
        ratio = max(0.0, min(1.0, rem / max(0.1, total)))
        width = 5
        filled = int(round(ratio * width))

        if style == "dots":
            bar = "●" * filled + "○" * (width - filled)
            return f"{status_word} [{bar}]"
        if style == "text":
            return f"{status_word} ({_fmt_broadcast_sec(rem)}s/{int(total)}s)"
        bar = "█" * filled + "░" * (width - filled)
        return f"{status_word} [{bar}] {int(rem) + 1 if rem > 0 else 0}s"


# --------------------------------------------------------------- Âm báo ----
def beep() -> None:
    """Bíp terminal; Windows dùng winsound.MessageBeep cho êm tai hơn."""
    if IS_WINDOWS:
        try:
            import winsound

            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            return
        except (ImportError, RuntimeError, OSError):
            pass
    try:
        sys.stderr.write("\a")
        sys.stderr.flush()
    except (OSError, ValueError):
        pass


# ---------------------------------------------- Thông báo desktop (OS) ----
def notify_desktop(title: str, message: str) -> None:
    """Gửi thông báo desktop ở background; im lặng nếu môi trường không hỗ trợ."""
    threading.Thread(
        target=_notify_worker, args=(title, message), daemon=True, name="os-notify"
    ).start()


def _notify_worker(title: str, message: str) -> None:
    message = re.sub(r"\s+", " ", message)[:180]
    if IS_WINDOWS:
        # PowerShell toast không cần cài thêm gói; lỗi thì thôi (best-effort).
        script = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications,"
            "ContentType=WindowsRuntime] > $null;"
            "$t=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
            "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
            "$x=$t.GetElementsByTagName('text');"
            "$x.Item(0).AppendChild($t.CreateTextNode('" + _ps_quote(title) + "')) > $null;"
            "$x.Item(1).AppendChild($t.CreateTextNode('" + _ps_quote(message) + "')) > $null;"
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
            "'LAN Chat').Show([Windows.UI.Notifications.ToastNotification]::new($t));"
        )
        _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=8)
        return
    if sys.platform == "darwin":
        script = f'display notification "{_as_quote(message)}" with title "{_as_quote(title)}"'
        _run(["osascript", "-e", script], timeout=6)
        return
    nudge = shutil.which("notify-send")
    if nudge:
        _run([nudge, title, message], timeout=6)
        return
    logger = shutil.which("logger")
    if logger:
        _run([logger, f"{title}: {message}"], timeout=4)


def _ps_quote(text: str) -> str:
    return text.replace("'", "''")


def _as_quote(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


# ------------------------------------------------------- Mở thư mục/file ----
def open_path(path: Path) -> bool:
    """Mở thư mục/file bằng ứng dụng của OS; False nếu không mở được."""
    target = str(path.expanduser())
    try:
        if IS_WINDOWS:
            os.startfile(target)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target], **_quiet_kwargs())
        else:
            opener = shutil.which("xdg-open")
            if opener is None:
                return False
            subprocess.Popen([opener, target], **_quiet_kwargs())
        return True
    except (OSError, subprocess.SubprocessError):
        return False


# ------------------------------------------------------------- Tóm tắt OS ----
def platform_label() -> str:
    """`Windows`, `macOS`, `Linux` — chỉ để hiển thị trong Settings."""
    system = platform.system()
    return {"Windows": "Windows", "Darwin": "macOS", "Linux": "Linux"}.get(system, system or "?")


def local_ip() -> str:
    """IP LAN chính của máy (chỉ để hiển thị; không gửi gói tin nào)."""
    import socket

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))  # UDP connect không gửi byte nào
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def disk_usage_string() -> str:
    return _human(disk_bytes())


def _human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def disk_bytes() -> int:
    try:
        return storage.downloads_size()
    except OSError:
        return 0

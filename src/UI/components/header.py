"""Header Tab Bar & Top Status Bar components."""
from __future__ import annotations

try:
    from ... import state, storage
except ImportError:
    import state
    import storage

TAB_CHAT = "chat"
TAB_HISTORY = "history"
TAB_SETTINGS = "settings"
TAB_DOWNLOADS = "downloads"
TAB_ORDER = (TAB_CHAT, TAB_HISTORY, TAB_SETTINGS, TAB_DOWNLOADS)
TAB_TITLES = {
    TAB_CHAT: "1. Chat",
    TAB_HISTORY: "2. History",
    TAB_SETTINGS: "3. Settings",
    TAB_DOWNLOADS: "4. Downloads",
}
TAB_SHORT_TITLES = {
    TAB_CHAT: "1.Chat",
    TAB_HISTORY: "2.Hist",
    TAB_SETTINGS: "3.Set",
    TAB_DOWNLOADS: "4.DL",
}


def tab_fragments(active: str, *, width: int = 100):
    """Thanh Tab trên cùng: tự rút gọn nhãn khi terminal hẹp (< 78 cột)."""
    compact = width < 78
    titles = TAB_SHORT_TITLES if compact else TAB_TITLES
    fragments = [("class:dim", " ")]
    for tab in TAB_ORDER:
        title = titles[tab]
        is_act = tab == active
        style = "class:tab.active" if is_act else "class:tab.inactive"
        label = f" ▸ {title} " if (is_act and not compact) else f" {title} "
        fragments.append((style, label))
        fragments.append(("class:dim", " " if compact else "  "))
    hint = "F1-F4 · Ctrl+↑↓←→" if not compact else "F1-F4"
    fragments.append(("class:tab.hint", hint))
    return fragments


def status_fragments(*, firewall: str, signal: str, broadcast: str,
                     compact: bool = False, width: int = 100):
    """Thanh thông số realtime: user/ports · firewall · signal · broadcast."""
    narrow = compact or width < 86
    with state.lock:
        name = state.me.get("name") or "?"
        status = state.me.get("status", "online")
        tcp_port = state.me.get("port", 0)
        udp_port = state.me.get("udp_port", 0)
    status_class = "class:status.ok" if status == "online" else "class:status.warn"
    dot = "●" if status == "online" else "◐"

    def ok(value: str) -> str:
        lowered = value.lower()
        if any(word in lowered for word in ("off", "offline", "fail", "weak", "quiet")):
            return "class:status.bad"
        if "fair" in lowered:
            return "class:status.warn"
        if any(word in lowered for word in ("n/a", "idle", "measuring", "checking",
                                            "listening", "check!")):
            return "class:status.label"
        return "class:status.ok"

    fragments = [
        ("", " "),
        ("class:accent", name),
        ("class:dim", " "),
        (status_class, f"{dot} {status}"),
        ("class:dim", "  ·  "),
        ("class:status.label", "TCP "),
        ("class:status.value", f":{tcp_port}"),
        ("class:dim", "  ·  "),
        ("class:status.label", "UDP "),
        ("class:status.value", f":{udp_port}"),
    ]
    if not narrow:
        fragments += [
            ("class:dim", "  ·  "),
            ("class:status.label", "Firewall: "),
            (ok(firewall), firewall),
            ("class:dim", "  ·  "),
            ("class:status.label", "Signal: "),
            (ok(signal), signal),
            ("class:dim", "  ·  "),
            ("class:status.label", "Broadcast: "),
            (ok(broadcast), broadcast),
        ]
    fragments.append(("", "  "))
    _st_fps = {}
    for _imp in ("from ... import settings as _s", "import settings as _s"):
        try:
            _ns = {}
            exec(_imp, _ns)
            _s = _ns.get("_s")
            if _s and hasattr(_s, "snapshot"):
                _st_fps = dict(_s.snapshot())
                break
        except Exception:
            pass
    if not _st_fps and hasattr(storage, "load_settings"):
        _st_fps = storage.load_settings() or {}
    _show_fps = bool(_st_fps.get("show_fps", True))
    if _show_fps and width >= 68:
        _fps_now = float(_st_fps.get("ui_fps", 24) or 24)
        fragments.extend([("class:dim", "·  FPS: "), ("class:ok", f"{_fps_now:.1f}")])
    return fragments

VALID_BROADCAST_STYLES = ("text", "blocks", "dots")


def normalize_broadcast_style(style: str | None) -> str:
    if isinstance(style, str):
        val = style.strip().lower()
        if val in VALID_BROADCAST_STYLES:
            return val
    return "text"


def get_header_config() -> dict:
    cfg = storage.load_settings()
    if not isinstance(cfg, dict):
        cfg = {}
    cfg["broadcast_bar_style"] = normalize_broadcast_style(
        cfg.get("broadcast_bar_style")
    )
    return cfg

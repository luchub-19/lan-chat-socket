"""UI-only unit & smoke tests for LAN Chat TUI/Plain components."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from compat import state  # noqa: E402
from UI import commands, theme, tui, ui, view  # noqa: E402
from UI.components import chat_view, header, keybar, sidebar, transfer_bar  # noqa: E402


def _flat_text(fragments) -> str:
    return "".join(chunk[1] for chunk in fragments)


def test_header_responsive_and_active_tab():
    wide = _flat_text(header.tab_fragments(view.TAB_CHAT, width=100))
    narrow = _flat_text(header.tab_fragments(view.TAB_SETTINGS, width=60))
    assert "1. Chat" in wide
    assert "Ctrl+↑↓←→" in wide
    assert "3.Set" in narrow
    assert "1. Chat" not in narrow


def test_status_bar_compact_mode():
    with state.lock:
        state.me["name"] = "Tester"
        state.me["status"] = "online"
        state.me["port"] = 5000
        state.me["udp_port"] = 9999
    wide = _flat_text(header.status_fragments(firewall="OK", signal="Strong", broadcast="Ready", width=110))
    narrow = _flat_text(header.status_fragments(firewall="OK", signal="Strong", broadcast="Ready", width=65))
    assert "Firewall:" in wide
    assert "Firewall:" not in narrow
    assert "Tester" in narrow


def test_peer_list_badges_and_multi_select():
    rows = [
        sidebar.PeerRow(
            key=("10.0.0.2", 5001),
            name="Alice",
            status="online",
            addr="10.0.0.2:5001",
            online=True,
            checked=True,
            active=True,
            unread=3,
            preview="Alice: xin chào",
        ),
        sidebar.PeerRow(
            key=("10.0.0.3", 5002),
            name="Bob",
            status="away",
            addr="10.0.0.3:5002",
            online=True,
            checked=False,
            active=False,
            unread=0,
            preview="",
        ),
    ]
    lines = sidebar.sidebar_lines(rows, width=30)
    rendered = "\n".join(_flat_text(line) for line in lines)
    assert "(3)" in rendered
    assert "[✓]" in rendered
    assert "●" in rendered
    assert "◐" in rendered
    assert "Đã chọn 1 peer" in rendered


def test_empty_states():
    empty_sidebar = "\n".join(_flat_text(l) for l in sidebar.sidebar_lines([]))
    assert "Chưa thấy ai online" in empty_sidebar

    empty_general = "\n".join(_flat_text(l) for l in chat_view.empty_chat_lines())
    assert "Chào mừng" in empty_general

    empty_peer = "\n".join(_flat_text(l) for l in chat_view.empty_chat_lines("Alice"))
    assert "Alice" in empty_peer


def test_message_wrapping_and_bubble_alignment():
    long_msg = "Đây là một tin nhắn rất dài dùng để kiểm tra khả năng tự động ngắt dòng theo chiều rộng khung chat."
    incoming = SimpleNamespace(mine=False, name="Alice", text=long_msg, ts="20:30")
    outgoing = SimpleNamespace(mine=True, name="Bạn", text="OK nhận được rồi!", ts="20:31")

    in_rows = chat_view.bubble(incoming, width=48, style="rounded")
    out_rows = chat_view.bubble(outgoing, width=48, style="rounded")

    assert len(in_rows) >= 4
    assert "Alice" in _flat_text(in_rows[0])
    assert out_rows[0][0][1].startswith(" ")


def test_transfer_bar_and_popup_cursor():
    t_rows = [
        transfer_bar.TransferRow(
            id="t1",
            file="report_final.pdf",
            direction="in",
            peer="Alice",
            done=512,
            total=1024,
            status="running",
            ts="20:30",
        ),
        transfer_bar.TransferRow(
            id="t2",
            file="notes.txt",
            direction="out",
            peer="Bob",
            done=1024,
            total=1024,
            status="done",
            ts="20:29",
        ),
    ]
    bar = _flat_text(transfer_bar.bar_fragments(t_rows, width=80, open_popup=False, focused=True))
    assert "▸" in bar
    assert "50%" in bar
    assert "[▼ (+1) · F7]" in bar

    popup = transfer_bar.transfer_popup_lines(t_rows, width=70, cursor=1)
    assert "▸" in _flat_text(popup[1])
    assert "✓ xong" in _flat_text(popup[1])


def test_keybar_context_hints():
    in_hint = _flat_text(keybar.keybar_fragments("input", view.TAB_CHAT, has_transfers=True))
    peer_hint = _flat_text(keybar.keybar_fragments("peers", view.TAB_CHAT))
    tr_hint = _flat_text(keybar.keybar_fragments("transfer", view.TAB_CHAT))
    assert "[Input]" in in_hint and "F7" in in_hint
    assert "[Peers]" in peer_hint and "Space" in peer_hint
    assert "[Transfer]" in tr_hint and "Enter/F7" in tr_hint


def test_commands_fuzzy_suggestion_and_help(monkeypatch):
    warnings = []
    panels = []
    monkeypatch.setattr(ui, "warn", lambda msg: warnings.append(msg))
    monkeypatch.setattr(ui, "help_panel", lambda rows, title="": panels.append((title, rows)))

    commands.handle_line("/hlep")
    assert warnings and "/help" in warnings[0]

    commands.handle_line("/help")
    assert panels and len(panels[0][1]) >= 10


def test_tui_app_smoke_construction():
    model = tui.ChatModel()
    model.add_log(tui.Entry("notice", "20:30", text="Khởi động TUI smoke test"))
    app = tui.TuiApp(model, lambda _line: None)
    assert app.focused_pane == "input"
    app._navigate_pane("up")
    assert app.focused_pane == "chat"
    app._navigate_pane("left")
    assert app.focused_pane == "peers"
    app._set_focus_pane("input")
    assert app.focused_pane == "input"
    assert len(theme.THEMES) >= 1

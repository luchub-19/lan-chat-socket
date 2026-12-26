"""Cross-platform UI & system compatibility tests (Windows, macOS, Linux)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import compat  # noqa: E402,F401
from UI import systeminfo, tui, ui  # noqa: E402
from UI.components import chat_view, transfer_bar  # noqa: E402


def _flat_text(fragments) -> str:
    return "".join(chunk[1] for chunk in fragments)


@pytest.mark.parametrize(
    ("platform_name", "expected_cmd"),
    [
        ("win32", "explorer"),
        ("darwin", "open"),
        ("linux", "xdg-open"),
    ],
)
def test_open_path_cross_platform(monkeypatch, tmp_path, platform_name, expected_cmd):
    """Kiểm tra hàm mở file/thư mục hệ thống trên Windows, macOS và Linux."""
    target = tmp_path / "downloads_test"
    target.mkdir()
    launched = []

    import shutil
    monkeypatch.setattr(sys, "platform", platform_name)
    monkeypatch.setattr(shutil, "which", lambda cmd: f"/usr/bin/{cmd}" if cmd == expected_cmd else None)
    monkeypatch.setattr(systeminfo, "IS_WINDOWS", platform_name == "win32", raising=False)
    monkeypatch.setattr(systeminfo, "IS_MAC", platform_name == "darwin", raising=False)
    monkeypatch.setattr(systeminfo, "IS_LINUX", platform_name == "linux", raising=False)

    if platform_name == "win32":
        monkeypatch.setattr(os, "startfile", lambda p: launched.append(("startfile", str(p))), raising=False)
    else:
        monkeypatch.delattr(os, "startfile", raising=False)

    monkeypatch.setattr(
        subprocess,
        "Popen",
        lambda args, **kwargs: launched.append(("popen", list(args))),
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **kwargs: launched.append(("run", list(args))) or SimpleNamespace(returncode=0),
    )

    ok = systeminfo.open_path(target)
    assert ok is True
    assert launched, f"Không gọi lệnh mở thư mục trên {platform_name}"
    method, cmd_or_path = launched[0]
    if platform_name == "win32":
        assert method in ("startfile", "popen", "run")
    else:
        assert Path(cmd_or_path[0]).name == expected_cmd


@pytest.mark.parametrize(
    ("sample_path", "expected_name"),
    [
        (r"C:\Users\Tester\Documents\bao_cao_mang.pdf", "bao_cao_mang.pdf"),
        ("/Users/tester/Downloads/tai_lieu_macos.zip", "tai_lieu_macos.zip"),
        ("/home/tester/lan-chat/du_an_linux.tar.gz", "du_an_linux.tar.gz"),
    ],
)
def test_transfer_bar_renders_os_paths_and_unicode(sample_path, expected_name):
    """Kiểm tra hiển thị tên file từ đường dẫn Windows/macOS/Linux trên thanh tiến độ."""
    row = transfer_bar.TransferRow(
        id="cross-1",
        file=Path(sample_path.replace("\\", "/")).name,
        direction="in",
        peer="Peer_OS",
        done=2048,
        total=4096,
        status="running",
        ts="20:45",
    )
    rendered = _flat_text(transfer_bar.bar_fragments([row], width=90))
    assert expected_name[:12] in rendered
    assert "50%" in rendered


@pytest.mark.parametrize("cols,rows", [(80, 24), (120, 35), (62, 18)])
def test_tui_modal_bounds_across_terminal_sizes(cols, rows):
    """Đảm bảo popup Help & Transfer không bao giờ tràn kích thước terminal mặc định của Windows/macOS/Linux."""
    model = tui.ChatModel()
    model.help_rows = [("/help", "Xem danh sách lệnh"), ("/send <file>", "Gửi file P2P")]
    app = tui.TuiApp(model, lambda _line: None)

    fake_output = SimpleNamespace(get_size=lambda: SimpleNamespace(columns=cols, rows=rows))
    # noinspection PyTypeChecker
    app._app = SimpleNamespace(output=fake_output, invalidate=lambda: None)

    w_h, h_h, top_h, left_h = app._center(78, 22)
    assert w_h <= cols - 2
    assert h_h <= rows - 2
    assert top_h >= 1 and left_h >= 1

    app.modal = "help"
    app._layout_modal()
    assert len(app.float_container.floats) == 2

    app.modal = "transfer"
    app._layout_modal()
    assert len(app.float_container.floats) == 2


def test_vietnamese_unicode_and_box_drawing_rendering():
    """Kiểm tra ngắt dòng tiếng Việt có dấu và khung bo tròn trên các terminal UTF-8."""
    msg = SimpleNamespace(
        mine=False,
        name="Đỗ Tấn Hoàng Vũ",
        text="Kiểm tra hiển thị tiếng Việt có dấu đầy đủ: ă, â, đ, ê, ô, ơ, ư trên Windows Terminal, iTerm2 và GNOME Terminal.",
        ts="20:50",
    )
    lines = chat_view.bubble(msg, width=54, style="rounded")
    rendered = "\n".join(_flat_text(line) for line in lines)
    assert "╭─" in rendered and "╰" in rendered
    assert "Đỗ Tấn Hoàng Vũ" in rendered
    assert "GNOME" in rendered and "Terminal." in rendered


def test_plain_fallback_mode_without_tty(capsys):
    """Kiểm tra chế độ Plain mode khi chạy qua SSH/CI không có màn hình TUI đầy đủ."""
    ui.warn("Cảnh báo mạng LAN")
    ui.error("Lỗi kết nối thử nghiệm")
    captured = capsys.readouterr()
    assert "Cảnh báo mạng LAN" in captured.out
    assert "Lỗi kết nối thử nghiệm" in captured.out

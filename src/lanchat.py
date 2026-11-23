"""
Điểm khởi động — owner: Vũ.

    py src/lanchat.py --name Vũ
    py src/lanchat.py --name Vũ --port 5001

File này chỉ: đọc tham số, điền state.me, mở cổng TCP, chạy discovery, rồi đưa
bàn phím cho ui.run_prompt(). Mọi logic nằm ở module khác:

    protocol.py     định dạng gói tin (UDP + TCP)     framing.py   khung TCP
    discovery.py    UDP presence                       chat.py      TCP chat
    filetransfer.py gửi/nhận file                      state.py     trạng thái chung
    UI/ui.py        in ra màn hình                     UI/commands.py  phân tích lệnh
"""

import argparse
import sys
from contextlib import nullcontext

from prompt_toolkit.patch_stdout import patch_stdout

# Dual import: package form (`python -m src.lanchat`) first, then the flat form
# used by `py src/lanchat.py`, where src/ itself is on sys.path.
try:
    from . import chat, config, discovery, protocol, state
    from .UI import commands, ui
except ImportError:
    import chat
    import config
    import discovery
    import protocol
    import state
    from UI import commands, ui


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="lanchat.py",
        description="LAN Chat & File Sharing — P2P trong mạng LAN (TCP + UDP)",
    )
    parser.add_argument("--name", required=True, help="tên hiển thị với người khác")
    parser.add_argument(
        "--port", type=int, default=config.TCP_PORT, help="cổng TCP lắng nghe (mặc định 5000)"
    )
    parser.add_argument(
        "--udp-port", type=int, default=config.UDP_PORT, help="cổng discovery (mặc định 9999)"
    )
    args = parser.parse_args(argv)

    args.name = args.name.strip()
    if not protocol.valid_name(args.name):
        parser.error(
            f"--name không được rỗng, không chứa '|' và tối đa {config.NAME_MAX} ký tự"
        )
    for flag, port in (("--port", args.port), ("--udp-port", args.udp_port)):
        if not protocol.valid_port(port):
            parser.error(f"{flag} phải trong khoảng 1..65535")
    return args


def _force_utf8_output() -> None:
    """Khi stdout bị pipe/redirect (test tự động), Windows dùng cp1252 -> lỗi
    UnicodeEncodeError với tiếng Việt. Ép UTF-8 cho chắc."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def main(argv=None) -> int:
    args = parse_args(argv)
    _force_utf8_output()

    with state.lock:
        state.me.update(
            name=args.name, port=args.port, udp_port=args.udp_port, status="online"
        )

    ui.banner(state.me)
    try:
        chat.start_acceptor(args.port)
    except OSError as exc:
        ui.error(str(exc))
        ui.warn("Port already in use? Try --port 5001 (or any free port).")
        return 1
    discovery.start_discovery()

    try:
        # patch_stdout chỉ có nghĩa khi có console thật; khi pipe/redirect thì
        # prompt_toolkit không tìm được Windows console buffer -> bỏ qua.
        # raw=True: ui.py tự ghi mã ANSI (màu). Mặc định raw=False sẽ đổi ESC
        # thành '?' (Vt100_Output.write) -> màn hình hiện "?[38;5;117m...".
        console = patch_stdout(raw=True) if sys.stdout.isatty() else nullcontext()
        with console:
            ui.run_prompt(commands.handle_line)
    except KeyboardInterrupt:
        pass
    finally:
        # Order matters: BYEUDP needs the sender socket, which stop() closes.
        state.shutdown.set()
        discovery.announce_quit()
        chat.close_all()
        discovery.stop()
        ui.goodbye(state.me)
    return 0


if __name__ == "__main__":
    sys.exit(main())

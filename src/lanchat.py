"""
Điểm khởi động — owner: Vũ.

    py src/lanchat.py --name Vũ
    py src/lanchat.py --name Vũ --port 5001

File này chỉ: đọc tham số, điền state.me, mở cổng TCP, chạy discovery, rồi đưa
bàn phím cho ui.run_prompt(). Mọi logic nằm ở module khác:

    protocol.py     định dạng gói tin (UDP + TCP)     framing.py   khung TCP
    discovery.py    UDP presence                       chat.py      TCP chat
    filetransfer.py gửi/nhận file                      state.py     trạng thái chung
    settings.py     .chat_data/config.json             storage.py   lịch sử cục bộ
    bootstrap.py    tạo .chat_data/ + .gitignore       UI/ui.py     in ra màn hình
    UI/commands.py  phân tích lệnh                  UI/tui.py       layout full-screen
"""

import argparse
import sys

# Dual import: package form (`python -m src.lanchat`) first, then the flat form
# used by `py src/lanchat.py`, where src/ itself is on sys.path.
try:
    from . import bootstrap, chat, config, discovery, protocol, state, storage
    from .UI import commands, ui
except ImportError:
    import bootstrap
    import chat
    import config
    import discovery
    import protocol
    import state
    import storage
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

    # Nạp .chat_data/config.json (hoặc tạo mới), tạo thư mục dữ liệu, và bảo
    # đảm .gitignore có đủ dòng. Không đụng gì tới socket.
    bootstrap.prepare(args.name, args.port, args.udp_port)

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

    # ui.run_prompt tự chọn TUI full-screen (terminal thật) hay chế độ plain
    # (stdin/stdout bị pipe). Không cần patch_stdout nữa: TUI quản lý toàn màn
    # hình, còn chế độ plain in thẳng ra stdout.
    try:
        ui.run_prompt(commands.handle_line)
    except KeyboardInterrupt:
        pass
    finally:
        # Order matters: BYEUDP needs the sender socket, which stop() closes.
        state.shutdown.set()
        discovery.announce_quit()
        chat.close_all()
        discovery.stop()
        storage.flush()                 # ghi nốt lịch sử + metadata truyền file
        ui.goodbye(state.me)
    return 0


if __name__ == "__main__":
    sys.exit(main())

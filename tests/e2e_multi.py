"""
Test Multi-Peer ở tầng giao diện: gửi 1 câu cho 2 peer nhưng KHÔNG tạo group.

    python tests/e2e_multi.py

Dùng socket TCP thật trong cùng tiến trình: dựng một "peer giả" nhận kết nối
cho mỗi người nhận, gắn socket vào `state.connections` đúng như `chat.open_chat`
làm, rồi gọi `chat.send_message()`. Kiểm tra:
  * mỗi peer nhận đúng MỘT frame `MSG|<len>` (1-1, không phải gói group)
  * lịch sử của từng peer có tin vừa gửi
  * tin gửi nhiều người hiện một bong bóng trong khung Multi-Peer
"""

from __future__ import annotations

import os
import socket
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
_TMP = tempfile.mkdtemp(prefix="lanchat-multi-")
os.chdir(_TMP)

import chat  # noqa: E402
import framing  # noqa: E402
import protocol  # noqa: E402
import settings  # noqa: E402
import state  # noqa: E402
import storage  # noqa: E402
from UI import commands, ui  # noqa: E402

FAILURES = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(("  ok   " if ok else "  FAIL ") + label + (f"  ({detail})" if detail else ""))
    if not ok:
        FAILURES.append(label)


def fake_peer(expected: list) -> socket.socket:
    """Peer giả: trả socket đã kết nối, và thread đọc các frame MSG."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    ready = threading.Event()
    result = {}

    def acceptor() -> None:
        ready.set()
        conn, _ = server.accept()
        result["conn"] = conn
        try:
            while True:
                header = framing.recv_line(conn)
                if header == protocol.BYE:
                    break
                length = protocol.parse_msg_length(header)
                expected.append(framing.recv_exact(conn, length).decode())
        except (OSError, ValueError, framing.ConnectionClosed):
            return

    threading.Thread(target=acceptor, daemon=True).start()
    ready.wait(2)
    client = socket.create_connection(server.getsockname(), timeout=3)
    time.sleep(0.1)
    return client


def main() -> int:
    settings.load()
    with state.lock:
        state.me.update(name="Vũ", port=5000, udp_port=9999, status="online")

    received_tuan, received_khanh = [], []
    sock_tuan = fake_peer(received_tuan)
    sock_khanh = fake_peer(received_khanh)

    key_tuan = ("127.0.0.1", 5401)
    key_khanh = ("127.0.0.1", 5402)
    with state.lock:
        state.connections[key_tuan] = {"sock": sock_tuan, "name": "Tuấn"}
        state.connections[key_khanh] = {"sock": sock_khanh, "name": "Khánh"}
        state.peers[key_tuan] = {"name": "Tuấn", "status": "online", "last_seen": time.time()}
        state.peers[key_khanh] = {"name": "Khánh", "status": "online", "last_seen": time.time()}
        state.multi.update({key_tuan, key_khanh})
        state.current = key_tuan

    from UI.tui import TuiApp

    app = TuiApp(commands.handle_line, sync_state=ui._sync_chat_histories, on_action=ui.handle_action)
    ui._app = app
    ui._tui_enabled = True

    ok = chat.send_message("họp lúc 8 nhé")
    time.sleep(0.6)

    check("send_message trả True", ok)
    check("Tuấn nhận đúng 1 tin", received_tuan == ["họp lúc 8 nhé"], str(received_tuan))
    check("Khánh nhận đúng 1 tin", received_khanh == ["họp lúc 8 nhé"], str(received_khanh))

    bubbles_tuan = [entry.text for entry in app.model.chat_for(key_tuan)]
    bubbles_khanh = [entry.text for entry in app.model.chat_for(key_khanh)]
    check("bong bóng ở cuộc chat với Tuấn", bubbles_tuan == ["họp lúc 8 nhé"], str(bubbles_tuan))
    check("bong bóng ở cuộc chat với Khánh", bubbles_khanh == ["họp lúc 8 nhé"], str(bubbles_khanh))
    multi_entries = app.model.multi_entries([key_tuan, key_khanh])
    check("khung Multi-Peer gộp 1 tin/lần gửi (2 peer -> 2 bong bóng)", len(multi_entries) == 2)

    for key in (key_tuan, key_khanh):
        stored = storage.history_for(storage.key_for(key))
        check(
            f"lịch sử riêng của {state.connections[key]['name']} có tin",
            [m["text"] for m in stored] == ["họp lúc 8 nhé"],
            str([m["text"] for m in stored]),
        )

    prompt = __import__("UI.view", fromlist=["view"]).prompt_text()
    check("prompt hiện đúng dạng [Tuấn],[Khánh] >", prompt.startswith("[Tuấn],[Khánh]"), prompt)

    # Bỏ tick 1 người -> gửi lại chỉ tới người còn lại
    with state.lock:
        state.multi.discard(key_tuan)
    received_tuan.clear()
    received_khanh.clear()
    chat.send_message("chỉ Khánh thấy câu này")
    time.sleep(0.5)
    check("bỏ tick Tuấn -> Tuấn không nhận", received_tuan == [], str(received_tuan))
    check("Khánh vẫn nhận", received_khanh == ["chỉ Khánh thấy câu này"], str(received_khanh))

    # /leave dọn multi
    commands.handle_line("/leave")
    with state.lock:
        multi_after = set(state.multi)
    check("/leave xoá chọn Multi-Peer", multi_after == set(), str(multi_after))

    ui._app = None
    storage.flush()
    print()
    if FAILURES:
        print(f"THẤT BẠI: {len(FAILURES)} mục -> {FAILURES}")
        return 1
    print("TẤT CẢ KIỂM TRA ĐỀU ĐẠT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

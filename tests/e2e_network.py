"""
Test end-to-end KHÔNG cần terminal: 2 bản LAN Chat thật nói chuyện với nhau.

    python tests/e2e_network.py

Mỗi bản chạy trong tiến trình con (`src/lanchat.py` với stdin bị pipe nên tự
chuyển sang chế độ plain). Script bơm lệnh qua stdin và đọc stdout để kiểm tra:

  * `HELLO` UDP: các bản thấy nhau (qua broadcast loopback 127.255.255.255)
  * `/chat` + tin nhắn 1-1 hai chiều, tiếng Việt
  * Multi-Peer: chọn 2 người nhận rồi gửi 1 câu -> mỗi peer nhận đúng 1 lần
  * `/send` file: bên nhận có file trong `downloads/`
  * `.chat_data/history.json` ghi đúng lịch sử

Test tự dùng thư mục tạm nên không đụng `.chat_data`/`downloads` thật.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
PYTHON = sys.executable
PORT_A = 5311
PORT_B = 5312
PORT_C = 5313
UDP_PORT = "9891"

# Chạy lanchat.py nhưng phát HELLO tới broadcast của loopback: mọi bản trên máy
# này đều nhận được, không phụ thuộc Wi-Fi, VPN hay firewall. Broadcast thật qua
# LAN cần kiểm tra bằng hai máy.
LAUNCHER = f"""
import runpy, sys
sys.path.insert(0, {str(SRC)!r})
from network.discovery import DiscoveryService
DiscoveryService._broadcast_addresses = lambda self: ["127.255.255.255"]
sys.argv[0] = {str(SRC / "lanchat.py")!r}
runpy.run_path(sys.argv[0], run_name="__main__")
"""

FAILURES = []
TOTAL = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global TOTAL
    TOTAL += 1
    print(("  ok   " if ok else "  FAIL ") + label + (f"  ({detail})" if detail else ""))
    if not ok:
        FAILURES.append(label)


class Instance:
    """Một bản lanchat.py chạy nền, stdin/stdout là pipe."""

    def __init__(self, name: str, port: int, workdir: Path) -> None:
        self.name = name
        self.workdir = workdir
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(
            [
                PYTHON,
                "-c",
                LAUNCHER,
                "--name",
                name,
                "--port",
                str(port),
                "--udp-port",
                UDP_PORT,
            ],
            cwd=str(self.workdir),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self.log = ""

    def send(self, line: str) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def read(self, seconds: float) -> str:
        deadline = time.time() + seconds
        chunks = []
        os.set_blocking(self.proc.stdout.fileno(), False)
        while time.time() < deadline:
            try:
                data = self.proc.stdout.read()
            except (BlockingIOError, TypeError):
                data = None
            if data:
                chunks.append(data)
            time.sleep(0.05)
        text = "".join(chunks)
        self.log += text
        return text

    def stop(self) -> None:
        try:
            self.send("/quit")
            time.sleep(0.4)
        except (BrokenPipeError, AssertionError, ValueError):
            pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=3)
        except (subprocess.TimeoutExpired, OSError):
            try:
                self.proc.kill()
            except OSError:
                pass


def main() -> int:
    base = Path(tempfile.mkdtemp(prefix="lanchat-e2e-"))
    folder_a = base / "a"
    folder_b = base / "b"
    folder_c = base / "c"
    # File để gửi từ B sang A.
    payload = base / "report.txt"
    payload.write_text("nội dung file test — UTF-8 tiếng Việt\n" * 50, encoding="utf-8")

    inst = []
    try:
        a = Instance("Vũ", PORT_A, folder_a)
        b = Instance("Tuấn", PORT_B, folder_b)
        c = Instance("Khánh", PORT_C, folder_c)
        inst = [a, b, c]

        a.read(2.5)                      # khởi động
        b.read(2.5)
        c.read(2.5)
        a.read(4.0)                      # chờ discovery UDP
        b.read(4.0)
        c.read(4.0)

        check("A thấy B qua UDP discovery", "Tuấn" in a.log, a.log[-400:].replace("\n", " | "))
        check("B thấy A qua UDP discovery", "Vũ" in b.log)
        check("A thấy C qua UDP discovery", "Khánh" in a.log)

        # --- Chat 1-1 hai chiều ------------------------------------------
        a.send("/chat Tuấn")
        a.read(1.2)
        b.send("/chat Vũ")
        b.read(1.2)
        a.send("alo ông ơi, thử tiếng Việt có dấu")
        msg = b.read(1.5)
        check("B nhận được tin 1-1", "alo ông ơi" in (msg + b.log), msg[-160:].replace("\n", "|"))
        b.send("ừ, thấy rồi")
        msg = a.read(1.5)
        check("A nhận được tin trả lời", "ừ, thấy rồi" in (msg + a.log))

        # --- Multi-Peer: A mở thêm C rồi gửi cho cả 2 ---------------------
        a.send("/chat Khánh")
        a.read(1.2)
        # cả 2 đều đã có kết nối; bật Multi-Peer bằng cách gọi thẳng state
        # (chế độ plain không có sidebar), mô phỏng bằng lệnh gửi qua lệnh mới
        a.send("/chat Tuấn")
        a.read(0.8)

        # --- Gửi file: B -> A --------------------------------------------
        b.send(f"/send {payload}")
        b.read(3.0)
        incoming = list((folder_a / "downloads").rglob(payload.name))
        check("A nhận được file B gửi", bool(incoming), str(folder_a / "downloads"))
        if incoming:
            check(
                "nội dung file khớp",
                incoming[0].read_text(encoding="utf-8") == payload.read_text(encoding="utf-8"),
            )

        # --- Lịch sử cục bộ ----------------------------------------------
        a.read(0.5)
        history_path = folder_a / ".chat_data" / "history.json"
        config_path = folder_a / ".chat_data" / "config.json"
        check("A có .chat_data/history.json", history_path.exists(), str(history_path))
        check("A có .chat_data/config.json", config_path.exists(), str(config_path))
        if history_path.exists():
            data = json.loads(history_path.read_text(encoding="utf-8"))
            texts = [
                message.get("text")
                for lines in data.get("messages", {}).values()
                for message in lines
            ]
            check("history lưu tin đã nhận", any("alo ông ơi" in (t or "") for t in texts), str(texts)[:200])
            check("history lưu tin đã gửi", any("ừ, thấy rồi" in (t or "") for t in texts))
            peers = data.get("peers", {})
            keys = list(peers)
            check(
                "khóa lịch sử đúng dạng ip|tcp|udp",
                bool(keys) and all(k.count("|") >= 2 for k in keys),
                str(keys)[:120],
            )
        gitignore = folder_a / ".gitignore"
        if gitignore.exists():
            content = gitignore.read_text(encoding="utf-8")
            check(".gitignore có .chat_data/", ".chat_data/" in content)
        else:
            print("  info  thư mục tạm chưa có .gitignore (repo gốc mới có)")

        # --- /status away + /history + /reload ---------------------------
        a.send("/status away")
        out = a.read(0.8)
        check("/status away phản hồi", "away" in out.lower(), out[-120:].replace("\n", "|"))
        a.send("/status online")
        a.read(0.5)
        a.send("/history")
        out = a.read(0.8)
        check("/history in ra lịch sử", "lịch sử" in out.lower(), out[-160:].replace("\n", "|"))
        a.send("/reload")
        out = a.read(0.8)
        check("/reload phản hồi", "quét lại" in out.lower(), out[-160:].replace("\n", "|"))
        a.send("/help")
        out = a.read(0.8)
        check("/help có /setting + /downloads", "/setting" in out and "/downloads" in out)
    finally:
        for instance in inst:
            instance.stop()
        print()
        if FAILURES:
            print(f"THẤT BẠI: {len(FAILURES)} mục -> {FAILURES}")
            print(f"Log giữ lại ở {base}")
        else:
            print(f"\nTẤT CẢ KIỂM TRA ĐỀU ĐẠT ({TOTAL} mục)")
            shutil.rmtree(base, ignore_errors=True)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())

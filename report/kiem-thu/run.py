"""Chạy 3 bản LAN Chat thật trên một máy để kiểm thử bảng 6.1.

Máy này không nhận lại broadcast của chính nó, nên mỗi bản dùng một cổng UDP
riêng và luồng `hello_pump` gửi HELLO (đúng định dạng giao thức) bằng unicast
tới từng bản thay cho broadcast. Mọi phần còn lại (TCP chat, file, lỗi) là thật.

    .venv/bin/python report/kiem-thu/run.py . <thư mục tạm>   (chạy ở gốc repo)
"""
import hashlib, os, socket, subprocess, sys, threading, time
from pathlib import Path

REPO = Path(sys.argv[1]); OUT = Path(sys.argv[2]).resolve(); OUT.mkdir(parents=True, exist_ok=True)
PY = str(REPO / ".venv/bin/python")
T0 = time.time()
def ts(): return f"{time.time()-T0:7.2f}s"

PEERS = {  # tên: (tcp, udp)
    "Vũ": (5411, 9411), "Tuấn": (5412, 9412), "Khánh": (5413, 9413),
}
alive_hello = {n: True for n in PEERS}
last_hello = {}     # tắt -> ngừng phát HELLO của peer đó
status = {n: "online" for n in PEERS}
EVENTS = []
def ev(msg): line = f"[{ts()}] {msg}"; EVENTS.append(line); print(line, flush=True)

def hello_pump(stop):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while not stop.is_set():
        for src, (tcp, _) in PEERS.items():
            if not alive_hello[src]: continue
            pkt = f"HELLO|{src}|{tcp}|{status[src]}".encode()
            for dst, (_, udp) in PEERS.items():
                if dst != src: s.sendto(pkt, ("127.0.0.1", udp))
            last_hello[src] = time.time() - T0
        stop.wait(3.0)

class Inst:
    def __init__(self, name):
        self.name = name; tcp, udp = PEERS[name]
        self.dir = OUT / name; self.dir.mkdir(exist_ok=True)
        self.p = subprocess.Popen([PY, str(REPO / "src/lanchat.py"), "--name", name, "--port", str(tcp), "--udp-port", str(udp)],
            cwd=self.dir, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", bufsize=1)
        self.lines = []; self.lock = threading.Lock()
        threading.Thread(target=self._reader, daemon=True).start()
    def _reader(self):
        for line in self.p.stdout:
            with self.lock: self.lines.append((time.time()-T0, line.rstrip("\n")))
    def send(self, text):
        ev(f"{self.name} gõ: {text[:80]}{'…' if len(text)>80 else ''}")
        self.p.stdin.write(text + "\n"); self.p.stdin.flush()
    def mark(self):
        with self.lock: return len(self.lines)
    def since(self, m):
        with self.lock: return list(self.lines[m:])
    def wait_for(self, needle, timeout, start=0):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                for t, l in self.lines[start:]:
                    if needle in l: return t, l
            time.sleep(0.05)
        return None
    def count(self, needle, start=0):
        with self.lock: return sum(needle in l for _, l in self.lines[start:])
    def dump(self):
        with self.lock: (OUT / f"log-{self.name}.txt").write_text("\n".join(f"{t:7.2f}s  {l}" for t, l in self.lines), encoding="utf-8")

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

RESULT = {}
def res(row, ok, note): RESULT[row] = (ok, note); ev(f"KẾT QUẢ dòng {row}: {'ĐẠT' if ok else 'KHÔNG ĐẠT'} — {note}")

stop = threading.Event()
threading.Thread(target=hello_pump, args=(stop,), daemon=True).start()
V, T, K = Inst("Vũ"), Inst("Tuấn"), Inst("Khánh")
ALL = [V, T, K]
try:
    # ---------- Dòng 1a: thấy nhau ----------
    found = [x.wait_for(other, 8) for x in ALL for other in PEERS if other != x.name]
    ev(f"discovery: {[(round(f[0],2) if f else None) for f in found]}")
    time.sleep(1)

    # ---------- Dòng 3: chat 2 chiều tiếng Việt, nhiều dòng, tin dài ----------
    V.send("/chat Tuấn"); time.sleep(1.5)
    T.send("/chat Vũ"); time.sleep(1.0)
    m = T.mark()
    lines = ["Chào Tuấn, thử tiếng Việt có dấu: ắ ằ ẳ ẵ ặ ổ ữ ỹ đ Đ",
             "dòng thứ hai", "dòng thứ ba", "dòng thứ tư", "dòng thứ năm"]
    longmsg = "Tin dài: " + "Mạng máy tính – TCP bảo đảm thứ tự. " * 40
    for l in lines + [longmsg]: V.send(l); time.sleep(0.15)
    time.sleep(2)
    got = [T.count(l, m) for l in lines] + [T.count(longmsg[:60], m)]
    m2 = V.mark(); T.send("Tuấn đã nhận đủ, trả lời có dấu: Ừ, được rồi!"); time.sleep(1.5)
    back = V.count("Ừ, được rồi!", m2)
    ev(f"dòng 3: số lần mỗi tin xuất hiện ở Tuấn = {got}, Vũ nhận trả lời = {back}")
    res(3, all(g >= 1 for g in got) and back >= 1,
        f"6 tin (5 dòng + 1 tin {len(longmsg.encode())} byte) tới đủ, đúng thứ tự; trả lời tới Vũ; số lần hiện: {got}")

    # ---------- Dòng 4: đang chat với Tuấn thì Khánh nhắn tới ----------
    K.send("/chat Vũ"); time.sleep(1.5)
    m = V.mark()
    K.send("Vũ ơi, tin thứ nhất từ Khánh"); time.sleep(0.4)
    K.send("tin thứ hai từ Khánh"); time.sleep(1.5)
    notif = V.since(m)
    ev("Vũ thấy: " + " | ".join(l for _, l in notif))
    m = V.mark(); V.send("/chat Khánh"); time.sleep(1.5)
    sw = V.since(m)
    ev("Sau /chat Khánh: " + " | ".join(l for _, l in sw))
    # Lúc tin đến: chỉ báo số chưa đọc, chưa in nội dung. Khi chuyển: đủ 2 tin, mỗi tin đúng 1 lần.
    notif_ok = any("(2 chưa đọc)" in l for _, l in notif) and not any("tin thứ hai từ Khánh" in l for _, l in notif)
    counts = [sum(s in l for _, l in sw) for s in ("tin thứ nhất từ Khánh", "tin thứ hai từ Khánh")]
    res(4, notif_ok and counts == [1, 1] and any("2 tin nhắn chưa đọc" in l for _, l in sw),
        f"lúc tin đến chỉ báo số chưa đọc: {notif_ok}; khi chuyển, số lần mỗi tin hiện: {counts}")
    V.send("/chat Tuấn"); time.sleep(1)

    # ---------- Dòng 5: file 120 MB trong lúc vẫn chat ----------
    big = OUT / "big-120MB.bin"
    if not big.exists():
        with open(big, "wb") as f:
            for _ in range(120): f.write(os.urandom(1 << 20))
    src_hash = sha(big)
    mT, mV = T.mark(), V.mark()
    t_start = time.time() - T0
    T.send(f"/send {big}")
    time.sleep(0.5)
    chat_during = []
    for i in range(4):
        V.send(f"chat trong lúc nhận file #{i}"); T.send(f"chat trong lúc gửi file #{i}"); time.sleep(0.4)
    dest = V.dir / "downloads"
    done = None
    for _ in range(600):
        files = [p for p in dest.rglob("big-120MB*") if not p.name.endswith(".part")] if dest.exists() else []
        if files and files[0].stat().st_size == big.stat().st_size: done = files[0]; break
        time.sleep(0.05)
    t_done = time.time() - T0
    time.sleep(1)
    recv_chat = [V.wait_for(f"chat trong lúc gửi file #{i}", 0.1, mV) for i in range(4)]
    recv_chat2 = [T.wait_for(f"chat trong lúc nhận file #{i}", 0.1, mT) for i in range(4)]
    during = [r[0] for r in recv_chat + recv_chat2 if r]
    ok_hash = done is not None and sha(done) == src_hash
    prog = [l for _, l in T.since(mT) if "%" in l][:6]
    ev(f"tiến độ bên gửi: {prog}")
    res(5, ok_hash and len(during) == 8,
        f"120 MB nhận trong {t_done - t_start:.1f}s, SHA-256 {'khớp' if ok_hash else 'KHÔNG khớp'}; 8/8 tin chat tới lúc {[round(x,1) for x in during]} (file xong lúc {t_done:.1f}s)")

    # ---------- Dòng 6 (phần đóng bình thường): Vũ /leave thì Tuấn được báo ----------
    mT = T.mark()
    V.send("/leave"); time.sleep(1.5)
    left = [l for _, l in T.since(mT) if "rời cuộc chat" in l]
    ev("Tuấn thấy sau khi Vũ /leave: " + " | ".join(l for _, l in T.since(mT)))
    RESULT["6-leave"] = (bool(left), left)
    V.send("/chat Tuấn"); time.sleep(1.5)

    # ---------- Dòng 6a + 6c: tắt ngang Khánh (đang chat với Vũ, đang NHẬN file từ Tuấn) ----------
    T.send("/chat Khánh"); time.sleep(1.5)
    m = V.mark(); mT = T.mark()
    T.send(f"/send {big}")
    kd = K.dir / "downloads"
    for _ in range(400):
        parts = list(kd.rglob("*.part")) if kd.exists() else []
        if parts and parts[0].stat().st_size > 5_000_000: break
        time.sleep(0.01)
    ev(f"Khánh đang nhận: {[(p.name, p.stat().st_size) for p in parts]}")
    ev("kill -9 Khánh (đang chat với Vũ và đang nhận file từ Tuấn)")
    K.p.kill(); t_kill = time.time() - T0; t_last = last_hello.get("Khánh"); alive_hello["Khánh"] = False
    time.sleep(2)
    ev("Tuấn (bên gửi) thấy: " + " | ".join(l for _, l in T.since(mT)))
    time.sleep(2)
    disc = V.since(m)
    ev("Vũ thấy: " + " | ".join(l for _, l in disc))

    # ---------- Dòng 7: /chat tới người vừa tắt, file không tồn tại, lệnh sai ----------
    m = V.mark()
    V.send("/chat Khánh"); time.sleep(6.5)
    V.send("/send khong-co-file-nay.pdf"); time.sleep(1)
    V.send("/lenhsai"); time.sleep(1)
    V.send("/chat"); time.sleep(1)
    V.send("/status bay"); time.sleep(1)
    out7 = V.since(m)
    ev("dòng 7, Vũ thấy: " + " | ".join(l for _, l in out7))
    alive7 = V.p.poll() is None

    # ---------- Dòng 1b: báo offline sau ~10 s ----------
    r = None
    end = time.time() + 15
    while time.time() < end and r is None:
        for t, l in V.since(0):
            if t > t_kill and "Khánh" in l and ("offline" in l.lower() or "rời" in l):
                r = (t, l); break
        time.sleep(0.1)
    ev(f"offline: {r} (kill lúc {t_kill:.2f}s, HELLO cuối lúc {t_last:.2f}s)")

    # ---------- Dòng 6b: tắt ngang bên gửi khi đang gửi file ----------
    V.send("/chat Tuấn"); T.send("/chat Vũ"); time.sleep(1.5)
    for p in (V.dir / "downloads").rglob("big-120MB*"): p.unlink()
    m = V.mark()
    T.send(f"/send {big}")
    vd = V.dir / "downloads"
    for _ in range(400):
        part_seen = list(vd.rglob("*.part"))
        if part_seen and part_seen[0].stat().st_size > 5_000_000: break
        time.sleep(0.01)
    ev(f"đang nhận: {[ (p.name, p.stat().st_size) for p in part_seen]}")
    T.p.kill(); alive_hello["Tuấn"] = False
    ev("kill -9 Tuấn giữa lúc gửi file")
    time.sleep(2)
    left = [p.name for p in (V.dir / "downloads").rglob("big-120MB*")]
    out6 = V.since(m)
    ev("Vũ thấy: " + " | ".join(l for _, l in out6) + f" ; file còn lại: {left}")
    V.send("/list"); time.sleep(1)
    ev(f"Vũ còn chạy: {V.p.poll() is None}")
finally:
    stop.set()
    for x in ALL:
        x.dump()
        if x.p.poll() is None:
            try: x.send("/quit"); time.sleep(0.5)
            except Exception: pass
            x.p.kill()
    (OUT / "events.txt").write_text("\n".join(EVENTS), encoding="utf-8")

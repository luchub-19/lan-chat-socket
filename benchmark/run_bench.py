"""Benchmark hiệu năng TUI (24 FPS), CPU/RAM cho LAN Chat.

Chạy từ thư mục gốc dự án:
    py ./benchmark/run_bench.py
    py ./benchmark/run_bench.py --fps 24 --seconds 5 --messages 500
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

try:
    import psutil
except ImportError:
    psutil = None

from compat import settings, state  # noqa: E402
from UI import tui, view


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, int(round((pct / 100.0) * (len(sorted_vals) - 1))))
    return sorted_vals[idx]


def _seed_fake_data(app: tui.TuiApp, peer_count: int, msg_count: int) -> None:
    now = time.time()
    with state.lock:
        for i in range(peer_count):
            key = (f"192.168.1.{10 + i}", 9000 + i)
            state.peers[key] = {
                "name": f"Peer_{i + 1}",
                "tcp_port": 9000 + i,
                "udp_port": 9999,
                "status": "online",
                "last_seen": now - i,
            }
            if i == 0:
                state.current = key

    first_key = ("192.168.1.10", 9000)
    for m in range(msg_count):
        app.model.add_chat(
            first_key,
            tui.Entry(
                kind="msg",
                ts="19:30",
                text=f"Tin nhắn kiểm thử hiệu năng số #{m + 1} - kiểm tra wrap dòng và bong bóng chat.",
                name="Peer_1" if m % 2 else "Vu2",
                mine=(m % 2 == 0),
                peer=first_key,
            ),
            pin=True,
        )


def bench_tab(app: tui.TuiApp, tab: str, frames: int, width: int = 120, height: int = 35) -> dict:
    app.set_tab(tab)
    times_ms: list[float] = []
    for _ in range(frames):
        t0 = time.perf_counter()
        app._before_render()
        app._chat.create_content(width, height)
        times_ms.append((time.perf_counter() - t0) * 1000.0)

    s = sorted(times_ms)
    return {
        "tab": tab,
        "frames": frames,
        "avg_ms": statistics.mean(times_ms),
        "p95_ms": _percentile(s, 95),
        "max_ms": max(times_ms),
    }


def bench_realtime_loop(app: tui.TuiApp, target_fps: int, seconds: float) -> dict:
    app.set_tab(view.TAB_CHAT)
    interval = 1.0 / max(1, target_fps)
    total_frames = int(target_fps * seconds)
    frame_costs_ms: list[float] = []

    proc = psutil.Process(os.getpid()) if psutil else None
    if proc:
        proc.cpu_percent(interval=None)
    cpu_t0 = time.process_time()
    wall_t0 = time.perf_counter()

    for _ in range(total_frames):
        f0 = time.perf_counter()
        app._before_render()
        app._chat.create_content(120, 35)
        cost = time.perf_counter() - f0
        frame_costs_ms.append(cost * 1000.0)
        remain = interval - cost
        if remain > 0:
            time.sleep(remain)

    wall_elapsed = time.perf_counter() - wall_t0
    cpu_elapsed = time.process_time() - cpu_t0
    cpu_pct = proc.cpu_percent(interval=None) if proc else (cpu_elapsed / max(1e-6, wall_elapsed)) * 100.0
    rss_mb = (proc.memory_info().rss / (1024 * 1024)) if proc else 0.0

    return {
        "target_fps": target_fps,
        "actual_fps": total_frames / max(1e-6, wall_elapsed),
        "budget_ms": interval * 1000.0,
        "avg_cost_ms": statistics.mean(frame_costs_ms),
        "max_cost_ms": max(frame_costs_ms),
        "cpu_pct": cpu_pct,
        "rss_mb": rss_mb,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark hiệu năng LAN Chat TUI")
    parser.add_argument("--fps", type=int, default=24, help="FPS mục tiêu (mặc định: 24)")
    parser.add_argument("--seconds", type=float, default=4.0, help="Thời gian chạy vòng lặp thực tế (giây)")
    parser.add_argument("--peers", type=int, default=15, help="Số lượng peer giả lập")
    parser.add_argument("--messages", type=int, default=400, help="Số lượng tin nhắn giả lập")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="lanchat_bench_") as tmpdir:
        # storage reads its paths from settings: redirect them away from real data.
        settings.DATA_DIR = Path(tmpdir)
        settings.CONFIG_PATH = settings.DATA_DIR / "config.json"
        settings.HISTORY_PATH = settings.DATA_DIR / "history.json"
        settings.TRANSFERS_PATH = settings.DATA_DIR / "transfers.json"

        app = tui.TuiApp(on_line=lambda _: None)
        _seed_fake_data(app, peer_count=args.peers, msg_count=args.messages)

        print("=" * 68)
        print(f" LAN CHAT BENCHMARK · Target: {args.fps} FPS (Ngưỡng: {float(1000.0 / args.fps):.2f} ms/frame)")
        print(f" Dữ liệu giả lập: {args.peers} peers · {args.messages} tin nhắn")
        print("=" * 68)

        rt = bench_realtime_loop(app, target_fps=args.fps, seconds=args.seconds)
        print(f"\n[1] Vòng lặp thời gian thực ({args.seconds:.1f}s):")
        print(f"    • FPS thực tế      : {rt['actual_fps']:.2f} / {rt['target_fps']} FPS")
        print(f"    • Chi phí/frame    : avg = {rt['avg_cost_ms']:.2f} ms | max = {rt['max_cost_ms']:.2f} ms")
        print(f"    • Tải CPU tiến trình: {rt['cpu_pct']:.2f}%")
        if rt["rss_mb"] > 0:
            print(f"    • Bộ nhớ RAM (RSS) : {rt['rss_mb']:.1f} MB")

        print("\n[2] Tốc độ render thuần từng Tab (100 frames/tab):")
        budget = 1000.0 / args.fps
        for tab in (view.TAB_CHAT, view.TAB_HISTORY, view.TAB_SETTINGS, view.TAB_DOWNLOADS):
            res = bench_tab(app, tab, frames=100)
            status = "OK" if res["p95_ms"] < budget else "CHẬM (Vượt ngưỡng FPS)"
            print(
                f"    • {res['tab']:<10} : avg = {res['avg_ms']:5.2f} ms | "
                f"p95 = {res['p95_ms']:5.2f} ms | max = {res['max_ms']:5.2f} ms  [{status}]"
            )
        print("=" * 68)


if __name__ == "__main__":
    main()

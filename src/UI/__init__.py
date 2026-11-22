"""
Gói giao diện terminal của LAN Chat — owner: Vũ.

Gồm:
    ui.py       — banner, prompt, panel, tiến độ, show() có lock
    commands.py — phân tích lệnh /list, /chat, /send, /leave, /status, /help, /quit

Entry point vẫn là `lanchat.py` ở thư mục gốc: `py lanchat.py --name Vũ`.
Các module khác dùng: `from src.UI import ui` hoặc `from UI import ui`.
"""

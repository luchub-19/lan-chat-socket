"""
Gói giao diện terminal của LAN Chat — owner: Vũ.

Gồm:
    ui.py       — banner, prompt, panel, tiến độ, show() có lock
    commands.py — phân tích lệnh /list, /chat, /send, /leave, /status, /help, /quit

Entry point là `src/lanchat.py`: `py src/lanchat.py --name Vũ`.
Các module khác trong src/ dùng: `from .UI import ui`, fallback `from UI import ui`
(xem đầu src/chat.py).
"""

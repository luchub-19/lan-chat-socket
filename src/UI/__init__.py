"""
Gói giao diện terminal của LAN Chat — owner: Vũ.

Gồm:
    ui.py       — lớp hiển thị: TUI full-screen hoặc plain, dịch thông báo,
                  bỏ qua lỗi 10053 khi tự /leave
    tui.py      — layout prompt_toolkit: header, Online peers, chat bong bóng,
                  ô nhập, modal /help
    commands.py — phân tích lệnh /list, /chat, /send, /leave, /status, /help, /quit

Entry point là `src/lanchat.py`: `py src/lanchat.py --name Vũ`.
Các module khác trong src/ dùng: `from .UI import ui`, fallback `from UI import ui`
(xem đầu src/chat.py).
"""

import socket

# Setup UDP socket for broadcasting
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

# 0.0.0.0 listens to all available network adapters
sock.bind(("0.0.0.0", 37020))

print("Listening for broadcasts on port 37020...")

while True:
    data, addr = sock.recvfrom(1024)
    print(f"Received '{data.decode()}' from {addr[0]}")

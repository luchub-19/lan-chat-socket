import socket
import time
import psutil

def get_broadcast_addresses():
    """Finds all IPv4 broadcast addresses natively on Windows, macOS, and Linux."""
    broadcast_ips = []

    # Fetch all network interfaces and their addresses
    interfaces = psutil.net_if_addrs()

    for interface_name, addresses in interfaces.items():
        for addr in addresses:
            # Check if the address is IPv4 (AF_INET) and has a broadcast address
            if addr.family == socket.AF_INET and addr.broadcast:
                # Exclude the local loopback interface (127.0.0.1)
                if addr.address != '127.0.0.1':
                    broadcast_ips.append(addr.broadcast)

    return broadcast_ips

# Set up the UDP socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

print("Broadcasting...")

while True:
    bcast_ips = get_broadcast_addresses()

    for ip in bcast_ips:
        try:
            sock.sendto(b"Hello", (ip, 37020))
            print(f"Sent broadcast to {ip}")
        except PermissionError:
            # Some OS configurations restrict broadcasting on certain virtual adapters
            pass
        except OSError as e:
            # Catch instances where a network adapter is completely disconnected
            pass

    time.sleep(2)

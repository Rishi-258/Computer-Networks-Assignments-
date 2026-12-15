import socket
import sys

host = "127.0.0.1"
port = 65432

username = sys.argv[1]
password = sys.argv[2]

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((host, port))

sock.sendall(f"?LOGIN {username} {password}".encode())
response = sock.recv(1024).decode()

if response != "AUTH_SUCCESS":
    print("Login failed:", response)
    sock.close()
    exit()

print(f"{username} connected and ready")

while True:
    try:
        data = sock.recv(1024)

        if not data:
            break

        message = data.decode()

        if message == "TEST_MESSAGE":
            sock.sendall(b"?TEST_REPLY")

    except:
        break

sock.close()
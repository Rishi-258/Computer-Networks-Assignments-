
import socket

host = "127.0.0.1"
port = 65432

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((host, port))

sock.sendall(b"?LOGIN tester testpass")

response = sock.recv(1024)

if response != b"AUTH_SUCCESS":
    print("Login failed:", response.decode())
    sock.close()
    exit()

sock.sendall(b"?TEST2")

print(sock.recv(1024).decode())

sock.close()
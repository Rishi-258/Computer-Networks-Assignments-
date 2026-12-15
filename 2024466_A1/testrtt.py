import socket
import time

host = "127.0.0.1"
port = 65432

try:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)

    print("Connecting...")
    sock.connect((host, port))
    print("Connected!")

    print("Logging in...")
    sock.sendall(b"?LOGIN cl5 pass5")

    response = sock.recv(1024).decode()
    print("Login response:", response)

    if response != "AUTH_SUCCESS":
        print("Login failed")
        sock.close()
        exit()

    tests = 10
    total_time = 0

    print("\nStarting RTT test...\n")

    for i in range(tests):
        start = time.perf_counter()

        sock.sendall(b"?PING")
        response = sock.recv(1024).decode()

        end = time.perf_counter()

        rtt = (end - start) * 1000
        total_time += rtt

        print(f"Test {i + 1}: {rtt:.3f} ms | Response: {response}")

    print(f"\nAverage RTT: {total_time / tests:.3f} ms")

    sock.sendall(b"?LOGOUT")
    sock.close()

except Exception as e:
    print("ERROR:", e)
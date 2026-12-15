import socket
import time
import threading

host = "127.0.0.1"
port = 65432
buffer_size = 4096

clients = [
    ("cl1", "pass1"),
    ("cl2", "pass2"),
    ("cl3", "pass3"),
    ("cl4", "pass4"),
    ("cl5", "pass5"),
    ("cl6", "pass6"),
    ("cl7", "pass7"),
    ("cl8", "pass8"),
    ("cl9", "pass9"),
    ("cl10", "pass10")
]

filename = input("Enter filename: ")
results = []
lock = threading.Lock()

def download_file(username, password):
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((host, port))

        sock.sendall(f"?LOGIN {username} {password}".encode())
        response = sock.recv(1024).decode()

        if response != "AUTH_SUCCESS":
            print(f"{username}: Login failed")
            return

        sock.sendall(f"?TEST_FILE {filename}".encode())
        response = sock.recv(1024).decode()

        if response == "FILE_NOT_FOUND":
            print(f"{username}: File not found")
            return

        parts = response.split()
        filesize = int(parts[1])

        start = time.time()
        bytes_received = 0

        with open(f"received_{username}_{filename}", "wb") as f:
            while bytes_received < filesize:
                chunk = sock.recv(min(buffer_size, filesize - bytes_received))
                if not chunk:
                    break
                f.write(chunk)
                bytes_received += len(chunk)

        end = time.time()
        time_taken = end - start

        with lock:
            results.append((username, bytes_received, time_taken))

        sock.close()

    except Exception as e:
        print(f"{username}: {e}")

threads = []

start_all = time.time()

for username, password in clients:
    thread = threading.Thread(target=download_file, args=(username, password))
    threads.append(thread)
    thread.start()

for thread in threads:
    thread.join()

end_all = time.time()

total_bytes = sum(result[1] for result in results)
total_time = end_all - start_all
server_throughput = total_bytes / total_time

print("\n----- TEST 3 RESULTS -----")

for username, size, time_taken in results:
    print(f"{username}: {size / (1024 * 1024):.2f} MB in {time_taken:.4f} seconds")

print(f"\nTotal data sent: {total_bytes / (1024 * 1024):.2f} MB")
print(f"Total experiment time: {total_time:.4f} seconds")
print(f"Server throughput: {server_throughput / (1024 * 1024):.2f} MB/s")
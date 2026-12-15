import socket
import threading
import sys
import os
import time

connections = []
total_connections = 0

host = ''
port = 65432
buffer_size = 4096

server_files = "server_files"


test_files = "test_files"

if not os.path.exists(test_files):
    os.makedirs(test_files)


if not os.path.exists(server_files):
    os.makedirs(server_files)

users = {
    "cl1": "pass1",
    "cl2": "pass2",
    "cl3": "pass3",
    "cl4": "pass4",
    "cl5": "pass5",
    "cl6": "pass6",
    "cl7": "pass7",
    "cl8": "pass8",
    "cl9": "pass9",
    "cl10":"pass10",
    "tester":"testpass"
}

active = {}

test2_times = {}
test2_lock = threading.Lock()
test2_start = 0


class Client(threading.Thread):

    def __init__(self, client_socket, address, id, name, signal):
        threading.Thread.__init__(self)
        self.socket = client_socket
        self.address = address
        self.id = id
        self.name = name
        self.signal = signal

    def __str__(self):
        return str(self.id) + " " + str(self.address)

    def run(self):

        # LOGIN

        try:
            data = self.socket.recv(1024)

            if not data:
                self.socket.close()
                return

            parts = data.decode().split()

            if len(parts) != 3 or parts[0] != "?LOGIN":
                self.socket.sendall(b"AUTH_FAILED")
                self.socket.close()
                connections.remove(self)
                return

            username = parts[1]
            password = parts[2]

            if username in active:
                self.socket.sendall(b"USER_ALREADY_ACTIVE")
                self.socket.close()
                connections.remove(self)
                return

            if username not in users or users[username] != password:
                self.socket.sendall(b"AUTH_FAILED")
                self.socket.close()
                connections.remove(self)
                return

            self.name = username
            active[username] = self

            user_folder = os.path.join(server_files, username)
            os.makedirs(user_folder, exist_ok=True)

            self.socket.sendall(b"AUTH_SUCCESS")
            print(username + " logged in successfully")

        except:
            self.socket.close()

            if self in connections:
                connections.remove(self)

            return


        # MAIN LOOP

        while self.signal:

            try:
                data = self.socket.recv(1024)

                if not data:
                    raise Exception()

                message = data.decode("utf-8")

            except:
                print(self.name + " disconnected")

                if self.name in active:
                    del active[self.name]

                if self in connections:
                    connections.remove(self)

                self.socket.close()
                break


            # LOGOUT

            if message.upper() in ["?LOGOUT", "?EXIT"]:

                print(self.name + " disconnected")

                if self.name in active:
                    del active[self.name]

                if self in connections:
                    connections.remove(self)

                self.socket.close()
                break


            # LIST USERS

            elif message.upper() == "?LIST":

                users_list = "ACTIVE_USERS " + " ".join(active.keys())
                self.socket.sendall(users_list.encode())
                continue

            #test 1
            elif message.upper() == "?PING":
                self.socket.sendall(b"PONG")
                continue

            #test2
            elif message.upper() == "?TEST2":
                global test2_start

                with test2_lock:
                    test2_times.clear()
                    test2_start = time.perf_counter()

                for username, client in list(active.items()):
                    if username != "tester":
                        try:
                            client.socket.sendall(b"TEST_MESSAGE")
                        except:
                            pass

                self.socket.sendall(b"TEST2_STARTED")
                continue


            # UPLOAD FILE TO SERVER
            elif message.upper().startswith("?FILE_SV "):

                try:
                    parts = message.split(maxsplit=2)

                    filename = os.path.basename(parts[1])
                    filesize = int(parts[2])

                    user_folder = os.path.join(server_files, self.name)
                    os.makedirs(user_folder, exist_ok=True)

                    save_path = os.path.join(user_folder, filename)
                    bytes_received = 0

                    with open(save_path, "wb") as f:
                        while bytes_received < filesize:

                            chunk = self.socket.recv(min(buffer_size, filesize - bytes_received))

                            if not chunk:
                                break

                            f.write(chunk)
                            bytes_received += len(chunk)

                    if bytes_received == filesize:
                        print(f"{self.name} uploaded {filename}")
                    else:
                        print("File upload incomplete.")

                except Exception as e:
                    print("File upload error:", e)

                continue


            # DOWNLOAD OWN FILE

            elif message.upper().startswith("?FILE_GET "):

                try:

                    filename = os.path.basename(message.split(maxsplit=1)[1])

                    file_path = os.path.join(server_files, self.name, filename)

                    if not os.path.exists(file_path):

                        self.socket.sendall(b"FILE_NOT_FOUND")
                        continue

                    filesize = os.path.getsize(file_path)

                    self.socket.sendall(f"FILE_INFO {filesize}".encode())

                    ready = self.socket.recv(1024).decode()

                    if ready != "READY":
                        continue

                    with open(file_path, "rb") as f:

                        while True:

                            chunk = f.read(buffer_size)

                            if not chunk:
                                break

                            self.socket.sendall(chunk)

                    print(f"{filename} downloaded by {self.name}")

                except Exception as e:

                    print("Download error:", e)

                continue

            # SEND FILE TO ANOTHER CLIENT

            elif message.upper().startswith("?SEND_FILE "):

                try:
                    parts = message.split(maxsplit=3)

                    target_username = parts[1]
                    filename = os.path.basename(parts[2])
                    filesize = int(parts[3])

                    if target_username not in active:
                        self.socket.sendall(b"USER_NOT_ACTIVE")
                        continue

                    target_client = active[target_username]

                    temp_path = os.path.join(server_files, f"temp_{self.id}_{filename}")

                    bytes_received = 0

                    with open(temp_path, "wb") as f:
                        while bytes_received < filesize:

                            chunk = self.socket.recv(min(buffer_size, filesize - bytes_received))

                            if not chunk:
                                break

                            f.write(chunk)
                            bytes_received += len(chunk)

                    if bytes_received != filesize:

                        if os.path.exists(temp_path):
                            os.remove(temp_path)

                        print("File transfer incomplete.")
                        continue


                    target_client.socket.sendall(
                        f"FILE_INCOMING {self.name} {filename} {filesize}".encode()
                    )

                    with open(temp_path, "rb") as f:
                        while True:

                            chunk = f.read(buffer_size)

                            if not chunk:
                                break

                            target_client.socket.sendall(chunk)

                    os.remove(temp_path)

                    print(f"{filename} sent from {self.name} to {target_username}")

                except Exception as e:
                    print("File transfer error:", e)

                continue


            # BROADCAST

            elif message.upper().startswith("?BROADCAST "):

                broadcast_message = message.split(" ", 1)[1]
                data_to_send = f"{self.name}: {broadcast_message}".encode()

                for client in connections:
                    try:
                        client.socket.sendall(data_to_send)
                    except:
                        pass

                continue


            # PRIVATE MESSAGE

            elif message.upper().startswith("?MSG "):

                parts = message.split(" ", 2)

                if len(parts) < 3:
                    self.socket.sendall(b"INVALID_MSG")
                    continue

                target_username = parts[1]
                text = parts[2]

                if target_username not in active:
                    self.socket.sendall(b"USER_NOT_ACTIVE")
                    continue

                try:
                    active[target_username].socket.sendall(f"{self.name}: {text}".encode())
                    self.socket.sendall(b"MESSAGE_SENT")

                except:
                    self.socket.sendall(b"MESSAGE_FAILED")

                continue
            # TEST 3

            elif message.upper().startswith("?TEST_FILE "):
                try:
                    filename = os.path.basename(message.split(maxsplit=1)[1])
                    file_path = os.path.join("test_files", filename)

                    if not os.path.exists(file_path):
                        self.socket.sendall(b"FILE_NOT_FOUND")
                        continue

                    filesize = os.path.getsize(file_path)
                    self.socket.sendall(f"TEST_FILE_INFO {filesize}".encode())

                    print(f"Sending {filename} to {self.name}")

                    with open(file_path, "rb") as f:
                        while True:
                            chunk = f.read(buffer_size)
                            if not chunk:
                                break
                            self.socket.sendall(chunk)

                    print(f"{filename} sent successfully")

                except Exception as e:
                    print("Test file error:", e)

                continue


            # NORMAL MESSAGE

            else:

                print(self.name + "> " + message)


def newConnections(server_socket):

    global total_connections

    while True:
        try:
            client_socket, address = server_socket.accept()

            new_client = Client(client_socket, address, total_connections, "Name", True)

            connections.append(new_client)
            new_client.start()

            print("New connection:", new_client)

            total_connections += 1

        except:
            break


def main():

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        server_socket.bind((host, port))
        print(f"Server started on port {port}")

    except Exception as e:
        print("Could not start server:", e)
        sys.exit(1)

    server_socket.listen(5)

    new_connections_thread = threading.Thread(target=newConnections, args=(server_socket,))
    new_connections_thread.daemon = True
    new_connections_thread.start()

    try:
        new_connections_thread.join()

    except KeyboardInterrupt:
        print("\nServer shutting down.")
        server_socket.close()


if __name__ == "__main__":
    main()
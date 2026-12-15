import socket
import threading
import sys
import os

host = "127.0.0.1"
port = 65432
buffer_size = 4096

recv_lock = threading.Lock()
import select

def receive(sock):
    while True:
        try:
            ready = select.select([sock], [], [], 0.2)[0]
            if not ready:
                continue

            with recv_lock:
                data = sock.recv(1024)

            if not data:
                break

            message = data.decode("utf-8")

            if message.startswith("FILE_INCOMING "):
                receive_file_from_client(sock, message)
                continue

            print(message)

        except:
            break


try:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((host, port))
    print("Connected to server!")

except:
    print("Could not connect to server.")
    sys.exit()


username = input("Username: ")
password = input("Password: ")

sock.sendall(f"?LOGIN {username} {password}".encode())

response = sock.recv(1024).decode()
print("Server:", response)

if response != "AUTH_SUCCESS":
    if response == "AUTH_FAILED":
        print("Incorrect username or password.")
    elif response == "USER_ALREADY_ACTIVE":
        print("User is already logged in.")

    sock.close()
    sys.exit()

print("Login successful!")

print("""
==================== CLIENT MENU ====================

?list > Show all active users
?broadcast message > Send a message to all connected clients
?msg username message > Send a private message to a specific client
?file_sv filename > Upload a file to the server
?file_get filename >Download your file from the server
?send_file username filename > Send a file to another active client
?ping > Test connection with the server
?logout > Logout from the server
?exit > Exit the client

--------------------------------
""")


def send_file(filename):

    if not os.path.exists(filename):
        print("File not found.")
        return

    filename_only = os.path.basename(filename)
    filesize = os.path.getsize(filename)

    try:
        sock.sendall(f"?FILE_SV {filename_only} {filesize}".encode())

        with open(filename, "rb") as f:
            while True:
                chunk = f.read(buffer_size)

                if not chunk:
                    break

                sock.sendall(chunk)

        print(f"File '{filename_only}' uploaded successfully.")

    except Exception as e:
        print("Upload failed:", e)

def download_file(filename):

    try:
        with recv_lock:
            sock.sendall(f"?FILE_GET {filename}".encode())

            response = sock.recv(1024).decode()

            if response == "FILE_NOT_FOUND":
                print("File not found on server.")
                return

            parts = response.split()

            if len(parts) != 2 or parts[0] != "FILE_INFO":
                print("Unexpected server response:", response)
                return

            filesize = int(parts[1])

            sock.sendall(b"READY")

            bytes_received = 0
            save_path = "downloaded_" + os.path.basename(filename)

            with open(save_path, "wb") as f:
                while bytes_received < filesize:
                    chunk = sock.recv(min(buffer_size, filesize - bytes_received))
                    if not chunk:
                        break
                    f.write(chunk)
                    bytes_received += len(chunk)

        if bytes_received == filesize:
            print(f"Downloaded as '{save_path}'.")
        else:
            print("Download incomplete.")

    except Exception as e:
        print("Download failed:", e)

def send_file_to_client(target_username, filename):

    if not os.path.exists(filename):
        print("File not found.")
        return

    filename_only = os.path.basename(filename)
    filesize = os.path.getsize(filename)

    try:
        sock.sendall(f"?SEND_FILE {target_username} {filename_only} {filesize}".encode())

        with open(filename, "rb") as f:
            while True:
                chunk = f.read(buffer_size)

                if not chunk:
                    break

                sock.sendall(chunk)

        print(f"File '{filename_only}' sent to {target_username}.")

    except Exception as e:
        print("File transfer failed:", e)


def receive_file_from_client(sock, message):
    try:
        parts = message.split()
        sender = parts[1]
        filename = parts[2]
        filesize = int(parts[3])

        client_folder = os.path.join("client_files", username)
        os.makedirs(client_folder, exist_ok=True)

        save_path = os.path.join(client_folder, "received_" + os.path.basename(filename))
        bytes_received = 0

        with open(save_path, "wb") as f:
            while bytes_received < filesize:
                chunk = sock.recv(min(buffer_size, filesize - bytes_received))

                if not chunk:
                    break

                f.write(chunk)
                bytes_received += len(chunk)

        if bytes_received == filesize:
            print(f"Received '{filename}' from {sender}.")
        else:
            print("File receive incomplete.")

    except Exception as e:
        print("Failed to receive file:", e)


receive_thread = threading.Thread(target=receive, args=(sock,))
receive_thread.daemon = True
receive_thread.start()


while True:

    try:
        message = input().strip()

    except (EOFError, KeyboardInterrupt):
        message = "?EXIT"


    if message.upper() in ["?EXIT", "?LOGOUT"]:

        try:
            sock.sendall(b"?LOGOUT")
        except:
            pass

        sock.close()
        print("Disconnected from server.")
        break


    elif message.upper().startswith("?FILE_SV "):

        parts = message.split(maxsplit=1)

        if len(parts) != 2:
            print("Usage: ?FILE_SV filename")
            continue

        send_file(parts[1])
        continue


    elif message.upper().startswith("?FILE_GET "):

        parts = message.split(maxsplit=1)

        if len(parts) != 2:
            print("Usage: ?FILE_GET filename")
            continue

        download_file(parts[1])
        continue


    elif message.upper().startswith("?SEND_FILE "):

        parts = message.split(maxsplit=2)

        if len(parts) != 3:
            print("Usage: ?SEND_FILE username filename")
            continue

        send_file_to_client(parts[1], parts[2])
        continue


    elif message.upper() == "?LIST":

        try:
            sock.sendall(b"?LIST")
        except:
            print("Connection lost.")
            break

        continue


    else:

        try:
            sock.sendall(message.encode())
        except:
            print("Connection lost.")
            sock.close()
            break
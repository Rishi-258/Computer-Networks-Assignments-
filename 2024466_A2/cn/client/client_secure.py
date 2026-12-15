import base64
import hashlib
import json
import os
import socket
import ssl
import struct
import threading
import time

HOST = "127.0.0.1"
PORT = 65432
BUFFER_SIZE = 64 * 1024          # raw bytes per chunk (base64 + JSON stays < MAX_PACKET_SIZE)
MAX_PACKET_SIZE = 8 * 1024 * 1024

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CERT_FILE = os.path.join(BASE_DIR, "server.crt")
CLIENT_FILES_DIR = os.path.join(BASE_DIR, "client_files")

sock = None
username = None
running = True
send_lock = threading.Lock()
ping_lock = threading.Lock()
pending_ping = None


# ---------------- PACKET HANDLING ----------------

def recv_exact(connection, count):
    data = bytearray()

    while len(data) < count:
        part = connection.recv(count - len(data))
        if not part:
            raise ConnectionError("Server disconnected.")
        data.extend(part)

    return bytes(data)


def send_packet(connection, packet):
    data = json.dumps(packet).encode("utf-8")

    if len(data) > MAX_PACKET_SIZE:
        raise ValueError("Packet is too large.")

    with send_lock:
        connection.sendall(struct.pack("!I", len(data)) + data)


def recv_packet(connection):
    length = struct.unpack("!I", recv_exact(connection, 4))[0]

    if length <= 0 or length > MAX_PACKET_SIZE:
        raise ValueError("Invalid packet length.")

    return json.loads(recv_exact(connection, length).decode("utf-8"))


# ---------------- FILE TRANSFER ----------------

def file_hash(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(BUFFER_SIZE), b""):
            digest.update(chunk)

    return digest.hexdigest()


def send_file_chunks(path, tamper=False):
    """Send file in chunks. If tamper=True, corrupt the first byte AFTER the
    digest was computed (used only to demonstrate integrity failure)."""
    first = True

    # Hold the send lock for the whole transfer so other packets
    # (e.g. a ping) cannot be interleaved between file chunks.
    with open(path, "rb") as file:
        while True:
            chunk = file.read(BUFFER_SIZE)
            if not chunk:
                break

            if tamper and first:
                chunk = bytes([chunk[0] ^ 0xFF]) + chunk[1:]
            first = False

            send_packet(sock, {
                "type": "file_chunk",
                "data": base64.b64encode(chunk).decode("ascii")
            })


def receive_file_chunks(filename, size, expected_hash, folder):
    os.makedirs(folder, exist_ok=True)

    filename = os.path.basename(filename)
    save_path = os.path.join(folder, filename)
    temp_path = save_path + ".part"

    received = 0
    digest = hashlib.sha256()

    try:
        with open(temp_path, "wb") as file:
            while received < size:
                packet = recv_packet(sock)

                if packet.get("type") != "file_chunk":
                    raise ValueError(
                        "Unexpected packet during file transfer: "
                        + str(packet.get("type"))
                    )

                chunk = base64.b64decode(packet["data"], validate=True)

                if not chunk or received + len(chunk) > size:
                    raise ValueError("Invalid file chunk.")

                file.write(chunk)
                digest.update(chunk)
                received += len(chunk)

        actual_hash = digest.hexdigest()

        if actual_hash != expected_hash:
            print("Integrity check FAILED: SHA-256 mismatch. File discarded.")
            print("Expected:", expected_hash)
            print("Received:", actual_hash)
            os.remove(temp_path)
            return False

        os.replace(temp_path, save_path)

        print(f"Received {received} bytes.")
        print("Saved file:", save_path)
        print("Integrity check: SUCCESS (SHA-256 matches)")
        print("SHA-256:", actual_hash)
        return True

    except Exception:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        raise


def my_folder():
    # Files received by THIS client always go in this client's own folder.
    return os.path.join(CLIENT_FILES_DIR, username)


def receive_loop():
    global running, pending_ping

    try:
        while running:
            packet = recv_packet(sock)
            kind = packet.get("type")

            if kind == "message":
                print("\n" + packet.get("text", ""))

            elif kind == "response":
                print("\nServer: " + packet.get("text", ""))

            elif kind == "users":
                print("\nActive users: " + ", ".join(packet.get("users", [])))

            elif kind == "pong":
                with ping_lock:
                    start = pending_ping
                    pending_ping = None

                if start is not None:
                    elapsed = (time.perf_counter() - start) * 1000
                    print(f"\nPONG - RTT: {elapsed:.2f} ms")
                else:
                    print("\nServer: PONG")

            elif kind == "download_start":
                print("\nDownload started:", packet["filename"])
                receive_file_chunks(
                    packet["filename"], packet["size"],
                    packet["sha256"], my_folder()
                )

            elif kind == "incoming_file":
                sender = os.path.basename(packet["sender"])
                print(f"\nReceiving {packet['filename']} from {sender}...")
                receive_file_chunks(
                    packet["filename"], packet["size"],
                    packet["sha256"], my_folder()
                )

            elif kind == "logout":
                running = False
                break

            else:
                print("\nUnknown server packet:", packet)

    except (OSError, ConnectionError, ValueError, KeyError) as exc:
        if running:
            print("\nReceive error:", exc)

    finally:
        running = False


def send_local_file(command, filename, target=None, tamper=False):
    path = os.path.abspath(filename)

    if not os.path.isfile(path):
        print("File not found:", path)
        return

    size = os.path.getsize(path)

    if size == 0:
        print("Cannot send an empty file.")
        return

    digest = file_hash(path)   # digest of the ORIGINAL file

    packet = {
        "type": command,
        "filename": os.path.basename(path),
        "size": size,
        "sha256": digest
    }

    if target:
        packet["target"] = target

    try:
        print(f"Preparing {os.path.basename(path)} ({size} bytes)...")
        print("Local SHA-256:", digest)

        if tamper:
            print("[DEMO] Corrupting data in transit on purpose.")

        send_packet(sock, packet)
        send_file_chunks(path, tamper=tamper)

        print("File data sent. Waiting for server/recipient confirmation.")

    except (OSError, ConnectionError, ValueError) as exc:
        print("File transfer failed:", exc)


# ---------------- MAIN ----------------

def main():
    global sock, username, running, pending_ping

    context = ssl.create_default_context(
        ssl.Purpose.SERVER_AUTH, cafile=CERT_FILE
    )
    context.minimum_version = ssl.TLSVersion.TLSv1_2

    try:
        raw_sock = socket.create_connection((HOST, PORT))
        sock = context.wrap_socket(raw_sock, server_hostname=HOST)

        print("TLS connected:", sock.version(), sock.cipher()[0])
        print("Server certificate verified.")

        username = input("Username: ").strip()
        password = input("Password: ")

        # Sent only inside the TLS tunnel; the server stores only a salted hash.
        send_packet(sock, {
            "type": "login",
            "username": username,
            "password": password
        })

        result = recv_packet(sock)
        print("Server:", result.get("text", result))

        if result.get("type") != "response" or result.get("status") != "success":
            print("Authentication failed.")
            return

        os.makedirs(my_folder(), exist_ok=True)
        print("Your local files folder:", my_folder())

        receiver = threading.Thread(target=receive_loop, daemon=True)
        receiver.start()

        print("""
Commands:
  ?users
  ?ping
  ?broadcast MESSAGE
  ?private USER MESSAGE
  ?file_put PATH
  ?file_get FILENAME
  ?send_file USER PATH
  ?logout
  (plain text = chat message to everyone)

Integrity-failure demo (corrupts data after the hash is computed):
  ?file_put_bad PATH
  ?send_file_bad USER PATH
""")

        while running:
            try:
                command = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                break

            if not command:
                continue

            if command == "?ping":
                with ping_lock:
                    if pending_ping is not None:
                        print("A ping is already pending.")
                        continue
                    pending_ping = time.perf_counter()

                send_packet(sock, {"type": "ping"})

            elif command.startswith("?file_put_bad "):
                send_local_file("upload", command[len("?file_put_bad "):].strip(),
                                tamper=True)

            elif command.startswith("?file_put "):
                send_local_file("upload", command[len("?file_put "):].strip())

            elif command.startswith("?send_file_bad "):
                parts = command.split(maxsplit=2)
                if len(parts) != 3:
                    print("Usage: ?send_file_bad USER PATH")
                    continue
                send_local_file("send_file", parts[2], parts[1], tamper=True)

            elif command.startswith("?send_file "):
                parts = command.split(maxsplit=2)
                if len(parts) != 3:
                    print("Usage: ?send_file USER PATH")
                    continue
                send_local_file("send_file", parts[2], parts[1])

            elif command.startswith("?file_get "):
                filename = os.path.basename(command[len("?file_get "):].strip())
                send_packet(sock, {"type": "download", "filename": filename})

            elif command == "?logout":
                send_packet(sock, {"type": "logout"})
                time.sleep(0.3)
                break

            elif command.startswith("?"):
                send_packet(sock, {"type": "command", "text": command})

            else:
                send_packet(sock, {"type": "message", "text": command})

    except (OSError, ssl.SSLError, ValueError, ConnectionError) as exc:
        print("Connection error:", exc)

    finally:
        running = False

        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


if __name__ == "__main__":
    main()
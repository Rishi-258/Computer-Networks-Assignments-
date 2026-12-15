import base64
import getpass
import hashlib
import hmac
import json
import os
import secrets
import shutil
import socket
import ssl
import struct
import tempfile
import threading
import time

HOST = "0.0.0.0"
PORT = 65432
BUFFER_SIZE = 64 * 1024
MAX_PACKET_SIZE = 8 * 1024 * 1024
MAX_FILE_SIZE = 100 * 1024 * 1024
PBKDF2_ITERATIONS = 310000
LOGIN_TIMEOUT = 30          # seconds to complete login
FAIL_DELAY = 1.5            # delay after a failed login (slows brute force)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CERT_FILE = os.path.join(BASE_DIR, "server.crt")
KEY_FILE = os.path.join(BASE_DIR, "server.key")
USERS_FILE = os.path.join(BASE_DIR, "users.json")
FILES_DIR = os.path.join(BASE_DIR, "server_files")

os.makedirs(FILES_DIR, exist_ok=True)

users = {}
clients = {}             # username -> {"socket": conn, "lock": RLock}
connection_locks = {}    # socket -> RLock

clients_lock = threading.RLock()
running = threading.Event()
running.set()


class IntegrityError(ValueError):
    """Raised when a fully received file does not match its SHA-256."""


# ---------------- PACKET HANDLING ----------------

def recv_exact(conn, count):
    data = bytearray()

    while len(data) < count:
        part = conn.recv(count - len(data))
        if not part:
            raise ConnectionError("Connection closed.")
        data.extend(part)

    return bytes(data)


def send_raw(conn, packet):
    data = json.dumps(packet).encode("utf-8")

    if len(data) > MAX_PACKET_SIZE:
        raise ValueError("Packet too large.")

    conn.sendall(struct.pack("!I", len(data)) + data)


def send_packet(conn, packet):
    with clients_lock:
        lock = connection_locks.get(conn)

    if lock:
        with lock:
            send_raw(conn, packet)
    else:
        send_raw(conn, packet)


def recv_packet(conn):
    length = struct.unpack("!I", recv_exact(conn, 4))[0]

    if length <= 0 or length > MAX_PACKET_SIZE:
        raise ValueError("Invalid packet length.")

    return json.loads(recv_exact(conn, length).decode("utf-8"))


def send_to_user(username, packet):
    with clients_lock:
        entry = clients.get(username)

    if not entry:
        return False

    try:
        with entry["lock"]:
            send_raw(entry["socket"], packet)
        return True
    except (OSError, ValueError):
        return False


# ---------------- PASSWORD STORAGE ----------------

def load_users():
    global users

    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            users = json.load(f)
        print(f"Loaded {len(users)} account(s).")
        return

    print("No users.json found. Create accounts.")
    while True:
        name = input("Username (blank to finish): ").strip()

        if not name:
            break

        if not name.replace("_", "").isalnum():
            print("Use letters, numbers, and underscores only.")
            continue

        if name in users:
            print("Username already exists.")
            continue

        password = getpass.getpass("Password: ")
        if not password:
            print("Password cannot be empty.")
            continue

        salt = secrets.token_bytes(16)
        hashed = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
        )

        users[name] = {
            "salt": salt.hex(),
            "hash": hashed.hex(),
            "iterations": PBKDF2_ITERATIONS
        }

    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)

    print(f"Saved {len(users)} account(s).")


def authenticate(name, password):
    record = users.get(name)

    if not record:
        # Same work for unknown users so timing doesn't reveal valid names.
        hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"),
            b"\x00" * 16, PBKDF2_ITERATIONS
        )
        return False

    try:
        salt = bytes.fromhex(record["salt"])
        expected = bytes.fromhex(record["hash"])
        iterations = int(record["iterations"])

        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, iterations
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, ValueError, TypeError):
        return False


# ---------------- FILE TRANSFER ----------------

def safe_filename(name):
    name = os.path.basename(str(name).replace("\\", "/"))

    if not name or name in (".", "..") or name.startswith("."):
        raise ValueError("Invalid filename.")

    return name


def user_folder(name):
    folder = os.path.join(FILES_DIR, name)
    os.makedirs(folder, exist_ok=True)
    return folder


def meta_path(username, filename):
    # The SHA-256 recorded at upload time is stored here, so a file that is
    # later modified on the server can be detected by the downloading client.
    folder = os.path.join(user_folder(username), ".meta")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, filename + ".sha256")


def hash_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(BUFFER_SIZE), b""):
            digest.update(chunk)

    return digest.hexdigest()


def receive_file(conn, size, expected_hash):
    """Receive all chunks. Raises IntegrityError only AFTER the whole stream
    has been consumed, so the connection stays in sync."""
    if not isinstance(size, int) or size <= 0 or size > MAX_FILE_SIZE:
        raise ValueError("Invalid file size.")

    fd, path = tempfile.mkstemp(prefix="secure_transfer_")
    os.close(fd)

    received = 0
    digest = hashlib.sha256()

    try:
        with open(path, "wb") as f:
            while received < size:
                packet = recv_packet(conn)

                if packet.get("type") != "file_chunk":
                    raise ValueError("Expected file_chunk packet.")

                chunk = base64.b64decode(packet["data"], validate=True)

                if not chunk or received + len(chunk) > size:
                    raise ValueError("Invalid chunk size.")

                f.write(chunk)
                digest.update(chunk)
                received += len(chunk)

        actual = digest.hexdigest()
        print(f"  SHA-256 expected: {expected_hash}")
        print(f"  SHA-256 computed: {actual}")

        if not hmac.compare_digest(actual, str(expected_hash)):
            raise IntegrityError("SHA-256 integrity check failed.")

        return path, actual

    except Exception:
        if os.path.exists(path):
            os.remove(path)
        raise


def send_file_to_user(target, path, sender=None, digest=None):
    with clients_lock:
        entry = clients.get(target)

    if not entry:
        return False

    size = os.path.getsize(path)

    if digest is None:
        digest = hash_file(path)

    metadata = {
        "type": "incoming_file" if sender else "download_start",
        "filename": os.path.basename(path),
        "size": size,
        "sha256": digest
    }
    if sender:
        metadata["sender"] = sender

    try:
        # Metadata + all chunks sent under one lock so other messages
        # cannot be interleaved into the file stream.
        with entry["lock"]:
            send_raw(entry["socket"], metadata)

            with open(path, "rb") as f:
                while True:
                    chunk = f.read(BUFFER_SIZE)
                    if not chunk:
                        break

                    send_raw(entry["socket"], {
                        "type": "file_chunk",
                        "data": base64.b64encode(chunk).decode("ascii")
                    })

        return True

    except (OSError, ValueError):
        return False


def handle_upload(conn, username, packet):
    filename = safe_filename(packet["filename"])

    try:
        temp_path, digest = receive_file(conn, packet["size"], packet["sha256"])
    except IntegrityError:
        send_packet(conn, {
            "type": "response",
            "status": "error",
            "text": f"Upload of {filename} REJECTED: SHA-256 mismatch "
                    "(file modified or corrupted in transit)."
        })
        return

    try:
        destination = os.path.join(user_folder(username), filename)
        shutil.move(temp_path, destination)

        with open(meta_path(username, filename), "w") as f:
            f.write(digest)

        send_packet(conn, {
            "type": "response",
            "status": "success",
            "text": f"Upload successful: {filename}; SHA-256 verified."
        })
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def handle_download(conn, username, packet):
    filename = safe_filename(packet["filename"])
    path = os.path.join(user_folder(username), filename)

    if not os.path.isfile(path):
        send_packet(conn, {
            "type": "response",
            "status": "error",
            "text": f"File not found in your storage: {filename}"
        })
        return

    # Prefer the digest recorded at upload time: if the stored file was
    # altered afterwards, the client's check will fail.
    digest = None
    try:
        with open(meta_path(username, filename), "r") as f:
            digest = f.read().strip()
    except OSError:
        pass

    if not send_file_to_user(username, path, digest=digest):
        raise ConnectionError("Download could not be sent.")


def handle_send_file(conn, sender, packet):
    target = str(packet.get("target", "")).strip()
    filename = safe_filename(packet["filename"])

    # Always consume the full incoming stream first (keeps protocol in sync).
    try:
        temp_path, digest = receive_file(conn, packet["size"], packet["sha256"])
    except IntegrityError:
        send_packet(conn, {
            "type": "response",
            "status": "error",
            "text": f"Transfer of {filename} REJECTED: SHA-256 mismatch "
                    "(file modified or corrupted in transit)."
        })
        return

    work_dir = tempfile.mkdtemp(prefix="relay_")   # unique per transfer

    try:
        if target == sender:
            send_packet(conn, {"type": "response", "status": "error",
                               "text": "You cannot send a file to yourself."})
            return

        with clients_lock:
            online = target in clients

        if not online:
            send_packet(conn, {"type": "response", "status": "error",
                               "text": f"Recipient '{target}' is not online."})
            return

        renamed_path = os.path.join(work_dir, filename)
        shutil.move(temp_path, renamed_path)

        if send_file_to_user(target, renamed_path, sender=sender, digest=digest):
            send_packet(conn, {
                "type": "response",
                "status": "success",
                "text": f"File sent to {target}. Server verified SHA-256; "
                        "recipient re-verifies on arrival."
            })
        else:
            send_packet(conn, {"type": "response", "status": "error",
                               "text": f"Could not send the file to {target}."})
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        shutil.rmtree(work_dir, ignore_errors=True)


# ---------------- MESSAGING ----------------

def active_users():
    with clients_lock:
        return sorted(clients.keys())


def handle_command(conn, username, text):
    parts = text.strip().split(maxsplit=2)

    if not parts:
        return

    command = parts[0].lower()

    if command == "?users":
        send_packet(conn, {"type": "users", "users": active_users()})

    elif command == "?broadcast":
        if len(parts) < 2:
            send_packet(conn, {"type": "response", "status": "error",
                               "text": "Usage: ?broadcast MESSAGE"})
            return

        message = text.strip()[len("?broadcast"):].strip()

        for target in active_users():
            send_to_user(target, {
                "type": "message",
                "text": f"[Broadcast from {username}]: {message}"
            })

    elif command == "?private":
        if len(parts) < 3:
            send_packet(conn, {"type": "response", "status": "error",
                               "text": "Usage: ?private USER MESSAGE"})
            return

        target, message = parts[1], parts[2]

        if send_to_user(target, {
            "type": "message",
            "text": f"[Private from {username}]: {message}"
        }):
            send_packet(conn, {"type": "response", "status": "success",
                               "text": f"Private message sent to {target}."})
        else:
            send_packet(conn, {"type": "response", "status": "error",
                               "text": f"User '{target}' is not online."})

    else:
        send_packet(conn, {"type": "response", "status": "error",
                           "text": "Unknown command."})


# ---------------- CLIENT SESSION ----------------

def client_worker(raw_conn, address, tls_context):
    conn = None
    username = None

    try:
        raw_conn.settimeout(LOGIN_TIMEOUT)      # covers TLS handshake + login
        conn = tls_context.wrap_socket(raw_conn, server_side=True)

        with clients_lock:
            connection_locks[conn] = threading.RLock()

        print(f"TLS connection from {address}: {conn.version()}")

        login = recv_packet(conn)

        if login.get("type") != "login":
            send_packet(conn, {"type": "response", "status": "error",
                               "text": "Login required."})
            return

        requested = str(login.get("username", "")).strip()
        password = str(login.get("password", ""))

        if not authenticate(requested, password):
            print(f"Failed login attempt for '{requested}' from {address}")
            time.sleep(FAIL_DELAY)
            send_packet(conn, {"type": "response", "status": "error",
                               "text": "Invalid username or password."})
            return

        with clients_lock:
            if requested in clients:
                send_packet(conn, {"type": "response", "status": "error",
                                   "text": "This user is already logged in."})
                return

            username = requested
            clients[username] = {
                "socket": conn,
                "lock": connection_locks[conn]
            }

        conn.settimeout(None)       # logged in: no more timeout
        user_folder(username)

        send_packet(conn, {
            "type": "response",
            "status": "success",
            "text": f"Login successful. Welcome, {username}."
        })
        print(f"{username} logged in from {address}")

        while running.is_set():
            packet = recv_packet(conn)
            kind = packet.get("type")

            if kind == "ping":
                send_packet(conn, {"type": "pong"})

            elif kind == "message":
                message = packet.get("text", "")
                for target in active_users():
                    send_to_user(target, {
                        "type": "message",
                        "text": f"{username}: {message}"
                    })

            elif kind == "command":
                handle_command(conn, username, packet.get("text", ""))

            elif kind == "upload":
                handle_upload(conn, username, packet)

            elif kind == "download":
                handle_download(conn, username, packet)

            elif kind == "send_file":
                handle_send_file(conn, username, packet)

            elif kind == "logout":
                send_packet(conn, {"type": "logout", "text": "Logged out."})
                break

            else:
                send_packet(conn, {"type": "response", "status": "error",
                                   "text": f"Unknown packet type: {kind}"})

    except (OSError, ssl.SSLError, ValueError, KeyError,
            ConnectionError) as exc:
        if running.is_set():
            print(f"Client {address} error: {exc}")

    finally:
        if username:
            with clients_lock:
                entry = clients.get(username)
                if entry and entry["socket"] is conn:
                    clients.pop(username, None)
            print(f"{username} disconnected.")

        if conn:
            with clients_lock:
                connection_locks.pop(conn, None)
            try:
                conn.close()
            except OSError:
                pass
        else:
            try:
                raw_conn.close()
            except OSError:
                pass


# ---------------- SERVER START / CLEAN SHUTDOWN ----------------

def shutdown_clients():
    with clients_lock:
        connections = list(connection_locks.keys())

    for conn in connections:
        try:
            conn.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

        try:
            conn.close()
        except OSError:
            pass


def main():
    if not os.path.isfile(CERT_FILE) or not os.path.isfile(KEY_FILE):
        raise FileNotFoundError(
            "server.crt and server.key must exist in the server folder."
        )

    load_users()

    tls_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls_context.minimum_version = ssl.TLSVersion.TLSv1_2
    tls_context.load_cert_chain(CERT_FILE, KEY_FILE)

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen(10)
    server_socket.settimeout(1.0)

    print(f"Secure server listening on {HOST}:{PORT}")
    print(f"User accounts: {USERS_FILE}")
    print(f"File storage: {FILES_DIR}")
    print("Press Ctrl+C to stop the server.")

    try:
        while running.is_set():
            try:
                conn, address = server_socket.accept()
            except socket.timeout:
                continue

            threading.Thread(
                target=client_worker,
                args=(conn, address, tls_context),
                daemon=True
            ).start()

    except KeyboardInterrupt:
        print("\nCtrl+C received. Shutting down server...")

    finally:
        running.clear()

        try:
            server_socket.close()
        except OSError:
            pass

        shutdown_clients()
        print("Server stopped.")


if __name__ == "__main__":
    main()
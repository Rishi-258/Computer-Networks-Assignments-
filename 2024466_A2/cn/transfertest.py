
import os
import ssl
import json
import socket
import struct
import hashlib
import time
import getpass

# --------------------------------------------------
# PATHS - based on the folder containing this script
# --------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CERT_FILE = os.path.join(BASE_DIR, "client", "server.crt")
TEST_FILES_DIR = os.path.join(BASE_DIR, "test_files")
DOWNLOAD_DIR = os.path.join(BASE_DIR, "test_downloads")

# --------------------------------------------------
# SERVER SETTINGS
# --------------------------------------------------

HOST = "127.0.0.1"
PORT = 65432

BUFFER_SIZE = 64 * 1024
MAX_PACKET_SIZE = 8 * 1024 * 1024

os.makedirs(TEST_FILES_DIR, exist_ok=True)
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


# --------------------------------------------------
# PACKET HANDLING
# --------------------------------------------------

def recv_exact(conn, count):
    data = bytearray()

    while len(data) < count:
        part = conn.recv(count - len(data))

        if not part:
            raise ConnectionError("Connection closed.")

        data.extend(part)

    return bytes(data)


def send_packet(conn, packet):
    data = json.dumps(packet).encode("utf-8")

    if len(data) > MAX_PACKET_SIZE:
        raise ValueError("Packet too large.")

    conn.sendall(struct.pack("!I", len(data)) + data)


def recv_packet(conn):
    length = struct.unpack("!I", recv_exact(conn, 4))[0]

    if length <= 0 or length > MAX_PACKET_SIZE:
        raise ValueError("Invalid packet length.")

    data = recv_exact(conn, length)

    return json.loads(data.decode("utf-8"))


# --------------------------------------------------
# SHA-256
# --------------------------------------------------

def file_hash(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        while True:
            chunk = file.read(BUFFER_SIZE)

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest()


# --------------------------------------------------
# GENERATE TEST FILES
# --------------------------------------------------

def create_test_file(path, size):
    print(f"Creating {os.path.basename(path)} ({size} bytes)...")

    # Write in chunks instead of loading the whole file into memory.
    chunk = b"SecureFileTransferTest" * 3000

    remaining = size

    with open(path, "wb") as file:
        while remaining > 0:
            data = chunk[:min(len(chunk), remaining)]
            file.write(data)
            remaining -= len(data)


# --------------------------------------------------
# UPLOAD
# --------------------------------------------------

def upload_file(conn, path):
    filename = os.path.basename(path)
    size = os.path.getsize(path)
    original_hash = file_hash(path)

    print(f"\nUploading: {filename}")
    print(f"Size: {size} bytes")
    print(f"SHA-256: {original_hash}")

    start = time.perf_counter()

    send_packet(conn, {
        "type": "upload",
        "filename": filename,
        "size": size,
        "sha256": original_hash
    })

    with open(path, "rb") as file:
        while True:
            chunk = file.read(BUFFER_SIZE)

            if not chunk:
                break

            send_packet(conn, {
                "type": "file_chunk",
                "data": __import__("base64").b64encode(chunk).decode("ascii")
            })

    response = recv_packet(conn)

    elapsed = time.perf_counter() - start

    print("Server:", response.get("text", response))

    if response.get("status") != "success":
        print("UPLOAD FAILED")
        return False

    print(f"Upload time: {elapsed:.2f} seconds")
    return True


# --------------------------------------------------
# DOWNLOAD
# --------------------------------------------------

def download_file(conn, filename):
    print(f"\nDownloading: {filename}")

    start = time.perf_counter()

    send_packet(conn, {
        "type": "download",
        "filename": filename
    })

    response = recv_packet(conn)

    if response.get("type") == "response":
        print("Server:", response.get("text", response))
        return False

    if response.get("type") != "download_start":
        print("Unexpected response:", response)
        return False

    size = response["size"]
    expected_hash = response["sha256"]

    save_path = os.path.join(DOWNLOAD_DIR, filename)

    received = 0
    digest = hashlib.sha256()

    with open(save_path, "wb") as file:
        while received < size:
            packet = recv_packet(conn)

            if packet.get("type") != "file_chunk":
                raise ValueError("Expected file_chunk packet.")

            import base64
            chunk = base64.b64decode(packet["data"], validate=True)

            if not chunk or received + len(chunk) > size:
                raise ValueError("Invalid file chunk.")

            file.write(chunk)
            digest.update(chunk)
            received += len(chunk)

    actual_hash = digest.hexdigest()

    elapsed = time.perf_counter() - start

    print(f"Downloaded size: {received} bytes")
    print(f"Expected SHA-256: {expected_hash}")
    print(f"Actual SHA-256:   {actual_hash}")

    if actual_hash == expected_hash:
        print("INTEGRITY CHECK: PASS")
    else:
        print("INTEGRITY CHECK: FAIL")
        return False

    print(f"Download time: {elapsed:.2f} seconds")

    return True


# --------------------------------------------------
# MAIN TEST
# --------------------------------------------------

def main():
    print("===================================")
    print("     SECURE FILE TRANSFER TEST")
    print("===================================")

    username = input("Username: ").strip()
    password = input("Password: ")

    context = ssl.create_default_context(
        ssl.Purpose.SERVER_AUTH,
        cafile=CERT_FILE
    )

    context.minimum_version = ssl.TLSVersion.TLSv1_2

    try:
        raw_socket = socket.create_connection(
            (HOST, PORT),
            timeout=30
        )

        conn = context.wrap_socket(
            raw_socket,
            server_hostname=HOST
        )

        conn.settimeout(180)

        print("\nTLS connection established.")
        print("TLS version:", conn.version())
        print("Cipher:", conn.cipher()[0])

        # Login
        send_packet(conn, {
            "type": "login",
            "username": username,
            "password": password
        })

        response = recv_packet(conn)

        print("\nServer:", response.get("text", response))

        if response.get("status") != "success":
            print("Login failed. Exiting.")
            conn.close()
            return

        # Test sizes
        test_sizes = [
            ("100KB", 100 * 1024),
            ("1MB", 1 * 1024 * 1024),
            ("10MB", 10 * 1024 * 1024),
            ("100MB", 100 * 1024 * 1024)
        ]

        results = []

        for label, size in test_sizes:
            filename = f"test_{label}.bin"
            path = os.path.join(TEST_FILES_DIR, filename)

            create_test_file(path, size)

            upload_ok = upload_file(conn, path)

            if not upload_ok:
                results.append((label, "UPLOAD FAILED", "NOT TESTED"))
                continue

            download_ok = download_file(conn, filename)

            results.append((
                label,
                "PASS",
                "PASS" if download_ok else "FAIL"
            ))

        # Summary
        print("\n===================================")
        print("           TEST RESULTS")
        print("===================================")

        print(f"{'File Size':<15}{'Upload':<20}{'Download':<20}")

        for label, upload, download in results:
            print(f"{label:<15}{upload:<20}{download:<20}")

        # Logout
        send_packet(conn, {"type": "logout"})

        try:
            recv_packet(conn)
        except (ConnectionError, OSError):
            pass

        conn.close()

        print("\nAll tests completed.")

    except ssl.SSLCertVerificationError as exc:
        print("\nCertificate verification failed:", exc)

    except (OSError, ValueError, KeyError) as exc:
        print("\nTest failed:", exc)


if __name__ == "__main__":
    main()

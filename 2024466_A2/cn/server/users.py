
import json
import os
import hashlib
import secrets

USERS_FILE = "users.json"
ITERATIONS = 310000


def create_user():
    username = input("Enter username: ").strip()

    if not username:
        print("Username cannot be empty.")
        return

    password = input("Enter password: ")

    if not password:
        print("Password cannot be empty.")
        return

    # Generate a random salt
    salt = secrets.token_bytes(16)

    # Hash the password using PBKDF2-HMAC-SHA256
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS
    )

    # Load existing users
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r") as file:
            try:
                users = json.load(file)
            except json.JSONDecodeError:
                users = {}
    else:
        users = {}

    # Check if username already exists
    if username in users:
        print("User already exists.")
        return

    # Store salt and hash, never the plaintext password
    users[username] = {
        "salt": salt.hex(),
        "hash": password_hash.hex(),
        "iterations": ITERATIONS
    }

    with open(USERS_FILE, "w") as file:
        json.dump(users, file, indent=4)

    print(f"User '{username}' created successfully.")


if __name__ == "__main__":
    create_user()

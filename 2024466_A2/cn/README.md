# Protocol Specification – Secure Client–Server Communication

## 1. Overview

The application uses a TCP-based client–server architecture implemented using Python sockets. Multiple clients can connect to a central server and communicate using predefined commands.

The secure implementation extends the original protocol by introducing TLS encryption, secure authentication and file-integrity verification.

The protocol supports:

- User authentication
- Listing active users
- Broadcast messaging
- Private messaging
- Ping requests
- File upload to the server
- File download from the server
- File transfer between clients
- SHA-256 file-integrity verification
- Client logout

TCP provides reliable and ordered delivery, while TLS protects the communication between clients and the server.

---

## 2. Connection Establishment and Security

Before exchanging application data, the client establishes a TCP connection with the server.

The TCP connection is then upgraded to a TLS-secured connection.

### TLS Handshake

1. The client connects to the server.
2. The server presents its digital certificate.
3. The client verifies the certificate using the configured server certificate.
4. Both sides establish the cryptographic session keys.
5. Encrypted communication begins.

The implementation requires TLS 1.2 or later. TLS 1.3 was negotiated during testing.

All subsequent application communication, including login credentials, messages, file metadata and file contents, takes place through the TLS connection.

The server uses:
- `server.crt` – server certificate
- `server.key` – server's private key

The client uses `server.crt` to verify the server's identity.

---

## 3. Message Format

Unlike the original implementation, the secure implementation does not send application commands directly as raw strings over TCP.

Instead, it uses **length-prefixed JSON packets**.

Each packet consists of:

1. A 4-byte length prefix in network byte order.
2. A JSON-encoded payload of the specified length.

The receiver first reads the 4-byte length prefix and then reads the corresponding JSON payload.

This allows the receiver to identify the boundaries of individual messages because TCP itself provides a byte stream rather than separate application messages.

### General Packet Structure

```text
+----------------------+----------------------+
| 4-byte length prefix | JSON payload         |
+----------------------+----------------------+
```

The JSON payload contains the command and its associated data.

File contents are transferred separately in Base64-encoded chunks.

---

## 4. Authentication

### Login

After the TLS connection is successfully established, the client sends its login information to the server using a JSON packet.

The login information contains:

- Username
- Password

The credentials are transmitted inside the encrypted TLS connection.

### Password Storage

Passwords are not stored as plaintext.

The server uses PBKDF2-HMAC-SHA-256 with:
- A randomly generated 16-byte salt.
- 310,000 iterations.
- SHA-256 as the underlying hash function.

The server stores the salt, derived password hash and iteration count in `users.json`.

During authentication, the server derives a hash from the submitted password and compares it with the stored hash.

### Possible Responses

```text
AUTH_SUCCESS
AUTH_FAILED
USER_ALREADY_ACTIVE
```

- `AUTH_SUCCESS`: Authentication completed successfully.
- `AUTH_FAILED`: Username or password is incorrect.
- `USER_ALREADY_ACTIVE`: The account is already connected.

---

## 5. Application Commands

The client provides a command-based interface. These commands are interpreted by the client and converted into the appropriate JSON packets.

### 5.1 List Active Users

**Command**

```text
?users
```

The server returns the usernames of currently connected clients.

### 5.2 Ping

**Command**

```text
?ping
```

The server responds with a pong response.

The client uses this response to calculate the round-trip time (RTT).

### 5.3 Broadcast Message

**Command**

```text
?broadcast MESSAGE
```

**Example**

```text
?broadcast Hello everyone
```

The server forwards the message to all connected clients.

Plain text entered without a command is also treated as a broadcast message.

### 5.4 Private Message

**Command**

```text
?private USER MESSAGE
```

**Example**

```text
?private cl2 Hello
```

The server forwards the message only to the specified connected user.

### 5.5 Logout

**Command**

```text
?logout
```

The client sends a logout request. The server removes the user from the active-client list and closes the connection.

---

## 6. File Transfer Protocol

File transfers take place through the established TLS connection.

Before transferring a file, the sender provides metadata containing information such as:

- Filename
- File size
- SHA-256 digest
- Destination username, when required

The actual file contents are divided into chunks and encoded using Base64 before being included in the transfer packets.

The receiver reconstructs the file from the received chunks.

The maximum file size accepted by the server is 100 MiB.

### 6.1 Upload File to Server

**Command**

```text
?file_put PATH
```

**Example**

```text
?file_put test.txt
```

The client:

1. Checks whether the local file exists.
2. Calculates its SHA-256 digest.
3. Sends the filename, file size and digest to the server.
4. Sends the file data in chunks.

The server receives the chunks, reconstructs the file and calculates its SHA-256 digest.

If the calculated digest matches the sender's digest, the file is stored in the corresponding user's server directory.

Otherwise, the upload is rejected.

### 6.2 Download File from Server

**Command**

```text
?file_get FILENAME
```

**Example**

```text
?file_get test.txt
```

The client requests a file from the server.

The server checks whether the file exists and sends the file metadata followed by the file data in chunks.

The client:

1. Receives the file metadata.
2. Receives and reconstructs the file.
3. Calculates its SHA-256 digest.
4. Compares the calculated digest with the expected digest.

If both hashes match, the file is accepted and saved locally.

### 6.3 Client-to-Client File Transfer

**Command**

```text
?send_file USER PATH
```

**Example**

```text
?send_file cl2 test.txt
```

The sending client transfers the file to the server.

The server:

1. Receives the file and verifies its SHA-256 digest.
2. Checks whether the destination user is online.
3. Forwards the verified file to the destination client.

The receiving client reconstructs the file and performs another SHA-256 verification before accepting it.

The server acts as an intermediary; the clients do not establish a separate direct connection with each other.

---

## 7. File Integrity Verification

SHA-256 is used to verify that the file contents have not changed during transfer.

The sender calculates the original digest before transmitting the file.

After receiving the file, the receiver calculates the digest again.

The two values are compared:

```text
Original SHA-256 == Received SHA-256
```

If they match, the file passes the integrity check.

If they differ, the file is rejected and the temporary file is discarded.

### Tampering Demonstration

The application provides two additional commands for demonstrating integrity failures.

**Tampered upload**

```text
?file_put_bad PATH
```

**Tampered client-to-client transfer**

```text
?send_file_bad USER PATH
```

These commands intentionally modify the first byte of the file data after the original SHA-256 digest has been calculated.

The receiver detects the mismatch and rejects the corrupted file.

---

## 8. Error Handling

The protocol handles different error situations.

### Authentication Errors

```text
AUTH_FAILED
USER_ALREADY_ACTIVE
```

These indicate invalid credentials or an account that is already logged in.

### File Errors

```text
FILE_NOT_FOUND
```

Returned when the requested file does not exist.

```text
SHA-256 mismatch
```

Indicates that the received file contents do not match the expected digest.

Other errors, such as invalid file sizes, unavailable recipients and incomplete transfers, are handled by the server and reported to the client.

---

## 9. Sequence Diagrams

### 9.1 Secure Connection and Login

```text
Client                         Server
   |                               |
   |       TCP Connection          |
   |------------------------------>|
   |                               |
   |        TLS Handshake          |
   |<----------------------------->|
   |                               |
   |    Certificate Verification   |
   |                               |
   |       Encrypted Connection    |
   |                               |
   |       Login JSON Packet       |
   |------------------------------>|
   |                               |
   |        Authentication         |
   |                               |
   |       AUTH_SUCCESS            |
   |<------------------------------|
   |                               |
```

### 9.2 Private Message

```text
Client 1                  Server                 Client 2
   |                         |                       |
   | ?private cl2 Hello      |                       |
   |------------------------>|                       |
   |                         |                       |
   |                         | Encrypted message     |
   |                         |---------------------->|
   |                         |                       |
   | Server response         |                       |
   |<------------------------|                       |
```

### 9.3 File Upload

```text
Client                         Server
   |                               |
   | File metadata + SHA-256       |
   |------------------------------>|
   |                               |
   | Base64 file chunks            |
   |------------------------------>|
   |                               |
   | Reconstruct file              |
   |                               |
   | Calculate SHA-256             |
   |                               |
   | Compare digests               |
   |                               |
   | Store file if valid           |
   |                               |
   | Upload result                 |
   |<------------------------------|
```

### 9.4 File Download

```text
Client                         Server
   |                               |
   | ?file_get filename            |
   |------------------------------>|
   |                               |
   | File metadata + SHA-256       |
   |<------------------------------|
   |                               |
   | Base64 file chunks            |
   |<------------------------------|
   |                               |
   | Reconstruct file              |
   |                               |
   | Calculate SHA-256             |
   |                               |
   | Compare digests               |
   |                               |
   | Save file if valid            |
```

### 9.5 Client-to-Client File Transfer

```text
Client 1                 Server                  Client 2
   |                        |                        |
   | File metadata + hash   |                        |
   |----------------------->|                        |
   |                        |                        |
   | File chunks            |                        |
   |----------------------->|                        |
   |                        |                        |
   |                        | Verify SHA-256         |
   |                        |                        |
   |                        | File metadata          |
   |                        |----------------------->|
   |                        |                        |
   |                        | File chunks            |
   |                        |----------------------->|
   |                        |                        |
   |                        |                        | Verify SHA-256
   |                        |                        |
   |                        |                        | Save if valid
```

---

## 10. Summary

The updated protocol maintains the original TCP client-server architecture and its messaging and file-transfer functionality.

The main extension is the introduction of TLS-secured communication, which protects application data while it travels between clients and the server.

Length-prefixed JSON packets provide structured message framing, while SHA-256 digest comparison provides file-integrity verification.

The tampering demonstrations confirm that modified file data is detected and rejected during both server uploads and client-to-client transfers.
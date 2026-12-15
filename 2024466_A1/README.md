# Computer Networks Assignment 1

## Multi-Client TCP Client-Server Communication System

**Student:** Rishi Sharma
**Roll Number:** 2024466

---

## 1. Overview

This assignment implements a multi-client client-server communication system using Python TCP sockets.

The system supports:

* User authentication
* Multiple simultaneous clients
* Listing active users
* Broadcast messages
* Private messages
* File upload to the server
* File download from the server
* Client-to-client file transfer
* Client logout
* Network performance testing

The server uses multithreading to handle multiple connected clients.

---

# 2. Requirements

The program requires:

* Python 3
* Linux or Windows operating system

The project uses only Python standard libraries:

```text
socket
threading
sys
os
time
select
```

No additional Python packages need to be installed.

---

# 3. Project Files

The ZIP file contains the following important files:

```text
server.py
client.py
test2.py
test2client.py
test3.py
protocol.txt
README.md
```

Directories used by the program include:

```text
server_files/
client_files/
test_files/
```

---

# 4. How to Run the Server

Open a terminal in the project directory and run:

```bash
python3 server.py
```

The server starts on:

```text
Port: 65432
```

Expected output:

```text
Server started on port 65432
```

---

# 5. How to Run a Client

Open another terminal in the project directory and run:

```bash
python3 client.py
```

The client will ask for:

```text
Username:
Password:
```

Example login:

```text
Username: cl1
Password: pass1
```

Expected response:

```text
AUTH_SUCCESS
Login successful!
```

---

# 6. Available User Accounts

The server contains the following test accounts:

```text
cl1   pass1
cl2   pass2
cl3   pass3
cl4   pass4
cl5   pass5
cl6   pass6
cl7   pass7
cl8   pass8
cl9   pass9
cl10  pass10
```

A testing account may also be available:

```text
tester
testpass
```

---

# 7. Available Commands

## Login

```text
?LOGIN username password
```

Example:

```text
?LOGIN cl1 pass1
```

---

## List Active Users

```text
?LIST
```

---

## Ping Server

```text
?PING
```

Expected response:

```text
PONG
```

---

## Broadcast Message

```text
?BROADCAST message
```

Example:

```text
?BROADCAST Hello everyone
```

---

## Private Message

```text
?MSG username message
```

Example:

```text
?MSG cl2 Hello
```

---

## Upload File to Server

```text
?FILE_SV filename
```

Example:

```text
?FILE_SV A1.pdf
```

The file is stored in the server folder associated with the logged-in user.

---

## Download File from Server

```text
?FILE_GET filename
```

Example:

```text
?FILE_GET A1.pdf
```

The downloaded file is saved locally with the prefix:

```text
downloaded_
```

Example:

```text
downloaded_A1.pdf
```

---

## Send File to Another Client

```text
?SEND_FILE username filename
```

Example:

```text
?SEND_FILE cl2 A1.pdf
```

The destination user must be currently active.

---

## Logout

```text
?LOGOUT
```

or:

```text
?EXIT
```

---

# 8. Test 2

Test 2 uses the following files:

```text
test2.py
test2client.py
```

First, start the server:

```bash
python3 server.py
```

Then run the required Test 2 client programs in separate terminals as needed.

---

# 9. Test 3 – File Transfer Performance Test

Test 3 measures file transfer performance with multiple clients.

Run:

```bash
python3 test3.py
```

The program asks for the filename:

```text
Enter filename:
```

Example:

```text
test1MB.bin
```

Test files should be placed inside:

```text
test_files/
```

---

# 10. Creating Test Files

## Create a 1 MB File

```bash
dd if=/dev/zero of=test_files/test1MB.bin bs=1M count=1
```

## Create a 100 MB File

```bash
dd if=/dev/zero of=test_files/test100MB.bin bs=1M count=100
```

## Create a 500 MB File

```bash
dd if=/dev/zero of=test_files/test500MB.bin bs=1M count=500
```

---

# 11. Test 3 Results

The performance test was performed using 10 clients.

### 1 MB File

```text
Total data sent: 10 MB
Total experiment time: 0.0904 seconds
Server throughput: 110.58 MB/s
```

### 100 MB File

```text
Total data sent: 1000 MB
Total experiment time: 4.2516 seconds
Server throughput: 235.20 MB/s
```

### 500 MB File

```text
Total data sent: 5000 MB
Total experiment time: 18.1892 seconds
Server throughput: 274.89 MB/s
```

---

# 12. Important Notes

1. Start `server.py` before running clients.
2. The default server port is:

```text
65432
```

3. Multiple clients can be started in separate terminals.
4. The same username cannot log in more than once simultaneously.
5. Files uploaded to the server are stored separately for each user.
6. The destination user must be active for client-to-client file transfer.
7. Test files for Test 3 should be placed inside the `test_files` directory.

---

# 13. Submission Files

The assignment submission should contain:

```text
2024466_A1.zip
2024466_A1.pdf
```

The ZIP file contains the source code and README file.

The PDF file contains the assignment report.

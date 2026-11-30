# CSC 154 - Secure Chat

Ian Wright and Tony Tan

We're using my (Ian) CSC 138 chat program as the starting point. We modified it so that users can send encrypted and digitally signed messages through the TCP server instead of unencrypted plain text.

Encryption and Decryption:

Users will have their own 2048-bit RSA public and private keys.

## Setup

Install the requirements:

```powershell
python -m pip install -r requirements.txt
```

Start the server:

```powershell
python server.py 5000
```
Start the client(s), each on a separate terminal:

```powershell
python client.py 127.0.0.1 5000
```

Now register the clients as Alice, Bob, and Carol. Enter the password for generating or loading the user's RSA keys.

Before sending a message, users must retrieve each other's public key.

For Example:

On Alice's
```bash
KEY Bob
```
On Bob's
```bash
KEY Alice
```
Now Alice can send encrypted messages to Bob:
```bash
MSG Bob Hello Bob
```

Client Commands
```bash
LIST (Shows connected users)
KEY <username> Retrieves and caches the public key for the user
MSG <username> <message> Sends an encrypted message
HELP Displays available commands
QUIT Disconnects from the server
```

Malicious Server Mode (Only one server should be up at a time; terminate the previous normal/malicious server before starting a new one)
```bash
python server.py 5000 ciphertext
python server.py 5000 recipient
python server.py 5000 redirect
python server.py 5000 replay
```
For this setup, Alice should retrieve bob's public Key, while Bob and Carol retrieve Alice's public key.

Send a message from Alice to Bob to showcase each attack. Must restart the server and clients between tests.

Expected results:
```bash
Ciphertext attack: The message will be rejected due to failed signature verification.
Recipient header modification: Bob will reject the modified recipient header.
Redirect attack: Carol rejects the message that was intended for Bob.
Replay attack: The first/original message is accepted, but duplicates are rejected.
```

### Two-minute video: normal chat, then malicious-server attack

Use `demo_windows.py` on Windows. It runs the actual server and three actual clients in **four separate terminals** (server, Alice, Bob, Carol). The script automatically registers the demo users, checks their RSA public-key fingerprints, and sends an encrypted message. Temporary demo keys are used.

**1. Normal chat** — show Bob accepting Alice's message and the server logging ciphertext:

```powershell
python demo_windows.py --mode normal --delay 6
```

**2. Malicious-server attack** — show the server changing one ciphertext byte and Bob rejecting the message:

```powershell
python demo_windows.py --mode ciphertext --delay 6
```

The script pauses between steps and leaves all four windows open until you press Enter in the original server terminal. Close the first demo before starting the next. For a shorter two-minute recording, you can use `--delay 3` or edit out pauses.

Other attack examples:

```powershell
python demo_windows.py --mode recipient --delay 6
python demo_windows.py --mode redirect --delay 6
python demo_windows.py --mode replay --delay 6
```

It uses temporary demo keys and port 5054 by default. The windows stay open at the end until you press Enter in the server terminal. Run one attack at a time.

```powershell
python test_public_keys.py
```

Other tests:

```powershell
python test_protocol.py -v
python test_encryption.py
```

The tests for encryption, signatures, wrong keys and changed messages passed.

## Deliverables (From the Project Assignment)

### 1. ZIP file - project code

Include these six files. **`crypto_utils.py` is the cryptographic module** the professor is referring to. The project also needs `protocol.py` because the client and server import it.

- [ ] `server.py` - TCP server, message routing and malicious-server modes
- [ ] `client.py` - client registration, sending, receiving and verifying messages
- [ ] `crypto_utils.py` - **cryptographic module:** RSA keys, AES encryption/decryption and digital signatures
- [ ] `protocol.py` - JSON message sending and receiving functions
- [ ] `requirements.txt` - Python dependency for setup
- [ ] `README.md` - setup, commands and testing instructions

The PDF does not specifically require the individual test/demo files inside the ZIP, but **include them as supporting project files** so the professor can run your tests and demonstrations:

- [ ] `test_encryption.py` - encryption, signing and message-tampering tests
- [ ] `test_fingerprints.py` - trusted public-key fingerprint tests
- [ ] `test_keys.py` - RSA key saving/loading and password test
- [ ] `test_protocol.py` - JSON/TCP protocol tests
- [ ] `test_public_keys.py` - public-key registration and lookup tests
- [ ] `test_server.py` - server registration and user-list tests
- [ ] `demo_windows.py` - paced malicious-server demo in separate Alice, Bob and Carol windows
- [ ] `demo_malicious.py` - malicious-server demo in one labeled terminal
- [ ] `open_demo_windows.ps1` - opens separate Windows client/server terminals for a manual demo

**Do not include:** the `keys/` folder, `*_private.pem` files, passwords, `.venv/`, or `__pycache__/`. `.gitignore` can stay in the GitHub repository; it is not needed to run the ZIP.

### 2. Other submissions

- [ ] **Two-minute video demonstration:** Show the server, multiple clients, encrypted message exchange, client-side decryption, and at least one error or security test. Submit the video file separately as instructed.
- [ ] **1-2 page PDF report:** Summarize the project design, encryption and decryption process, testing results, challenges, and limitations. Submit the report PDF separately.
- [ ] **GitHub repository link:** Submit https://github.com/airforcecoder/csc154-secure-chat containing the full source code, `requirements.txt`, README and supporting files.

**For the video:** The assignment asks for Alice, Bob, and Carol connected to the same server, a verified and decrypted message from Alice to Bob, server logs showing ciphertext rather than plaintext, and malicious-server attack examples.

## Progress

### Ian
- [x] Steps 0-3: Original chat code, JSON protocol, server and client changes
- [x] Step 4: RSA keys and password-protected key files
- [x] Step 5: AES encryption and signatures
- [x] Step 6: Tests for changed messages and bad signatures
- [x] Step 7: Server stores public keys and responds to key requests

### Tony
- [x] Step 8: Load keys in the client and check other users' public keys
- [x] Steps 9-11: Send, receive and verify encrypted messages
- [x] Step 12: Malicious server tests

### Both
- [x] Test with Alice, Bob and Carol
- [ ] Finish the video, report and ZIP

## Notes

Normal encrypted communication works, and the application was able to defend against all four attacks.
Server logs the cipher text instead of plain text messages. Replay protection resets on client restarts, and our public key distribution relies on trusting the server.


Don't include private keys or passwords in GitHub or the ZIP. The `keys/` folder is ignored by Git.

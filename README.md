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

- [ ] **ZIP file:** Include the server code, client code, cryptographic module, and README with exact execution instructions. **Do not include private keys or passwords.**
- [ ] **Two-minute video demonstration:** Show the server, multiple clients, encrypted message exchange, client-side decryption, and at least one error or security test.
- [ ] **1–2 page PDF report:** Summarize the project design, encryption and decryption process, testing results, challenges, and limitations.
- [ ] **GitHub repository link:** Submit a link containing the complete source code, `requirements.txt`, README, and supporting project files.

**For the demonstration:** The assignment asks for Alice, Bob, and Carol connected to the same server, a verified and decrypted message from Alice to Bob, server logs showing ciphertext rather than plaintext, and malicious-server attack examples.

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

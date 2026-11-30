# client.py
# Ian Wright - Tony Tan
# CSC 154
# Programming Project

import sys
import socket
import threading
import hashlib

from pathlib import Path # Allows for easier path handling
from cryptography.hazmat.primitives import serialization # Converts cryptographic keys into bytes to be transferred/saved
from crypto_utils import generate_key_pair, load_keys, save_keys, encrypt_and_sign, decrypt_and_verify

from cryptography.hazmat.primitives.asymmetric import rsa # Used for RSA related checks
from datetime import datetime, timezone

# CSC 154 - Commit 3 - Use our JSON functions instead of sending regular text
from protocol import send_json, receive_json


# Make a fingerprint from a public key so we can check who it belongs to
def get_fingerprint(public_key):
    key_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return hashlib.sha256(key_bytes).hexdigest()

def key_register(username):
    # Defines filepath for private and public .pem files, for RSA keys
    private_path = Path("keys") / f"{username}_private.pem"
    public_path = Path("keys") / f"{username}_public.pem"

    # Load key if it exists
    if private_path.exists() and public_path.exists():
        password = input("Enter your password for RSA Key: ")
        return load_keys(username, password)

    # No Key Exists, generate key
    password = input("Enter password for new RSA Key:")
    private_key, public_key = generate_key_pair()

    save_keys(username, password, private_key, public_key)

    return private_key, public_key
    

def receive_messages(reader, public_key_cache, key_lock, private_key, username, expected_fingerprints):
    # This still runs in its own thread so I can keep typing while messages come in

    highest_accepted_message = {}
    while True:
        try:
            # Get the next JSON message from the server
            message = receive_json(reader)

            # If nothing comes through, the server probably disconnected
            if message is None:
                print("Disconnected from server.")
                break

            # Find out what kind of message the server sent
            message_type = message["type"]

            # For now just print what came back
            # We'll make these look nicer after we get everything connected
            if message_type == "key_response":
                selected_user = message.get("username")
                pem_text = message.get("public_key")
                if not isinstance(selected_user, str):
                    print("Invalid username in key response.")
                    continue
                # Check if the public key was provided
                if not isinstance(pem_text, str):
                    print("Invalid public key.")
                    continue
                try:
                    received_public_key = serialization.load_pem_public_key(pem_text.encode("ascii"))
                except (ValueError, UnicodeError) as e:
                    print(f"Invalid public key: {e}")
                    continue
                # Check RSA key type and size to ensure its 2048 bits at least
                if not isinstance(received_public_key, rsa.RSAPublicKey) or received_public_key.key_size < 2048:
                    print("Invalid RSA public key.")
                    continue
                # Only trust the key if its fingerprint matches the one we got from the user
                with key_lock:
                    trusted_fingerprint = expected_fingerprints.get(selected_user)
                if trusted_fingerprint is None:
                    print(f"Public key rejected for {selected_user}: no trusted fingerprint.")
                    continue
                if get_fingerprint(received_public_key) != trusted_fingerprint:
                    print(f"Public key rejected for {selected_user}: fingerprint does not match.")
                    continue
                # Store the verified public key in cache
                with key_lock:
                    if(selected_user not in public_key_cache):
                        public_key_cache[selected_user] = received_public_key
                        print(f"Cached {selected_user}'s public key.")
                    else:
                        print(f"{selected_user}'s public key is already cached.")
            elif message_type == "secure_message":
                sender = message.get("from")

                received_message_number = message.get("message_number")
                if(type(received_message_number) is not int or received_message_number < 1):
                    print("Message rejected: message number is invalid.")
                    continue
                if received_message_number <= highest_accepted_message.get(sender, 0): #Gets the highest accepted message number from the sender, if the sender doesn't exist, 0 is returned.
                    print("Message rejected: Replay attack")
                    continue
                with key_lock:
                    sender_public_key = public_key_cache.get(sender)
                    # Check if the sender's public key is cached
                    if sender_public_key is None:
                        print(f"Public key not cached for {sender}. Use KEY {sender} first.")
                        continue
                try:
                    plaintxt_msg = decrypt_and_verify(message, private_key, sender_public_key, username)
                    highest_accepted_message[sender] = received_message_number # Counts for replay attack
                    print(f"Signature has been verified for {sender}: {plaintxt_msg}")
                except ValueError as e:
                    print(f"Message rejected: {e}")
            else:
                print(message)
            # If the server says goodbye, stop receiving
            if message_type == "goodbye":
                break

        except Exception as e:
            # If something breaks, stop this receiving thread
            print("Error receiving message:", e)
            break



def show_menu():
    print("\n========== CHAT COMMANDS ==========")
    print("LIST    Show connected users")
    print("KEY <username> Retrieves a public key after checking its fingerprint")
    print("FINGERPRINT Shows your own public key fingerprint")
    print("MSG <username> <message> Sends an encrypted message")
    print("HELP    Show this menu again")
    print("QUIT    Leave the chatroom")
    print("===================================\n")


def main():
    # Need hostname and port or else the client will not know where to connect.
    if len(sys.argv) != 3:
        print("usage: python3 client.py <hostname> <port>")
        sys.exit(1)

    # Grab the hostname and port from command line.
    host = sys.argv[1]
    port = int(sys.argv[2])

    username = input("Enter your username: ").strip()
    try:
        private_key, public_key = key_register(username)
    except FileNotFoundError:
        print("Error retrieviing keys for " + username)
        return

    # Converts public key into a PEM string that can be sent with JSON
    public_key_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("ascii")

    print("Your public key fingerprint:", get_fingerprint(public_key))
    print("Share this directly with other users, not through the server.")

    # Make the TCP socket.
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Try connecting to the server.
    try:
        client_socket.connect((host, port))

    except Exception as e:
        # If it cannot connect just print the error and quit.
        print("Could not connect to server:", e)
        sys.exit(1)

    # CSC 154 - Commit 3 - Make a reader for JSON messages
    # rb means read binary, so we can read the bytes coming from the server
    reader = client_socket.makefile("rb")

    
    # CSC 154 - Commit 3 - Use our JSON reader for incoming messages
    # This thread still lets me receive messages while I'm typing

    public_key_cache = {}
    expected_fingerprints = {}
    key_lock = threading.Lock() # Helps prevents two threads from interfering with each other.
    message_number = 0
    receive_thread = threading.Thread(
        target=receive_messages,
        args=(reader, public_key_cache, key_lock, private_key, username, expected_fingerprints)
    )


    # Daemon means this thread dies too when the program closes.
    receive_thread.daemon = True

    # Start the thread.
    receive_thread.start()

    # Send the username and public key to the server using JSON
    send_json(client_socket, {
        "type": "register",
        "username": username,
        "public_key": public_key_pem
    })

    # Show the commands after registering
    show_menu()


    # Keep letting the user type commands.
    while True:
        try:
            # Read whatever the user types.
            user_input = input().strip()

            # Ignore empty enter presses.
            if not user_input:
                continue

            
            # CSC 154 - Commit 3 - Send commands using JSON now
            # Make the command uppercase so list and LIST both work
            command = user_input.upper()

            if command == "LIST":
                # Ask the server who is connected
                send_json(client_socket, {
                    "type": "users_request"
                })

            elif command == "QUIT":
                # Tell the server we're leaving
                send_json(client_socket, {
                    "type": "quit"
                })
                break
            elif user_input.split()[0].upper() == "KEY":
                parts_of_command = user_input.split()
                if(len(parts_of_command) != 2):
                    print("Invalid command, use: KEY <username>")
                    continue
                selected_user = parts_of_command[1]

                with key_lock:
                    if selected_user in public_key_cache:
                        print(f"{selected_user}'s public key is already in the public key cache.")
                        continue
                # Get the fingerprint directly from the other user before requesting the key
                print(f"Get {selected_user}'s fingerprint from them directly, not from the server.")
                expected = input("Enter their SHA-256 fingerprint: ").strip().lower().replace(":", "")
                if len(expected) != 64 or any(ch not in "0123456789abcdef" for ch in expected):
                    print("Invalid fingerprint. Enter 64 hex characters.")
                    continue
                with key_lock:
                    expected_fingerprints[selected_user] = expected
                send_json(client_socket, {
                    "type": "key_request",
                    "username": selected_user
                })
            elif user_input.split()[0].upper() == "MSG":
                parts_of_command = user_input.split(maxsplit=2) # Need maxsplit=2 in order to allow multiple words in the message.

                if len(parts_of_command) != 3:
                    print("Invalid command, use: MSG <username> <message>")
                    continue
                recipient = parts_of_command[1]
                plaintxt_msg = parts_of_command[2]

                with key_lock:
                    recipient_public_key = public_key_cache.get(recipient)

                    if recipient_public_key is None:
                        print(f"There is no public key cached for {recipient}. Use 'KEY {recipient}' first.")
                        continue
                message_number += 1
                timestamp = datetime.now(timezone.utc).isoformat()

                # Step 1: Encrypt and Sign The mssage:

                try:
                    encrypted_message = encrypt_and_sign(plaintxt_msg, username, recipient, message_number, timestamp, private_key, recipient_public_key)
                    send_json(client_socket, encrypted_message)
                    print(f"Sent encrypted signed message to {recipient}")
                except ValueError:
                    print(f"Unable to send encrypted signed message to {recipient}")

            elif command == "FINGERPRINT":
                print("Your public key fingerprint:", get_fingerprint(public_key))

            elif command == "HELP":
                # Just show the commands again
                show_menu()

            else:
                # We haven't added encrypted messages yet
                print("Unknown command. Try LIST, KEY, FINGERPRINT, MSG, HELP, or QUIT.")


        except KeyboardInterrupt:
            # If Ctrl+C happens try to quit normally first.
            try:
                # Send quit using JSON instead of regular text
                send_json(client_socket, {"type": "quit"})
            except Exception:
                pass

            break

        except Exception:
            # If something random breaks just leave the loop.
            break

    
    # Give the receiving thread a chance to get the goodbye message
    # Wait up to 2 seconds before closing the client
    receive_thread.join(timeout=2)

    # Close the reader if the thread is finished
    if not receive_thread.is_alive():
        reader.close()

    # Close the socket before ending thepython client.py 127.0.0.1 5000 program
    client_socket.close()
    print("Client closed.")


if __name__ == "__main__":
    main()
# server.py
# Ian Wright - Tony Tan
# CSC 154
# Programming Project
# Chat Server
# CSC 154 - Commit 2 - Change the server to use JSON

import sys
import socket
import threading
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

import base64 # Used to flip ciphertext byte

# Use the JSON functions we made in Commit 1
from protocol import send_json, receive_json

# Only 10 users can be registered in the chat at once
MAX_USERS = 10

# This dictionary keeps track of users in the chat
# Each username has a socket and a lock for sending messages
clients = {}


# This dictionary keeps track of everyone's public key.
# When someone wants to message another user, they can ask the server for their key.
public_keys = {}


# This lock is here because multiple threads could touch clients at the same time
clients_lock = threading.Lock()


def send_message(client_socket, send_lock, message):
    # Only let one thread send to this client at a time
    # This way two JSON messages don't get mixed together
    with send_lock:
        send_json(client_socket, message)


def client_handler(client_socket, client_address, attack_mode):
    # This function handles one client in its own thread
    print("Connected with", client_address)

    # If the client does nothing for 300 seconds, it times out
    client_socket.settimeout(300)

    # Starts as None because they have not registered yet
    username = None

    # Read one complete JSON message at a time
    # rb means read binary, since the socket gives us bytes
    reader = client_socket.makefile("rb")

    # Every client gets its own lock so sends don't overlap
    send_lock = threading.Lock()

    try:
        while True:
            try:
                # Wait for the next JSON message from this client
                message = receive_json(reader)

                # If nothing comes through, the client probably left
                if message is None:
                    print("Client disconnected:", client_address)
                    break

                # Get the command from the type in the JSON message
                command = message["type"]
                print("Received command from", client_address, ":", command)

                # REGISTER username (this replaces JOIN from CSC 138)
                if command == "register":
                    # Grab the username from the JSON message
                    requested_username = message.get("username")
                    # Grab their public key too so other users can request it later
                    requested_public_key = message.get("public_key")

                    # Make sure they actually gave us a username
                    if not isinstance(requested_username, str) or not requested_username.strip():
                        send_message(client_socket, send_lock, {
                            "type": "error",
                            "message": "Please enter a valid username."
                        })
                        continue

                    # Make sure they sent a public key with their username
                    if not isinstance(requested_public_key, str) or not requested_public_key.strip():
                        send_message(client_socket, send_lock, {
                            "type": "error",
                            "message": "Please provide a public key."
                        })
                        continue

                    requested_username = requested_username.strip()


                    # Make sure they actually sent an RSA public key.
                    # We also need it to be at least 2048 bits for the project.
                    try:
                        public_key = serialization.load_pem_public_key(
                            requested_public_key.encode("utf-8")
                        )

                        if not isinstance(public_key, rsa.RSAPublicKey):
                            raise ValueError("Not an RSA key.")

                        if public_key.key_size < 2048:
                            raise ValueError("RSA key is too small.")

                    except (ValueError, TypeError) as e:
                        # Don't register the user if their key isn't valid
                        send_message(client_socket, send_lock, {
                            "type": "error",
                            "message": "Invalid public key."
                        })
                        continue


                    # Check everything before letting them register
                    with clients_lock:
                        if username is not None:
                            error = "You are already registered."

                        elif len(clients) >= MAX_USERS:
                            error = "Too many users."

                        elif requested_username in clients:
                            error = "Username already taken."

                        else:

                            # Save the username, connection and public key
                            username = requested_username
                            clients[username] = (client_socket, send_lock)
                            public_keys[username] = requested_public_key
                            error = None


                            # Get the other users so we can tell them who joined
                            other_clients = [
                                info for name, info in clients.items()
                                if name != username
                            ]

                    if error is not None:
                        send_message(client_socket, send_lock, {
                            "type": "error",
                            "message": error
                        })
                        continue

                    # Tell this client they joined
                    send_message(client_socket, send_lock, {
                        "type": "registered",
                        "username": username,
                        "message": username + " joined! Connected to server!"
                    })
                    print(username, "Joined the Chatroom")

                    # Tell everyone else this user joined
                    for other_socket, other_lock in other_clients:
                        try:
                            send_message(other_socket, other_lock, {
                                "type": "user_joined",
                                "username": username
                            })
                        except Exception:
                            print("Could not notify another user")

                # LIST (now sent as users_request through JSON)
                elif command == "users_request":
                    # They need to register before using LIST
                    if username is None:
                        send_message(client_socket, send_lock, {
                            "type": "error",
                            "message": "Unregistered User. Please register first."
                        })
                    else:
                        # Get everyone who is connected
                        with clients_lock:
                            user_list = list(clients.keys())

                        # Send the user list back as JSON
                        send_message(client_socket, send_lock, {
                            "type": "users_response",
                            "users": user_list
                        })
                        print(username, "requested LIST")


                # This lets users request someone else's public key.
                # The server looks up the username and sends their key back.
                elif command == "key_request":
                    # Make sure they registered first
                    if username is None:
                        send_message(client_socket, send_lock, {
                            "type": "error",
                            "message": "Please register first."
                        })
                        continue

                    # Get the username they're asking about
                    requested_user = message.get("username")

                    # Look for their public key
                    with clients_lock:
                        public_key = public_keys.get(requested_user)

                    # If we couldn't find the user, send an error
                    if public_key is None:
                        send_message(client_socket, send_lock, {
                            "type": "error",
                            "message": "Public key not found."
                        })

                    else:
                        # Send the public key back to whoever requested it
                        send_message(client_socket, send_lock, {
                            "type": "key_response",
                            "username": requested_user,
                            "public_key": public_key
                        })

                elif command == "secure_message":
                    recipient = message.get("to")
                    if attack_mode == "ciphertext":
                        ciphertext = bytearray(base64.b64decode(message["ciphertext"]))
                        ciphertext[0] ^= 1 # XOR
                        message["ciphertext"] = base64.b64encode(ciphertext).decode("ascii")
                        print("Attack: Ciphertext modified.")
                    elif attack_mode == "recipient":
                        message["to"] = "Carol"
                        print("Attack: recipient header modified.")
                    elif attack_mode == "redirect":
                        recipient = "Carol"
                        print("Attack: Message was redirected to Carol.")
                    # Find the connection for the recipient:
                    with clients_lock:
                        client_info = clients.get(recipient)
                    if client_info is None:
                        
                        send_message(client_socket, send_lock, {
                            "type": "error",
                            "message": f"{recipient} is not online for this message to be sent."
                        })
                        continue
                    recipient_socket, recipient_lock = client_info
                    send_message(recipient_socket, recipient_lock, message)
                    print(f"Relayed {username} to {recipient}: {message['ciphertext']}")
                    if attack_mode == "replay":
                        send_message(recipient_socket, recipient_lock, message)
                        print("Attack: Replay attack.")
                # QUIT (now sent as quit through JSON)
                elif command == "quit":
                    # Tell the user goodbye and then leave the loop
                    send_message(client_socket, send_lock, {
                        "type": "goodbye",
                        "message": "Goodbye."
                    })
                    print(username or "Unregistered client", "is quitting")
                    break

                else:
                    # Don't use the old plaintext MESG, BCST or LOG commands
                    send_message(client_socket, send_lock, {
                        "type": "error",
                        "message": "Unknown Message"
                    })

            except socket.timeout:
                # This happens if they sit there too long
                print("Client timed out:", client_address)
                break

            except ValueError as e:
                # The JSON message was missing something or was not valid
                print("Invalid JSON from", client_address, ":", e)
                try:
                    send_message(client_socket, send_lock, {
                        "type": "error",
                        "message": str(e)
                    })
                except Exception:
                    pass
                break

            except Exception as e:
                # If something breaks with this client, don't crash the server
                print("Error with client", client_address, ":", e)
                break

    finally:
        # Remove this user when they leave or lose the connection
        with clients_lock:

            if username is not None and username in clients:
                # Remove the user from the chat when they leave
                del clients[username]

                # Remove their public key too since they're not online anymore
                public_keys.pop(username, None)

                print(username, "left the chatroom")


                # Grab everyone who's still online
                other_clients = list(clients.values())
            else:
                other_clients = []

        # Close our reader and socket when we're done
        reader.close()
        client_socket.close()
        print("Connection closed for", client_address)

        # Tell everyone else that this user left
        if username is not None:
            for other_socket, other_lock in other_clients:
                try:
                    send_message(other_socket, other_lock, {
                        "type": "user_left",
                        "username": username
                    })
                except Exception:
                    print("Could not notify another user")


def main():
    # Server needs the port number from the command line
    if len(sys.argv) not in (2, 3):
        print("Usage: python server.py <port> [attack]")
        sys.exit(1)
    attack_mode = None
    if len(sys.argv) == 3:
        attack_mode = sys.argv[2]
        if attack_mode not in ("ciphertext", "recipient", "redirect", "replay"):
            print("Invalid attack mode.")
            sys.exit(1)
        print(f"Malicious server mode has been enabled with attack: {attack_mode}")
    # Convert the port into an int
    port = int(sys.argv[1])

    # Make TCP server socket
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Lets me reuse the port if I restart the server fast
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    # Bind to all interfaces on this port
    server_socket.bind(("0.0.0.0", port))

    # Start listening for clients
    server_socket.listen(10)


    # Check every second instead of waiting forever
    # This way Ctrl+C can stop the server
    server_socket.settimeout(1.0)

    print("The Chat Server Started")
    print("Press Ctrl+C to stop the server")

    try:
        while True:
            try:
                # Wait for a new client to connect
                client_socket, client_address = server_socket.accept()

            except socket.timeout:
                # Nobody connected yet, just keep waiting
                continue

            # Make a thread for this client
            client_thread = threading.Thread(
                target=client_handler,
                args=(client_socket, client_address, attack_mode)
            )

            # This way client threads won't stop the server from closing
            client_thread.daemon = True

            client_thread.start()

    except KeyboardInterrupt:
        # If I press Ctrl+C, stop the server
        print("\nStopping the chat server...")

    finally:
        # Close the server socket before ending
        server_socket.close()
        print("Chat Server Closed")


if __name__ == "__main__":
    main()

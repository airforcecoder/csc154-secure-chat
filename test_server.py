# test_server.py
# CSC 154 - Test JSON chat registration and server user lists
# Run a normal server first: python server.py 5000

import socket
from cryptography.hazmat.primitives import serialization
from crypto_utils import generate_key_pair
from protocol import send_json, receive_json


def pem(public_key):
    return public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("ascii")


def test_server():
    _, alice_public = generate_key_pair()
    _, bob_public = generate_key_pair()

    print("\nTEST 1: Alice and Bob register over TCP with their valid RSA public keys. Both registrations must succeed.")
    with socket.create_connection(("127.0.0.1", 5000)) as alice, \
         socket.create_connection(("127.0.0.1", 5000)) as bob:
        alice_reader = alice.makefile("rb")
        bob_reader = bob.makefile("rb")
        try:
            send_json(alice, {"type": "register", "username": "Alice", "public_key": pem(alice_public)})
            response = receive_json(alice_reader)
            assert response["type"] == "registered", response

            send_json(bob, {"type": "register", "username": "Bob", "public_key": pem(bob_public)})
            response = receive_json(bob_reader)
            assert response["type"] == "registered", response
            notification = receive_json(alice_reader)
            assert notification["type"] == "user_joined" and notification["username"] == "Bob"
            print("PASS: Alice and Bob registered and Alice was notified when Bob joined.")

            print("\nTEST 2: Alice asks for the user list. It must contain both Alice and Bob.")
            send_json(alice, {"type": "users_request"})
            response = receive_json(alice_reader)
            assert response["type"] == "users_response", response
            assert {"Alice", "Bob"}.issubset(set(response["users"]))
            print("PASS: The server returned both connected users.")

            print("\nTEST 3: Bob quits. The server must notify Alice and remove Bob from the user list.")
            send_json(bob, {"type": "quit"})
            response = receive_json(bob_reader)
            assert response["type"] == "goodbye", response
            notification = receive_json(alice_reader)
            assert notification["type"] == "user_left" and notification["username"] == "Bob"
            send_json(alice, {"type": "users_request"})
            response = receive_json(alice_reader)
            assert response["type"] == "users_response" and "Bob" not in response["users"], response
            print("PASS: Bob left and was removed from the online list.")

            print("\nTEST 4: Alice quits. The server must send a goodbye response.")
            send_json(alice, {"type": "quit"})
            response = receive_json(alice_reader)
            assert response["type"] == "goodbye", response
            print("PASS: Alice disconnected normally.")
        finally:
            alice_reader.close()
            bob_reader.close()

    print("\nPASS: All server registration and user-list tests passed.")


if __name__ == "__main__":
    test_server()

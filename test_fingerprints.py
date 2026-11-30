# test_fingerprints.py
# CSC 154 - Check public key fingerprints

import io
import json
import threading

from cryptography.hazmat.primitives import serialization
from crypto_utils import generate_key_pair
from client import get_fingerprint, receive_messages


# Send a pretend key response to the client without starting the server
def check_key_response(public_key, trusted_fingerprint=None):
    pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("ascii")

    response = {
        "type": "key_response",
        "username": "Bob",
        "public_key": pem
    }
    reader = io.BytesIO((json.dumps(response) + "\n").encode("utf-8"))
    cache = {}
    trusted = {} if trusted_fingerprint is None else {"Bob": trusted_fingerprint}

    receive_messages(reader, cache, threading.Lock(), None, "Alice", trusted)
    return cache


# A real key should pass, but a substituted key should be rejected
def test_fingerprints():
    _, bob_public = generate_key_pair()
    _, fake_public = generate_key_pair()

    bob_fingerprint = get_fingerprint(bob_public)

    print("\nTEST 1: Alice receives Bob's real public key and checks its independently trusted fingerprint. It must be accepted.")
    valid_cache = check_key_response(bob_public, bob_fingerprint)
    assert "Bob" in valid_cache
    assert valid_cache["Bob"].public_numbers() == bob_public.public_numbers()
    print("PASS: Correct public key accepted!")

    print("\nTEST 2: A simulated malicious server substitutes its own valid RSA key for Bob's. The fingerprint mismatch must be rejected.")
    fake_cache = check_key_response(fake_public, bob_fingerprint)
    assert "Bob" not in fake_cache
    print("PASS: Fake public key rejected!")

    print("\nTEST 3: Alice has no independently trusted fingerprint for Bob. The server-provided key must be rejected.")
    missing_cache = check_key_response(bob_public)
    assert "Bob" not in missing_cache
    print("PASS: Public key without trusted fingerprint rejected!")


if __name__ == "__main__":
    test_fingerprints()

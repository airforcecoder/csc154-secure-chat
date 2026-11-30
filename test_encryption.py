
# test_encryption.py
# Ian Wright - Tony Tan
# CSC 154 - Commit 5 - Testing encryption

from datetime import datetime, timezone

from crypto_utils import (
    generate_key_pair,
    encrypt_message,
    decrypt_message,
    encrypt_aes_key,
    decrypt_aes_key,
    make_signed_data,
    sign_message,
    verify_signature,
    encrypt_and_sign,
    decrypt_and_verify
)

import base64


# This function tests sending an encrypted message from Alice to Bob.
# We want to make sure Bob can verify it and get the original message back.
def test_encryption():
    print("\nTEST 1: Alice signs and encrypts a message for Bob. Bob verifies the signature and decrypts the original text.")
    # Make RSA keys for Alice and Bob
    alice_private, alice_public = generate_key_pair()
    bob_private, bob_public = generate_key_pair()

    # This is the message Alice wants to send Bob
    message = "Hello Bob!"
    sender = "alice"
    recipient = "bob"
    message_number = 1
    timestamp = datetime.now(timezone.utc).isoformat()

    # First encrypt the message using AES
    aes_key, nonce, ciphertext = encrypt_message(message)

    # Encrypt the AES key using Bob's public key
    encrypted_key = encrypt_aes_key(aes_key, bob_public)

    # Put all the message information together for signing
    data = make_signed_data(
        sender, recipient, message_number, timestamp,
        encrypted_key, nonce, ciphertext
    )

    # Alice signs the data using her private key
    signature = sign_message(data, alice_private)

    print("Original message:", message)
    print("Encrypted message:", ciphertext.hex())

    # Bob checks the signature using Alice's public key
    valid = verify_signature(data, signature, alice_public)

    if valid:
        print("Signature verified!")

        # Bob uses his private key to unlock the AES key
        bob_aes_key = decrypt_aes_key(encrypted_key, bob_private)

        # Now Bob can decrypt the actual message
        decrypted_message = decrypt_message(bob_aes_key, nonce, ciphertext)

        print("Decrypted message:", decrypted_message)

        # Make sure Bob got the same message Alice sent
        assert decrypted_message == message
        print("PASS: Encryption test passed!")


        # Now lets test what happens if someone changes the encrypted message.
        # Bob should reject it because the signature won't match.
        print("\nTEST 2: A simulated malicious server changes a ciphertext byte but keeps Alice's original signature. Verification must fail.")
        changed_ciphertext = bytearray(ciphertext)

        # Change one byte of the encrypted message
        changed_ciphertext[0] ^= 1

        # Put the message information together again with the changed ciphertext
        changed_data = make_signed_data(
            sender, recipient, message_number, timestamp,
            encrypted_key, nonce, bytes(changed_ciphertext)
        )

        # Check the original signature against the changed message
        valid = verify_signature(changed_data, signature, alice_public)

        if not valid:
            print("PASS: Changed message rejected!")
        else:
            raise AssertionError("ERROR: Changed message was accepted!")

        
        print("\nTEST 3: Someone tries to decrypt Bob's AES key with Alice's private RSA key. Decryption must fail.")
        # Now lets see what happens if someone uses the wrong RSA private key.
        # The AES key was encrypted for Bob, so Alice's private key shouldn't work.
        try:
            # Try unlocking Bob's AES key using Alice's private key
            wrong_key = decrypt_aes_key(encrypted_key, alice_private)

            # If this works, something went wrong
            raise AssertionError("ERROR: Wrong RSA key was accepted!")

        except ValueError:
            # The wrong private key couldn't decrypt it
            print("PASS: Wrong RSA key rejected!")

        
        print("\nTEST 4: Bob signs data that claims to be from Alice. Bob's valid signature must not pass verification using Alice's public key.")
        # Now lets test what happens if the message has the wrong signature.
        # Bob shouldn't accept it if someone else signed the message.
        wrong_signature = sign_message(data, bob_private)

        # The message says it's from Alice, so check it using Alice's public key
        valid = verify_signature(data, wrong_signature, alice_public)

        if not valid:
            print("PASS: Wrong signature rejected!")
        else:
            raise AssertionError("ERROR: Wrong signature was accepted!")




    else:
        # This signature should work, so something is wrong if it doesn't
        raise AssertionError("ERROR: Original signature failed!")



# This function tests our full encryption and decryption process.
# Alice sends an encrypted message and Bob checks it before reading it.
def test_full_message():
    print("\nTEST 5: Full secure message flow: Alice encrypts and signs, then Bob verifies and decrypts.")
    # Make keys for Alice and Bob
    alice_private, alice_public = generate_key_pair()
    bob_private, bob_public = generate_key_pair()

    # Alice encrypts and signs a message for Bob
    timestamp = datetime.now(timezone.utc).isoformat()

    secure_message = encrypt_and_sign(
        "Hello Bob!",
        "alice",
        "bob",
        1,
        timestamp,
        alice_private,
        bob_public
    )

    # Bob checks the signature and decrypts the message
    message = decrypt_and_verify(
        secure_message,
        bob_private,
        alice_public,
        "bob"
    )

    # Make sure Bob received the correct message
    assert message == "Hello Bob!"
    print("PASS: Full message test passed!")

    print("\nTEST 6: A simulated malicious server changes a signed message number from 1 to 2. Signature verification must fail.")
    # Now change the message number to see if the signature catches it
    changed_message = secure_message.copy()
    changed_message["message_number"] = 2

    try:
        decrypt_and_verify(
            changed_message,
            bob_private,
            alice_public,
            "bob"
        )
        raise AssertionError("ERROR: Changed message was accepted!")

    except ValueError:
        print("PASS: Changed message number rejected!")


    
    print("\nTEST 7: A simulated malicious server changes the signed recipient from Bob to Carol. The client must reject it.")
    # Now lets test someone changing who the message is going to.
    # Alice sent it to Bob, so changing it to Carol should fail.
    changed_recipient = secure_message.copy()
    changed_recipient["to"] = "carol"

    try:
        # Try checking the changed message as Carol
        decrypt_and_verify(
            changed_recipient,
            bob_private,
            alice_public,
            "carol"
        )

    except ValueError as e:
        # The signature should fail because the recipient was changed
        assert str(e) == "Signature verification failed."
        print("PASS: Changed recipient rejected!")

    else:
        raise AssertionError("ERROR: Changed recipient was accepted!")



    print("\nTEST 8: A simulated malicious server changes the RSA-encrypted AES key but leaves Alice's signature unchanged. Verification must fail.")
    # Now lets test someone changing the encrypted AES key.
    # Bob should reject it because the signature won't match.
    changed_key_message = secure_message.copy()

    # Turn the encrypted key back into bytes so we can change one
    changed_key = bytearray(base64.b64decode(secure_message["encrypted_key"]))
    changed_key[0] ^= 1

    # Put the changed key back into the message
    changed_key_message["encrypted_key"] = base64.b64encode(changed_key).decode("ascii")

    try:
        # Try verifying the message with the changed key
        decrypt_and_verify(
            changed_key_message,
            bob_private,
            alice_public,
            "bob"
        )

    except ValueError as e:
        # The signature should fail before Bob tries to decrypt
        assert str(e) == "Signature verification failed."
        print("PASS: Changed AES key rejected!")

    else:
        raise AssertionError("ERROR: Changed AES key was accepted!")



    print("\nTEST 9: A simulated malicious server corrupts Alice's signature. Verification must fail.")
    # This tests what happens if someone changes the signature.
    # Bob should reject the message because the signature is no longer valid.
    changed_signature_message = secure_message.copy()

    # Turn the signature into bytes and change one byte
    changed_signature = bytearray(base64.b64decode(secure_message["signature"]))
    changed_signature[0] ^= 1

    # Put the changed signature back into the message
    changed_signature_message["signature"] = base64.b64encode(changed_signature).decode("ascii")

    try:
        # Try verifying the message with the changed signature
        decrypt_and_verify(
            changed_signature_message,
            bob_private,
            alice_public,
            "bob"
        )

    except ValueError as e:
        # The signature should fail before Bob decrypts anything
        assert str(e) == "Signature verification failed."
        print("PASS: Corrupted signature rejected!")

    else:
        raise AssertionError("ERROR: Corrupted signature was accepted!")



    print("\nTEST 10: A simulated malicious server creates its own RSA keys and a valid signature, then claims its message came from Alice. Bob must reject that signature using Alice's real public key.")
    attacker_private, attacker_public = generate_key_pair()
    forged = encrypt_and_sign("I am Alice", "alice", "bob", 2, timestamp, attacker_private, bob_public)
    forged_data = make_signed_data(
        forged["from"], forged["to"], forged["message_number"], forged["timestamp"],
        base64.b64decode(forged["encrypted_key"]),
        base64.b64decode(forged["nonce"]),
        base64.b64decode(forged["ciphertext"])
    )
    forged_signature = base64.b64decode(forged["signature"])
    assert verify_signature(forged_data, forged_signature, attacker_public)
    try:
        decrypt_and_verify(forged, bob_private, alice_public, "bob")
    except ValueError as e:
        assert str(e) == "Signature verification failed."
        print("PASS: The attacker's signature was valid under its own key, but Bob rejected it as Alice's.")
    else:
        raise AssertionError("ERROR: An attacker impersonated Alice!")


# Run both tests
if __name__ == "__main__":
    test_encryption()
    test_full_message()

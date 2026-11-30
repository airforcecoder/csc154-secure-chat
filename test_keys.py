# test_keys.py
# CSC 154 - Test RSA key generation, saving and password protection

import os
import tempfile
from crypto_utils import generate_key_pair, save_keys, load_keys


def test_keys():
    # Use a temporary folder so the test never overwrites real users' keys.
    original_dir = os.getcwd()
    with tempfile.TemporaryDirectory() as test_dir:
        try:
            os.chdir(test_dir)
            username = "test_alice"
            password = "temporary-test-password"

            print("\nTEST 1: Generate Alice's RSA key pair and save the private key with password protection.")
            private_key, public_key = generate_key_pair()
            save_keys(username, password, private_key, public_key)
            assert os.path.exists("keys/test_alice_private.pem")
            assert os.path.exists("keys/test_alice_public.pem")
            with open("keys/test_alice_private.pem", "rb") as key_file:
                saved_private = key_file.read()
            assert b"ENCRYPTED PRIVATE KEY" in saved_private
            print("PASS: Both PEM key files were saved and the private key is encrypted.")

            print("\nTEST 2: Alice enters her correct password. The program must load the same RSA keys.")
            loaded_private, loaded_public = load_keys(username, password)
            assert private_key.private_numbers() == loaded_private.private_numbers()
            assert public_key.public_numbers() == loaded_public.public_numbers()
            print("PASS: The correct password loaded Alice's original keys.")

            print("\nTEST 3: Someone tries to load Alice's private RSA key using the wrong password. Access must be rejected.")
            try:
                load_keys(username, password + "_wrong")
            except ValueError:
                print("PASS: The wrong password was rejected.")
            else:
                raise AssertionError("ERROR: The wrong password unlocked Alice's private key!")
        finally:
            os.chdir(original_dir)


if __name__ == "__main__":
    test_keys()

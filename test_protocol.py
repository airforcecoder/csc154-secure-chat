
# test_protocol.py
# CSC 154
# Tests the JSON message protocol

import socket
import unittest

from protocol import send_json, receive_json


class TestProtocol(unittest.TestCase):

    def setUp(self):
        # Create two connected sockets for testing
        self.sender, self.receiver = socket.socketpair()

        # Make a reader that can read one line at a time
        self.reader = self.receiver.makefile("rb")

    def tearDown(self):
        # Close everything after each test
        self.reader.close()
        self.sender.close()
        self.receiver.close()

    def test_normal_message(self):
        print("\nTEST: Send one valid JSON registration message through the socket. The received object must match.", flush=True)
        # Send a regular JSON message
        message = {"type": "register", "username": "Alice"}

        send_json(self.sender, message)
        result = receive_json(self.reader)

        self.assertEqual(result, message)
        print("PASS: Valid JSON registration arrived unchanged.", flush=True)

    def test_multiple_messages(self):
        print("\nTEST: Send two JSON messages back-to-back. The receiver must read them separately and in order.", flush=True)
        # TCP can deliver multiple messages together
        send_json(self.sender, {"type": "users_request"})
        send_json(self.sender, {"type": "quit"})

        first = receive_json(self.reader)
        second = receive_json(self.reader)

        self.assertEqual(first["type"], "users_request")
        self.assertEqual(second["type"], "quit")
        print("PASS: Both JSON messages were received in the correct order.", flush=True)

    def test_message_in_parts(self):
        print("\nTEST: Split one JSON message across multiple TCP writes. The receiver must reassemble a full message.", flush=True)
        # TCP can also deliver a message in separate pieces
        self.sender.sendall(b'{"type": "reg')
        self.sender.sendall(b'ister", "username": "Bob"}\n')

        result = receive_json(self.reader)

        self.assertEqual(result["username"], "Bob")
        print("PASS: The split JSON message was reconstructed.", flush=True)

    def test_invalid_json(self):
        print("\nTEST: Send malformed JSON. The receiver must reject it with ValueError.", flush=True)
        # The receiver should reject invalid JSON
        self.sender.sendall(b"not valid json\n")

        with self.assertRaises(ValueError):
            receive_json(self.reader)
        print("PASS: Malformed JSON was rejected.", flush=True)

    def test_missing_type(self):
        print("\nTEST: Try to send a JSON object without a type field. The sender must reject it.", flush=True)
        # Every message needs a type field
        with self.assertRaises(ValueError):
            send_json(self.sender, {"username": "Alice"})
        print("PASS: Missing type field was rejected.", flush=True)

    def test_disconnection(self):
        print("\nTEST: Close the sender connection. The receiver must return None without accepting a message.", flush=True)
        # Closing the sender should return None
        self.sender.close()

        result = receive_json(self.reader)

        self.assertIsNone(result)
        print("PASS: Closed connection correctly returned None.", flush=True)


if __name__ == "__main__":
    unittest.main()

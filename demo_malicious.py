# demo_malicious.py
# CSC 154 - Paced, real-client demo of malicious server behavior
#
# This launches our actual server.py and three actual client.py processes.
# It uses temporary demo-only keys, not anyone's real keys.
# Example: python demo_malicious.py --mode ciphertext --delay 2
#          python demo_malicious.py --mode all --delay 1

import argparse
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from crypto_utils import generate_key_pair, save_keys
from client import get_fingerprint

ROOT = Path(__file__).resolve().parent
USERS = ("Alice", "Bob", "Carol")
DEMO_PASSWORD = "temporary-demo-password"


def heading(message):
    print("\n" + "=" * 65, flush=True)
    print(message, flush=True)
    print("=" * 65, flush=True)


def launch(label, script, args, working_directory, events, processes, verbose):
    command = [sys.executable, "-u", str(ROOT / script), *args]
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE if label != "SERVER" else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=working_directory,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    processes.append(process)

    def read_output():
        for line in process.stdout:
            line = line.strip()
            if not line:
                continue
            events.put((label, line))
            # These are the useful lines for a short video.
            noteworthy = (
                "The Chat Server Started",
                "Joined the Chatroom",
                "Your public key fingerprint:",
                "Cached ",
                "Public key rejected",
                "Attack:",
                "Relayed ",
                "Signature has been verified",
                "Message rejected:",
                "Sent encrypted signed message",
                "Error receiving message:",
                "Could not connect",
            )
            if verbose or any(phrase in line for phrase in noteworthy):
                print(f"[{label}] {line}", flush=True)

    threading.Thread(target=read_output, daemon=True).start()
    return process


def send(client, line):
    if client.poll() is not None:
        raise RuntimeError("A demo client exited before the next command.")
    client.stdin.write(line + "\n")
    client.stdin.flush()


def wait_for(events, label, phrase, timeout=20):
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"Timed out waiting for [{label}] {phrase!r}")
        try:
            who, line = events.get(timeout=remaining)
        except queue.Empty:
            raise TimeoutError(f"Timed out waiting for [{label}] {phrase!r}")
        if who == label and phrase in line:
            return line


def pause(delay):
    if delay > 0:
        time.sleep(delay)


def create_demo_keys(directory):
    old_directory = os.getcwd()
    fingerprints = {}
    try:
        os.chdir(directory)
        for user in USERS:
            private_key, public_key = generate_key_pair()
            save_keys(user, DEMO_PASSWORD, private_key, public_key)
            fingerprints[user] = get_fingerprint(public_key)
    finally:
        os.chdir(old_directory)
    return fingerprints


def run_case(mode, delay, port, verbose):
    heading(f"DEMO: {mode.upper()} attack (server, Alice, Bob and Carol)")
    events = queue.Queue()
    processes = []

    with tempfile.TemporaryDirectory(prefix="csc154-demo-") as directory:
        try:
            print("[SETUP] Generating temporary password-protected RSA keys for all 3 users.", flush=True)
            fingerprints = create_demo_keys(directory)
            server = launch("SERVER", "server.py", [str(port), mode],
                            directory, events, processes, verbose)
            wait_for(events, "SERVER", "The Chat Server Started")
            pause(delay)

            clients = {}
            for user in USERS:
                print(f"\n[STEP] Connecting and registering {user}...", flush=True)
                process = launch(user, "client.py", ["127.0.0.1", str(port)],
                                 directory, events, processes, verbose)
                clients[user] = process
                send(process, user)
                send(process, DEMO_PASSWORD)
                wait_for(events, "SERVER", f"{user} Joined the Chatroom")
                pause(delay)

            heading("KEY CHECK: Each user gets the other's REAL fingerprint directly")
            # The demo controls its own local keys, so it knows the genuine fingerprints.
            # Do not get the expected fingerprint from the untrusted server.
            for user, other in (("Alice", "Bob"), ("Bob", "Alice"), ("Carol", "Alice")):
                print(f"[STEP] {user} requests {other}'s key using a trusted fingerprint.", flush=True)
                send(clients[user], f"KEY {other}")
                send(clients[user], fingerprints[other])
                wait_for(events, user, f"Cached {other}'s public key.")
                pause(delay)

            heading(f"ATTACK: Alice sends 'Hello Bob' while the server runs {mode} mode")
            send(clients["Alice"], "MSG Bob Hello Bob")
            if mode == "ciphertext":
                wait_for(events, "Bob", "Message rejected: Signature verification failed.")
                print("[PASS] Bob rejected ciphertext changed by the server.", flush=True)
            elif mode == "recipient":
                wait_for(events, "Bob", "Message rejected: This message was not meant for you.")
                print("[PASS] Bob rejected the message after the server changed 'to' to Carol.", flush=True)
            elif mode == "redirect":
                wait_for(events, "Carol", "Message rejected: This message was not meant for you.")
                print("[PASS] Carol rejected Bob's message after the server misrouted it.", flush=True)
            elif mode == "replay":
                wait_for(events, "Bob", "Signature has been verified for Alice: Hello Bob")
                wait_for(events, "Bob", "Message rejected: Replay attack")
                print("[PASS] Bob accepted the original signed message, then rejected its replay.", flush=True)
            pause(delay)
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    process.terminate()
            for process in reversed(processes):
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)


def main():
    parser = argparse.ArgumentParser(description="Paced CSC154 malicious server demo using real server/client processes.")
    parser.add_argument("--mode", choices=["ciphertext", "recipient", "redirect", "replay", "all"], default="ciphertext")
    parser.add_argument("--delay", type=float, default=1.5, help="Seconds to pause between demonstration steps (default: 1.5).")
    parser.add_argument("--port", type=int, default=5054, help="TCP port for demo (default: 5054).")
    parser.add_argument("--verbose", action="store_true", help="Show every line of client/server output.")
    args = parser.parse_args()
    if args.delay < 0:
        parser.error("--delay cannot be negative")
    modes = ["ciphertext", "recipient", "redirect", "replay"] if args.mode == "all" else [args.mode]
    try:
        for mode in modes:
            run_case(mode, args.delay, args.port, args.verbose)
        heading("PASS: All selected malicious-server demonstrations completed")
    except (OSError, RuntimeError, TimeoutError) as error:
        print(f"\n[FAIL] Demo stopped: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

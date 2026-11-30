# demo_windows.py
# CSC 154 - Paced attack demo: server here + Alice, Bob and Carol in 3 windows
#
# Windows PowerShell:
#   python demo_windows.py --mode normal --delay 3
#   python demo_windows.py --mode ciphertext --delay 3
#   python demo_windows.py --mode replay --delay 2
#
# Starts our REAL server.py and client.py in a temporary directory, without
# changing the encryption code or using anyone's actual private keys.

import argparse
import json
import os
import queue
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from client import get_fingerprint
from crypto_utils import generate_key_pair, save_keys

HERE = Path(__file__).resolve().parent
USERS = ("Alice", "Bob", "Carol")
PASSWORD = "temporary-demo-password"


def section(title):
    print("\n" + "=" * 66, flush=True)
    print(title, flush=True)
    print("=" * 66, flush=True)


def write_json(sock, message):
    sock.sendall((json.dumps(message) + "\n").encode("utf-8"))


def child_worker(role, control_port, port, demo_folder):
    """Runs in Alice/Bob/Carol's own real Windows console."""
    section(f"{role.upper()} - CSC154 SECURE CHAT")
    sock = socket.create_connection(("127.0.0.1", control_port), timeout=20)
    sock.settimeout(None)
    write_json(sock, {"type": "hello", "role": role})

    process = subprocess.Popen(
        [sys.executable, "-u", str(HERE / "client.py"), "127.0.0.1", str(port)],
        cwd=demo_folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        errors="replace", bufsize=1
    )
    # The key files were generated in an isolated demo directory.
    # Provide the username and demo-only key password automatically.
    def send_input(value, show=True):
        if process.poll() is not None:
            raise RuntimeError(f"{role} client exited.")
        if show:
            print(f">>> {value}", flush=True)
        process.stdin.write(value + "\n")
        process.stdin.flush()

    send_input(role, show=False)
    send_input(PASSWORD, show=False)

    def forward_client_output():
        try:
            for line in process.stdout:
                line = line.rstrip("\r\n")
                if not line:
                    continue
                print(f"[{role}] {line}", flush=True)
                write_json(sock, {"type": "event", "role": role, "line": line})
        except (OSError, BrokenPipeError):
            pass

    threading.Thread(target=forward_client_output, daemon=True).start()
    print(f"[{role}] Ready for paced demo commands.", flush=True)

    try:
        for raw in sock.makefile("r", encoding="utf-8"):
            data = json.loads(raw)
            if data.get("type") == "send":
                send_input(data["value"], show=data.get("show", True))
            elif data.get("type") == "notice":
                section(data["text"])
            elif data.get("type") == "stop":
                break
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"[{role}] Demo control stopped: {exc}", flush=True)
    finally:
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        sock.close()


def watch_server(server, events):
    for line in server.stdout:
        line = line.rstrip("\r\n")
        if line:
            print("[SERVER] " + line, flush=True)
            events.put(("SERVER", line))


def watch_client(role, reader, events):
    try:
        for raw in reader:
            data = json.loads(raw)
            if data.get("type") == "event":
                events.put((role, data.get("line", "")))
    except (OSError, ValueError):
        pass


def wait_for(events, who, text, timeout=20):
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"No [{who}] output containing: {text}")
        try:
            role, line = events.get(timeout=remaining)
        except queue.Empty:
            raise TimeoutError(f"No [{who}] output containing: {text}")
        if role == who and text in line:
            return


def make_test_keys(folder):
    old_dir = os.getcwd()
    fingerprints = {}
    try:
        os.chdir(folder)
        for user in USERS:
            private_key, public_key = generate_key_pair()
            save_keys(user, PASSWORD, private_key, public_key)
            fingerprints[user] = get_fingerprint(public_key)
    finally:
        os.chdir(old_dir)
    return fingerprints


def run_demo(mode, delay, port):
    if os.name != "nt":
        raise RuntimeError("Separate console windows require Windows. Use demo_malicious.py on other systems.")

    events = queue.Queue()
    windows = []
    client_sockets = {}
    server = None
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    control_port = listener.getsockname()[1]
    listener.listen(3)
    listener.settimeout(20)

    try:
        with tempfile.TemporaryDirectory(prefix="csc154-demo-") as folder:
            fingerprints = make_test_keys(folder)
            section("SERVER WINDOW - " + ("NORMAL CHAT" if mode == "normal" else "MALICIOUS MODE: " + mode.upper()))
            server_args = [sys.executable, "-u", str(HERE / "server.py"), str(port)]
            if mode != "normal":
                server_args.append(mode)
            server = subprocess.Popen(
                server_args,
                cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                errors="replace", bufsize=1
            )
            threading.Thread(target=watch_server, args=(server, events), daemon=True).start()
            wait_for(events, "SERVER", "The Chat Server Started")
            time.sleep(delay)

            # The original terminal remains the SERVER window. Only three new
            # windows open: Alice, Bob and Carol.
            for role in USERS:
                section(f"Connecting {role} in a NEW terminal")
                window = subprocess.Popen(
                    [
                        sys.executable, "-u", str(HERE / "demo_windows.py"),
                        "--worker", role, str(control_port), str(port), folder
                    ],
                    cwd=str(HERE),
                    creationflags=subprocess.CREATE_NEW_CONSOLE
                )
                windows.append(window)
                conn, _ = listener.accept()
                reader = conn.makefile("r", encoding="utf-8")
                hello = json.loads(reader.readline())
                if hello.get("type") != "hello" or hello.get("role") != role:
                    raise RuntimeError(f"Unexpected demo client connection for {role}")
                client_sockets[role] = conn
                threading.Thread(target=watch_client, args=(role, reader, events), daemon=True).start()
                wait_for(events, "SERVER", f"{role} Joined the Chatroom")
                time.sleep(delay)

            section("VERIFY KEYS - trusted fingerprints obtained directly from each user")
            for role, other in (("Alice", "Bob"), ("Bob", "Alice"), ("Carol", "Alice")):
                write_json(client_sockets[role], {"type": "notice", "text": f"KEY CHECK: {role} requests {other}'s REAL public key"})
                write_json(client_sockets[role], {"type": "send", "value": f"KEY {other}"})
                # The trusted SHA-256 fingerprint comes from keys created locally,
                # NOT from the potentially malicious chat server.
                write_json(client_sockets[role], {"type": "send", "value": fingerprints[other], "show": False})
                wait_for(events, role, f"Cached {other}'s public key.")
                time.sleep(delay)

            section("ALICE SENDS 'Hello Bob' - Watch the receiving client window")
            write_json(client_sockets["Alice"], {"type": "notice", "text": "Alice encrypts and signs Hello Bob before sending"})
            write_json(client_sockets["Alice"], {"type": "send", "value": "MSG Bob Hello Bob"})

            if mode == "normal":
                wait_for(events, "Bob", "Signature has been verified for Alice: Hello Bob")
                result_role = "Bob"
                result = "PASS: Bob VERIFIED and DECRYPTED Alice's original message."
            elif mode == "ciphertext":
                wait_for(events, "Bob", "Message rejected: Signature verification failed.")
                result_role = "Bob"
                result = "PASS: Bob REJECTED the server's altered ciphertext."
            elif mode == "recipient":
                wait_for(events, "Bob", "Message rejected: This message was not meant for you.")
                result_role = "Bob"
                result = "PASS: Bob REJECTED the changed recipient header."
            elif mode == "redirect":
                wait_for(events, "Carol", "Message rejected: This message was not meant for you.")
                result_role = "Carol"
                result = "PASS: Carol REJECTED the message intended for Bob."
            else:
                wait_for(events, "Bob", "Signature has been verified for Alice: Hello Bob")
                wait_for(events, "Bob", "Message rejected: Replay attack")
                result_role = "Bob"
                result = "PASS: Bob accepted the original and REJECTED the repeated message."

            write_json(client_sockets[result_role], {"type": "notice", "text": result})
            section(result)
            print("\nLeave the four windows visible for the video.", flush=True)
            try:
                input("Press ENTER here when you want to close the demo windows... ")
            except EOFError:
                time.sleep(max(3, delay))
    finally:
        for sock in client_sockets.values():
            try:
                write_json(sock, {"type": "stop"})
            except OSError:
                pass
        for window in windows:
            try:
                window.wait(timeout=4)
            except subprocess.TimeoutExpired:
                window.terminate()
                try:
                    window.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    window.kill()
        if server is not None:
            if server.poll() is None:
                server.terminate()
            try:
                server.wait(timeout=4)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        for sock in client_sockets.values():
            sock.close()
        listener.close()


def main():
    parser = argparse.ArgumentParser(description="Paced live demo with separate Alice, Bob and Carol Windows terminals.")
    parser.add_argument("--mode", choices=("normal", "ciphertext", "recipient", "redirect", "replay"), default="normal")
    parser.add_argument("--delay", type=float, default=2, help="Seconds between stages")
    parser.add_argument("--port", type=int, default=5054)
    parser.add_argument("--worker", nargs=4, metavar=("ROLE", "CONTROL_PORT", "SERVER_PORT", "DEMO_FOLDER"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        role, control_port, server_port, folder = args.worker
        child_worker(role, int(control_port), int(server_port), folder)
        return
    if args.delay < 0:
        parser.error("--delay must be nonnegative")
    try:
        run_demo(args.mode, args.delay, args.port)
    except (OSError, RuntimeError, TimeoutError) as exc:
        print("\nDEMO ERROR:", exc, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

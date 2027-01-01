"""Plays a short session against a running game and fails if anything is off.

    python3 tests/smoke.py create|return|immortal [host] [port]

create    makes the character Testerly, rides the cart to Medienne, saves, quits
return    logs in again and checks the character was kept
immortal  logs in again and checks the character has immortal commands
"""
import os
import re
import socket
import sys
import time

NAME, PASSWORD = "Testerly", os.environ.get("SMOKE_PASSWORD", "smoke-test-1")
MODE = sys.argv[1]
HOST = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
PORT = int(sys.argv[3]) if len(sys.argv) > 3 else 2323


class Session:
    def __init__(self):
        self.sock = socket.create_connection((HOST, PORT), timeout=5)
        self.sock.settimeout(0.3)

    def expect(self, pattern, seconds=15):
        text = ""
        end = time.time() + seconds
        while time.time() < end:
            try:
                data = self.sock.recv(65536)
            except socket.timeout:
                continue
            if not data:
                raise ConnectionError("the game closed the connection")
            text += re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", data.decode("latin-1")).replace("\r", "")
            if re.search(pattern, text):
                return text
        sys.exit("FAILED: expected %r, got:\n%s" % (pattern, text[-1500:]))

    def send(self, line, pattern):
        self.sock.sendall(line.encode() + b"\r\n")
        return self.expect(pattern)


PROMPT = r"<[^<>\n]*hp [^<>\n]*> $"
for attempt in range(60):  # Docker accepts connections before the game does
    try:
        game = Session()
        game.expect(r"Choice: ")
        break
    except OSError:
        time.sleep(1)
else:
    sys.exit("The game did not start")

if MODE == "create":
    for line, pattern in [
        ("1", r"Name: "), (NAME, r"assword: "), (PASSWORD, r"assword: "),
        (PASSWORD, r"Display type"), ("none", r"<return>"), ("", r"Y/N"), ("y", r"sex"),
        ("male", r"Select a class"), ("warrior", r"Select a race"), ("human", r"Enter choice"),
        ("done", r"alignment"), ("PN", r"<return>"), ("", r"<return>"), ("", r"Temple to Taranth"),
    ]:
        game.send(line, pattern)
    game.send("north", r"Village Square")
    game.send("ride", r"No charge")
    game.send("ride cart medienne", r"Cross Roads of Medienne")
    game.send("save", r"has been saved")
else:
    game.send(NAME, r"Password: ")
    game.send(PASSWORD, r"<return>")
    if MODE == "immortal":
        game.send("", r"<return>")
    game.send("", PROMPT)
    if MODE == "immortal":
        game.send("goto 107", r"Vnum: 107|already there")
        game.send("goto 903", r"Vnum: 903")
        game.send("who", r"Entity")
        game.send("save", r"has been saved")

game.send("quit", r"Thank you for visiting The Forest's Edge")
print("ok: " + MODE)

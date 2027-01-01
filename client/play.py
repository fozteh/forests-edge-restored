"""Small terminal client for The Forest's Edge Restored.

    python3 play.py [host] [port]
"""
import codecs
import os
import select
import socket
import sys
import termios

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 2323

IAC, WILL, WONT, DO, DONT, GA, ECHO = 255, 251, 252, 253, 254, 249, 1


def set_echo(fd, on):
    """Show or hide typing; the game hides it while you enter a password."""
    if not os.isatty(fd):
        return
    attr = termios.tcgetattr(fd)
    if on:
        attr[3] |= termios.ECHO
    else:
        attr[3] &= ~termios.ECHO
    termios.tcsetattr(fd, termios.TCSANOW, attr)


def strip_telnet(data, fd):
    """Remove telnet control codes. Returns (text bytes, incomplete tail)."""
    out = bytearray()
    i = 0
    while i < len(data):
        if data[i] != IAC:
            out.append(data[i])
            i += 1
            continue
        if i + 1 >= len(data):
            return bytes(out), data[i:]
        cmd = data[i + 1]
        if cmd in (WILL, WONT, DO, DONT):
            if i + 2 >= len(data):
                return bytes(out), data[i:]
            if data[i + 2] == ECHO and cmd in (WILL, WONT):
                set_echo(fd, cmd == WONT)
            i += 3
        else:
            i += 2
    return bytes(out), b""


def main():
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd) if os.isatty(fd) else None
    decoder = codecs.getincrementaldecoder("latin-1")()
    try:
        sock = socket.create_connection((HOST, PORT), timeout=5)
    except OSError as err:
        print("Could not reach the game at %s port %d: %s" % (HOST, PORT, err))
        return 1
    sock.settimeout(None)
    pending = b""
    try:
        while True:
            ready, _, _ = select.select([sock, fd], [], [])
            if sock in ready:
                data = sock.recv(65536)
                if not data:
                    print("\n[Disconnected]")
                    return 0
                text, pending = strip_telnet(pending + data, fd)
                # The game ends lines with \n\r
                sys.stdout.write(decoder.decode(text).replace("\n\r", "\n"))
                sys.stdout.flush()
            if fd in ready:
                line = os.read(fd, 4096)
                if not line:
                    return 0
                sock.sendall(line.replace(b"\n", b"\r\n"))
    except (KeyboardInterrupt, ConnectionError):
        print("\n[Disconnected]")
        return 0
    finally:
        if saved:
            termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        sock.close()


if __name__ == "__main__":
    sys.exit(main())

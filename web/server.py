#!/usr/bin/env python3
"""Serves the play page and connects each browser to the game.

The page talks to /play over a WebSocket. Everything the game sends is passed
on untouched, telnet codes included; the page understands them. What a player
types arrives as one text message per line.
"""
import asyncio
import ipaddress
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import WSCloseCode, WSMsgType, web

GAME_HOST = os.environ.get("GAME_HOST", "127.0.0.1")
GAME_PORT = int(os.environ.get("GAME_PORT", "2323"))
TELL_ADDRESS = os.environ.get("GAME_TELL_ADDRESS") == "1"
BEHIND_PROXY = os.environ.get("WEB_BEHIND_PROXY") == "1"
WEB_BIND = os.environ.get("WEB_BIND", "127.0.0.1")
WEB_PORT = int(os.environ.get("WEB_PORT_INSIDE", "8080"))

MAX_PLAYERS = 200
MAX_LINE = 300  # the game drops longer lines
STATIC = Path(__file__).resolve().parent / "static"

HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
    "img-src 'self'; connect-src 'self' ws: wss:; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",
}

players = set()


def address_of(request):
    """Where the player is, as an IPv4 address the game can store."""
    address = request.remote or ""
    if BEHIND_PROXY:  # the last entry is the one our own proxy added
        address = request.headers.get("X-Forwarded-For", address).split(",")[-1].strip()
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return None
    parsed = getattr(parsed, "ipv4_mapped", None) or parsed
    return str(parsed) if parsed.version == 4 else None


def clean(line):
    """One line of plain printable ASCII, which is all the game accepts."""
    return "".join(c for c in line if " " <= c <= "~")[:MAX_LINE].encode("ascii") + b"\r\n"


async def game_to_browser(reader, socket):
    while True:
        data = await reader.read(16384)
        if not data:
            return
        await socket.send_bytes(data)


async def browser_to_game(socket, writer):
    async for message in socket:
        if message.type != WSMsgType.TEXT:
            return
        writer.write(clean(message.data))
        await writer.drain()


async def play(request):
    # Other websites must not be able to play through a visitor's browser.
    origin = request.headers.get("Origin")
    if origin and urlsplit(origin).netloc != request.host:
        raise web.HTTPForbidden(text="Open the play page on this server instead.")

    socket = web.WebSocketResponse(heartbeat=30, max_msg_size=4096)
    await socket.prepare(request)

    if len(players) >= MAX_PLAYERS:
        await socket.close(code=WSCloseCode.TRY_AGAIN_LATER, message=b"full")
        return socket
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(GAME_HOST, GAME_PORT), timeout=10
        )
    except (OSError, asyncio.TimeoutError):
        await socket.close(code=WSCloseCode.TRY_AGAIN_LATER, message=b"down")
        return socket

    if TELL_ADDRESS:
        writer.write(("FROM %s\n" % (address_of(request) or "unknown")).encode())

    players.add(socket)
    tasks = [
        asyncio.ensure_future(game_to_browser(reader, socket)),
        asyncio.ensure_future(browser_to_game(socket, writer)),
    ]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        players.discard(socket)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        writer.close()
        await socket.close()
    return socket


async def page(request):
    return web.FileResponse(STATIC / "index.html")


async def healthy(request):
    return web.Response(text="ok")


async def add_headers(request, response):
    response.headers.update(HEADERS)


async def close_all(app):
    for socket in list(players):
        await socket.close(code=WSCloseCode.GOING_AWAY, message=b"restarting")


def main():
    app = web.Application()
    app.router.add_get("/", page)
    app.router.add_get("/play", play)
    app.router.add_get("/healthy", healthy)
    app.router.add_static("/static/", STATIC)
    app.on_response_prepare.append(add_headers)
    app.on_shutdown.append(close_all)
    print("Play page on port %d, game at %s:%d" % (WEB_PORT, GAME_HOST, GAME_PORT), flush=True)
    web.run_app(app, host=WEB_BIND, port=WEB_PORT, print=None, access_log=None)


if __name__ == "__main__":
    sys.exit(main())

"""Checks the play page from inside its container, where aiohttp is installed.

    docker compose exec -T web python3 - < tests/web.py
"""
import asyncio
import sys

import aiohttp

URL = "http://127.0.0.1:8080"


async def main():
    async with aiohttp.ClientSession() as session:
        async with session.get(URL) as answer:
            assert answer.status == 200 and "Forest's Edge" in await answer.text()
        for name in ("play.js", "play.css", "icon.svg", "map.svg"):
            async with session.get(URL + "/static/" + name) as answer:
                assert answer.status == 200, name

        try:
            await session.ws_connect(URL + "/play", headers={"Origin": "https://example.org"})
            sys.exit("FAILED: another website could connect")
        except aiohttp.WSServerHandshakeError as error:
            assert error.status == 403

        socket = await session.ws_connect(URL + "/play", headers={"Origin": URL})

        async def expect(text):
            seen = b""
            while text not in seen:
                message = await socket.receive(timeout=20)
                if message.type != aiohttp.WSMsgType.BINARY:
                    sys.exit("FAILED: expected %r, got %r" % (text, seen[-300:]))
                seen += message.data
            return seen

        assert b"FROM" not in await expect(b"Choice: ")
        await socket.send_str("1")
        await expect(b"Name: ")
        await socket.send_str("Webbly")
        # the password must be hidden while a character is created
        assert b"\xff\xfb\x01" in await expect(b"Password: ")
    print("ok: web page")


asyncio.run(main())

import asyncio
import aiohttp

SITES = {
    "GitHub": "https://github.com/torvalds",
    "Python": "https://www.python.org",
    "Fake": "https://github.com/this-user-does-not-exist-123456",
}

async def check(session, name, url):
    async with session.get(url) as r:
        print(name, r.status)

async def main():
    async with aiohttp.ClientSession() as session:
        tasks = [check(session, n, u) for n, u in SITES.items()]
        await asyncio.gather(*tasks)

asyncio.run(main())

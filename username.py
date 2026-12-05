import asyncio
import sys
import aiohttp

SITES = {
    "GitHub": "https://github.com/{}",
    "Reddit": "https://www.reddit.com/user/{}",
    "Medium": "https://medium.com/@{}",
    "Behance": "https://www.behance.net/{}",
    "Dev.to": "https://dev.to/{}",
}

HEADERS = {"User-Agent": "Mozilla/5.0"}

async def check(session, name, url):
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
            found = r.status == 200
            print(("FOUND   " if found else "missing ") + name, url)
    except Exception:
        print("error   " + name)

async def main(username):
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        tasks = [check(session, n, u.format(username)) for n, u in SITES.items()]
        await asyncio.gather(*tasks)

asyncio.run(main(sys.argv[1]))

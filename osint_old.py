import asyncio
import json
import random
import string
import sys
import aiohttp

HEADERS = {"User-Agent": "Mozilla/5.0"}

async def fetch(session, url):
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
            body = await r.text(errors="ignore")
            return r.status, len(body)
    except Exception as e:
        print("ERR", repr(e))
        return None, 0

async def check(session, name, template, username, results):
    fake = "zq" + "".join(random.choices(string.ascii_lowercase + string.digits, k=14))
    real_url = template.format(username)
    real, base = await asyncio.gather(
        fetch(session, real_url), fetch(session, template.format(fake))
    )
    if real[0] is None:
        state = "error"
    elif real[0] != 200:
        state = "missing"
    elif base[0] == 200 and abs(real[1] - base[1]) < 0.05 * max(base[1], 1):
        state = "missing"
    else:
        state = "FOUND"
    results.append({"site": name, "url": real_url, "state": state})
    print(state.ljust(8), name)

async def main(username):
    with open("sites.json") as f:
        sites = json.load(f)
    results = []
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        tasks = [check(session, n, u, username, results) for n, u in sites.items()]
        await asyncio.gather(*tasks)
    with open("results.json", "w") as f:
        json.dump({"username": username, "results": results}, f, indent=2)
    print("saved results.json")

asyncio.run(main(sys.argv[1]))

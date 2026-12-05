import asyncio, json, random, string, sys
import aiohttp

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT = 8
RETRIES = 2
MAX_CONCURRENT = 20

async def fetch(session, url):
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=TIMEOUT)) as r:
            body = await r.text(errors="ignore")
            return r.status, len(body)
    except Exception:
        return None, 0

async def fetch_retry(session, url):
    for i in range(RETRIES + 1):
        status, size = await fetch(session, url)
        if status is not None:
            return status, size
        await asyncio.sleep(0.5 * (i + 1))
    return None, 0

async def run_check(session, sem, name, template, username):
    async with sem:
        fake = "zq" + "".join(random.choices(string.ascii_lowercase + string.digits, k=14))
        url = template.format(username)
        real, base = await asyncio.gather(
            fetch_retry(session, url),
            fetch_retry(session, template.format(fake)))
        if real[0] is None:
            state = "ERROR"
        elif real[0] in (403, 429):
            state = "UNCERTAIN"
        elif real[0] != 200:
            state = "MISSING"
        elif base[0] == 200 and abs(real[1] - base[1]) < 0.05 * max(base[1], 1):
            state = "UNCERTAIN"
        else:
            state = "FOUND"
        print(state.ljust(10), name)
        return {"site": name, "url": url, "state": state}

async def main(username):
    with open("sites.json") as f:
        sites = json.load(f)
    sem = asyncio.Semaphore(MAX_CONCURRENT)
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        results = await asyncio.gather(
            *[run_check(session, sem, n, u, username) for n, u in sites.items()])
    with open("results.json", "w") as f:
        json.dump({"username": username, "results": results}, f, indent=2)
    print("saved results.json")

asyncio.run(main(sys.argv[1]))

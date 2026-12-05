import asyncio, hashlib, json, re, sys
import aiohttp
import dns.resolver

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT = 8
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

def check_syntax(email):
    return bool(EMAIL_RE.match(email))

def check_mx(domain):
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=8)
        return sorted(str(r.exchange).rstrip(".") for r in answers)
    except Exception:
        return []

async def check_gravatar(session, email):
    digest = hashlib.md5(email.strip().lower().encode()).hexdigest()
    url = "https://gravatar.com/" + digest + ".json"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=TIMEOUT)) as r:
            return r.status == 200, url
    except Exception:
        return None, url

async def main(email):
    result = {"email": email}
    if not check_syntax(email):
        print("صيغة الإيميل غير صحيحة")
        return
    result["syntax"] = "OK"
    domain = email.split("@")[1]
    result["mx"] = check_mx(domain)
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        gravatar, url = await check_gravatar(session, email)
    result["gravatar"] = gravatar
    result["gravatar_url"] = url
    print("syntax   ", "OK")
    print("mx       ", ", ".join(result["mx"]) if result["mx"] else "none")
    print("gravatar ", "FOUND" if gravatar else ("ERROR" if gravatar is None else "MISSING"))
    with open("email_results.json", "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print("saved email_results.json")

asyncio.run(main(sys.argv[1]))

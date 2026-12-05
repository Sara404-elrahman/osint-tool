import asyncio, hashlib, json, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
import aiohttp
import dns.resolver

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT = 8
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

def check_syntax(email):
    return bool(EMAIL_RE.fullmatch(email.strip()))

def check_mx(domain):
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=8)

        # Check for Null MX
        if len(answers) == 1 and answers[0].exchange == dns.name.root:
            return [], "NO_MAIL"

        servers = sorted(
            str(r.exchange).rstrip(".") for r in answers
        )

        return servers, "FOUND"

    except dns.resolver.NoAnswer:
        return [], "NO_MX"

    except Exception:
        return [], "ERROR"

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
        print("Invalid email format")
        return

    result["syntax"] = "OK"
    domain = email.split("@")[1]
    mx_servers, mx_status = check_mx(domain)

    result["mx"] = mx_servers
    result["mx_status"] = mx_status
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        gravatar, url = await check_gravatar(session, email)
    result["gravatar"] = gravatar
    result["gravatar_url"] = url
    print("syntax   ", "OK")
    print("mx       ", mx_status)
    print("mx servers:", ", ".join(mx_servers) if mx_servers else "none")
    print("gravatar ", "FOUND" if gravatar else ("ERROR" if gravatar is None else "MISSING"))
    with open("email_results.json", "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print("saved email_results.json")

asyncio.run(main(sys.argv[1]))

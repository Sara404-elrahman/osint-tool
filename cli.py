"""
cli.py - واجهة سطر الأوامر لأداة الـ OSINT
المسؤولة: منة بهجت (جزء الـ CLI)

بيشغّل أجزاء الفريق من مكان واحد ويحفظ النتيجة في ملف JSON:
  - osint.py        -> run_check  (فحص اسم المستخدم على المواقع)
  - sites.json      -> قائمة المواقع
  - email_check.py  -> check_syntax / check_mx / check_gravatar
  - phone_check.py  -> analyze

أمثلة:
    python cli.py ahmed123
    python cli.py ahmed123 --timeout 5 --retries 1 --workers 30 -o ahmed.json
    python cli.py --email test@gmail.com
    python cli.py --phone 01012345678
    python cli.py ahmed123 --email test@gmail.com --phone 01012345678 --only-found
    python cli.py ahmed123 --demo      # تجربة من غير نت
"""

import argparse
import ast
import asyncio
import contextlib
import io
import json
import os
import random
import re
import sys
import time
import types
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))

# الحالات اللي بيرجعها run_check في osint.py
FOUND, MISSING, UNCERTAIN, ERROR = "FOUND", "MISSING", "UNCERTAIN", "ERROR"
STATES = (FOUND, MISSING, UNCERTAIN, ERROR)

EXIT_OK, EXIT_INPUT_ERROR, EXIT_INTERRUPTED = 0, 1, 130
USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,50}$")

COLORS = {"green": "\033[92m", "red": "\033[91m", "yellow": "\033[93m",
          "cyan": "\033[96m", "bold": "\033[1m", "reset": "\033[0m"}
STATE_COLOR = {FOUND: "green", MISSING: "red", UNCERTAIN: "yellow", ERROR: "yellow"}
use_color = sys.stdout.isatty()


def color(text, name):
    return f"{COLORS[name]}{text}{COLORS['reset']}" if use_color else text


def info(msg, name="cyan"):
    print(color(msg, name))


# ------------------------------------------------------------------
# تحميل ملفات الفريق
# ------------------------------------------------------------------
def _is_asyncio_run(node):
    return (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and ast.unparse(node.value.func) == "asyncio.run")


def load_team_module(name):
    """
    يحمّل ملف من ملفات الفريق (زي osint.py) من غير ما يشغّله.
    osint.py و email_check.py فيهم asyncio.run(main(sys.argv[1])) في آخرهم،
    فالـ import العادي كان هيبدأ فحص لوحده. هنا بنشيل السطر ده بس
    وناخد الدوال، من غير ما نعدّل في ملف حد.
    """
    path = os.path.join(HERE, name + ".py")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    tree.body = [n for n in tree.body if not _is_asyncio_run(n)]
    module = types.ModuleType(name)
    module.__file__ = path
    try:
        exec(compile(tree, path, "exec"), module.__dict__)
    except ImportError as e:
        info(f"[!] {name}.py محتاج مكتبة مش متسطبة: {e.name} (pip install -r requirements.txt)", "red")
        return None
    return module


# ------------------------------------------------------------------
# قراءة الأوامر
# ------------------------------------------------------------------
def build_parser():
    p = argparse.ArgumentParser(
        prog="python cli.py",
        description="OSINT tool - يدور على اسم مستخدم في مواقع كتير ويفحص إيميل أو رقم تليفون",
    )
    p.add_argument("username", nargs="?", help="اسم المستخدم اللي هندور عليه")
    p.add_argument("--email", help="إيميل للفحص")
    p.add_argument("--phone", help="رقم تليفون للفحص (مصري افتراضيًا)")
    p.add_argument("--sites", default=os.path.join(HERE, "sites.json"),
                   help="ملف قائمة المواقع (افتراضي: sites.json)")
    p.add_argument("-o", "--output", default="results.json",
                   help="ملف النتيجة (افتراضي: results.json)")
    p.add_argument("--timeout", type=float, default=8, help="أقصى وقت لكل طلب بالثواني (افتراضي: 8)")
    p.add_argument("--retries", type=int, default=2, help="عدد مرات إعادة المحاولة (افتراضي: 2)")
    p.add_argument("--workers", type=int, default=20, help="عدد المواقع اللي تتفحص مع بعض (افتراضي: 20)")
    p.add_argument("--only-found", action="store_true", help="احفظ واطبع المواقع اللي الحساب موجود عليها بس")
    p.add_argument("--no-save", action="store_true", help="اطبع النتيجة من غير ما تحفظ ملف")
    p.add_argument("--no-color", action="store_true", help="اقفل الألوان")
    p.add_argument("--demo", action="store_true", help="فحص تجريبي بنتايج عشوائية من غير نت")
    return p


def validate_args(args):
    if not (args.username or args.email or args.phone):
        return "اكتبي اسم مستخدم أو --email أو --phone على الأقل"
    if args.username and not USERNAME_RE.match(args.username):
        return "اسم المستخدم لازم يكون حروف إنجليزي أو أرقام أو . _ - بس (لحد 50 حرف)"
    if args.timeout <= 0:
        return "الـ timeout لازم يكون أكبر من صفر"
    if args.retries < 0:
        return "الـ retries مينفعش تكون بالسالب"
    if args.workers < 1:
        return "الـ workers لازم تكون 1 على الأقل"
    return None


def load_sites(path):
    """
    يرجع {اسم الموقع: رابط فيه {}}.
    الشكل الأساسي في الريبو: {"GitHub": "https://github.com/{}"}
    وبيقبل كمان {"GitHub": {"url": "..."}} أو [{"name": ..., "url": ...}].
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        data = {s["name"]: s for s in data}
    if not isinstance(data, dict):
        raise ValueError("ملف المواقع لازم يكون قاموس أو قائمة")
    sites = {}
    for name, value in data.items():
        url = value.get("url") if isinstance(value, dict) else value
        if not isinstance(url, str) or "{}" not in url:
            raise ValueError(f"رابط الموقع {name} لازم يكون فيه {{}} مكان اسم المستخدم")
        sites[name] = url
    if not sites:
        raise ValueError("ملف المواقع فاضي")
    return sites


# ------------------------------------------------------------------
# فحص اسم المستخدم
# ------------------------------------------------------------------
async def demo_run_check(session, sem, name, template, username):
    """نفس شكل run_check بتاعة osint.py بس بنتيجة وهمية ثابتة لنفس الاسم."""
    async with sem:
        await asyncio.sleep(0.01)
        rnd = random.Random(f"{username}:{name}")
        state = rnd.choices(STATES, weights=[3, 6, 1, 0.5])[0]
        return {"site": name, "url": template.format(username), "state": state}


def show_progress(done, total):
    if not sys.stderr.isatty():
        return
    filled = int(30 * done / total)
    print(f"\r[{'█' * filled}{'-' * (30 - filled)}] {done}/{total}", end="", file=sys.stderr, flush=True)
    if done == total:
        print(file=sys.stderr)


async def scan_username(username, sites, workers, run_check, session_factory):
    sem = asyncio.Semaphore(workers)

    async def one(name, template):
        try:
            result = await run_check(session, sem, name, template, username)
        except Exception as e:  # موقع واحد بايظ مايوقفش الفحص كله
            result = {"site": name, "url": template.format(username), "state": ERROR, "error": str(e)}
        if result.get("state") not in STATES:
            result["state"] = UNCERTAIN
        return result

    async with session_factory() as session:
        tasks = [asyncio.ensure_future(one(n, t)) for n, t in sites.items()]
        # run_check بتطبع سطر لكل موقع؛ بنخبيه ونعرض شريط تقدم بداله
        with contextlib.redirect_stdout(io.StringIO()):
            for done, _ in enumerate(asyncio.as_completed(tasks), 1):
                await _
                show_progress(done, len(tasks))
    return [t.result() for t in tasks]  # بنفس ترتيب sites.json


class _NoSession:
    async def __aenter__(self):
        return None

    async def __aexit__(self, *exc):
        return False


# ------------------------------------------------------------------
# فحص الإيميل والتليفون
# ------------------------------------------------------------------
async def scan_email(mod, email):
    if not mod.check_syntax(email):
        return {"email": email, "syntax": "INVALID"}
    import aiohttp
    mx = await asyncio.to_thread(mod.check_mx, email.split("@")[1])
    async with aiohttp.ClientSession(headers=mod.HEADERS) as session:
        gravatar, url = await mod.check_gravatar(session, email)
    return {"email": email, "syntax": "OK", "mx": mx,
            "gravatar": gravatar, "gravatar_url": url}


def scan_phone(mod, phone):
    with contextlib.redirect_stdout(io.StringIO()):
        result = mod.analyze(phone)
    return result or {"input": phone, "valid": False, "error": "Invalid phone number"}


def demo_email(email):
    return {"email": email, "syntax": "OK", "mx": ["mx.demo.example"], "gravatar": False,
            "gravatar_url": "https://gravatar.com/demo.json"}


def demo_phone(phone):
    return {"input": phone, "valid": True, "country": "EG", "carrier": "Demo", "type": "MOBILE"}


# ------------------------------------------------------------------
# العرض والحفظ
# ------------------------------------------------------------------
def count_states(results):
    counts = {s: 0 for s in STATES}
    for r in results:
        counts[r["state"]] += 1
    return counts


def print_username_results(username, results, counts, only_found):
    info(f"\n=== نتايج البحث عن {username} ===", "bold")
    shown = [r for r in results if r["state"] == FOUND or (not only_found and r["state"] == UNCERTAIN)]
    if not shown:
        print("مفيش حسابات اتلقت.")
    for r in shown:
        print(color(f"[{r['state']:<9}]", STATE_COLOR[r["state"]]), f"{r['site']}: {r['url']}")
    print(" | ".join(color(f"{s}: {counts[s]}", STATE_COLOR[s]) for s in STATES))


def print_section(title, data):
    info(f"\n=== {title} ===", "bold")
    for key, value in data.items():
        if isinstance(value, list):
            value = ", ".join(map(str, value)) or "-"
        print(f"{key:<14} {value}")


def save_json(report, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


# ------------------------------------------------------------------
# التشغيل
# ------------------------------------------------------------------
async def run(args):
    report = {"checked_at": datetime.now().isoformat(timespec="seconds")}
    start = time.time()

    if args.username:
        sites = load_sites(args.sites)
        if args.demo:
            run_check, session_factory = demo_run_check, _NoSession
        else:
            core = load_team_module("osint")
            if core is None:
                info("[!] osint.py مش موجود أو مش شغال. جربي --demo", "red")
                return EXIT_INPUT_ERROR
            import aiohttp
            core.TIMEOUT, core.RETRIES = args.timeout, args.retries
            run_check = core.run_check
            session_factory = lambda: aiohttp.ClientSession(headers=core.HEADERS)

        mode = " (وضع تجريبي)" if args.demo else ""
        info(f"[i] بدور على '{args.username}' في {len(sites)} موقع{mode}...")
        results = await scan_username(args.username, sites, args.workers, run_check, session_factory)
        counts = count_states(results)
        print_username_results(args.username, results, counts, args.only_found)
        report.update({
            "username": args.username,
            "total_sites": len(sites),
            "summary": counts,
            "results": [r for r in results if r["state"] == FOUND] if args.only_found else results,
        })

    if args.email:
        mod = None if args.demo else load_team_module("email_check")
        if args.demo:
            report["email"] = demo_email(args.email)
        elif mod is None:
            report["email"] = {"email": args.email, "error": "email_check.py مش جاهز"}
        else:
            report["email"] = await scan_email(mod, args.email)
        print_section("الإيميل", report["email"])

    if args.phone:
        mod = None if args.demo else load_team_module("phone_check")
        if args.demo:
            report["phone"] = demo_phone(args.phone)
        elif mod is None:
            report["phone"] = {"input": args.phone, "error": "phone_check.py مش جاهز"}
        else:
            report["phone"] = scan_phone(mod, args.phone)
        print_section("رقم التليفون", report["phone"])

    report["duration_seconds"] = round(time.time() - start, 2)
    print(f"\nالوقت: {report['duration_seconds']} ثانية")

    if not args.no_save:
        save_json(report, args.output)
        info(f"[✓] اتحفظت النتيجة في {args.output}", "green")
    return EXIT_OK


def main(argv=None):
    global use_color
    args = build_parser().parse_args(argv)
    if args.no_color:
        use_color = False

    error = validate_args(args)
    if error:
        info(f"[!] {error}", "red")
        return EXIT_INPUT_ERROR

    try:
        return asyncio.run(run(args))
    except FileNotFoundError as e:
        info(f"[!] الملف مش موجود: {e.filename}", "red")
    except (json.JSONDecodeError, ValueError) as e:
        info(f"[!] ملف المواقع فيه مشكلة: {e}", "red")
    except KeyboardInterrupt:
        info("\n[!] الفحص اتوقف (Ctrl+C)", "yellow")
        return EXIT_INTERRUPTED
    return EXIT_INPUT_ERROR


if __name__ == "__main__":
    sys.exit(main())

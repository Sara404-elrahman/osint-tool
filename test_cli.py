"""
test_cli.py - اختبارات جزء الـ CLI (من غير نت)
التشغيل:  python -m pytest test_cli.py -v
"""

import json

import pytest

import cli

SITES = {
    "GitHub": "https://github.com/{}",
    "Reddit": "https://www.reddit.com/user/{}",
    "Twitch": "https://twitch.tv/{}",
    "Medium": "https://medium.com/@{}",
}


@pytest.fixture
def sites_file(tmp_path):
    path = tmp_path / "sites.json"
    path.write_text(json.dumps(SITES), encoding="utf-8")
    return str(path)


@pytest.fixture
def fake_core(monkeypatch):
    """
    بنحمّل osint.py الحقيقي ونبدّل fetch_retry بنسخة من غير نت:
    GitHub موجود، Medium بيرجع 429، Twitch بيرمي exception، الباقي 404.
    كده الاختبار بيمشي على منطق run_check الحقيقي بتاع الـ core.
    """
    core = cli.load_team_module("osint")

    async def fake_fetch_retry(session, url):
        if "twitch" in url:
            raise TimeoutError("boom")
        if "medium" in url:
            return 429, 0
        if "github.com/ahmed" in url:
            return 200, 5000
        return 404, 100

    core.fetch_retry = fake_fetch_retry
    monkeypatch.setattr(cli, "load_team_module", lambda name: core if name == "osint" else None)
    return core


def read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def test_team_modules_load_without_running():
    core = cli.load_team_module("osint")
    assert callable(core.run_check)
    email = cli.load_team_module("email_check")
    assert email.check_syntax("a@b.com") and not email.check_syntax("bad")
    phone = cli.load_team_module("phone_check")
    assert callable(phone.analyze)


def test_username_scan_uses_real_core(sites_file, fake_core, tmp_path):
    out = str(tmp_path / "r.json")
    assert cli.main(["ahmed", "--sites", sites_file, "-o", out,
                     "--timeout", "3", "--retries", "0"]) == cli.EXIT_OK
    report = read(out)
    states = {r["site"]: r["state"] for r in report["results"]}
    assert states == {"GitHub": "FOUND", "Reddit": "MISSING", "Twitch": "ERROR", "Medium": "UNCERTAIN"}
    assert [r["site"] for r in report["results"]] == list(SITES)  # نفس ترتيب الملف
    assert fake_core.TIMEOUT == 3 and fake_core.RETRIES == 0


def test_only_found(sites_file, fake_core, tmp_path):
    out = str(tmp_path / "r.json")
    cli.main(["ahmed", "--sites", sites_file, "-o", out, "--only-found"])
    report = read(out)
    assert [r["site"] for r in report["results"]] == ["GitHub"]
    assert report["summary"]["MISSING"] == 1


def test_output_matches_app_py_format(sites_file, tmp_path):
    """app.py بيقرا data["results"] وفي كل واحدة site / state / url."""
    out = str(tmp_path / "r.json")
    cli.main(["ahmed", "--sites", sites_file, "-o", out, "--demo"])
    for r in read(out)["results"]:
        assert {"site", "state", "url"} <= r.keys()


def test_phone_with_real_module(tmp_path):
    out = str(tmp_path / "r.json")
    cli.main(["--phone", "01012345678", "-o", out])
    phone = read(out)["phone"]
    assert phone["country"] == "EG" and phone["e164"] == "+201012345678"


def test_invalid_phone(tmp_path):
    out = str(tmp_path / "r.json")
    cli.main(["--phone", "abc", "-o", out])
    assert read(out)["phone"]["valid"] is False


def test_invalid_email_syntax(tmp_path):
    out = str(tmp_path / "r.json")
    cli.main(["--email", "not-an-email", "-o", out])
    assert read(out)["email"]["syntax"] == "INVALID"


def test_demo_everything(sites_file, tmp_path):
    out = str(tmp_path / "r.json")
    code = cli.main(["ahmed", "--email", "a@b.com", "--phone", "0101",
                     "--sites", sites_file, "-o", out, "--demo"])
    report = read(out)
    assert code == cli.EXIT_OK
    assert len(report["results"]) == 4 and "email" in report and "phone" in report


def test_no_save(sites_file, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cli.main(["ahmed", "--sites", sites_file, "--demo", "--no-save"])
    assert not (tmp_path / "results.json").exists()


@pytest.mark.parametrize("argv", [
    [],
    ["bad name!"],
    ["ahmed", "--timeout", "0"],
    ["ahmed", "--workers", "0"],
    ["ahmed", "--retries", "-1"],
    ["ahmed", "--sites", "missing.json"],
])
def test_bad_input(argv):
    assert cli.main(argv) == cli.EXIT_INPUT_ERROR


@pytest.mark.parametrize("data", [
    {"GitHub": "https://github.com/{}"},
    {"GitHub": {"url": "https://github.com/{}"}},
    [{"name": "GitHub", "url": "https://github.com/{}"}],
])
def test_sites_formats(tmp_path, data):
    path = tmp_path / "s.json"
    path.write_text(json.dumps(data))
    assert cli.load_sites(str(path)) == {"GitHub": "https://github.com/{}"}


def test_site_without_placeholder(tmp_path):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"X": "https://x.com/"}))
    assert cli.main(["ahmed", "--sites", str(path)]) == cli.EXIT_INPUT_ERROR

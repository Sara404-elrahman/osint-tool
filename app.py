import json, subprocess, sys
from pathlib import Path
from flask import Flask, request, render_template_string

app = Flask(__name__)

PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>OSINT Tool</title>
<style>
body{font-family:sans-serif;background:#0f1115;color:#e8e8e8;padding:40px;text-align:center}
h1{font-size:26px}
input,select,button{font-size:17px;padding:10px;margin:6px;border-radius:8px;border:1px solid #3a3f4b;background:#1b1f27;color:#eee}
button{background:#2dd4a7;color:#04120b;font-weight:bold;cursor:pointer}
.err{color:#ff7b7b}
</style></head>
<body>
<h1>OSINT Tool</h1>
<form method="post">
<select name="kind">
<option value="username">Username</option>
<option value="email">Email</option>
<option value="phone">Phone</option>
</select>
<input name="value" placeholder="Enter a value" size="30">
<button type="submit">Scan</button>
</form>
{% if error %}<p class="err">{{ error }}</p>{% endif %}
</body></html>"""

RESULT = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Result</title>
<style>
body{font-family:sans-serif;background:#0f1115;color:#e8e8e8;padding:30px}
table{border-collapse:collapse;width:100%;margin-top:14px}
th,td{border:1px solid #333;padding:8px;text-align:left;font-size:15px}
th{background:#1b1f27}
a{color:#6cc7ff}
</style></head>
<body>
<h2>Result</h2>
<p>{{ label }}: {{ value }}</p>
{% if kind == "username" %}
<table>
<tr><th>Site</th><th>Status</th><th>URL</th></tr>
{% for r in data["results"] %}
<tr><td>{{ r["site"] }}</td><td>{{ r["state"] }}</td><td><a href="{{ r["url"] }}">{{ r["url"] }}</a></td></tr>
{% endfor %}
</table>
{% else %}
<table>
{% for k, v in data.items() %}
<tr><th>{{ k }}</th><td>{{ v }}</td></tr>
{% endfor %}
</table>
{% endif %}
<p><a href="/">Scan again</a></p>
</body></html>"""

SCRIPTS = {
    "username": ("osint.py", "results.json", "Username"),
    "email": ("email_check.py", "email_results.json", "Email"),
    "phone": ("phone_check.py", "phone_results.json", "Phone"),
}

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return render_template_string(PAGE)
    kind = request.form.get("kind", "username")
    value = (request.form.get("value") or "").strip()
    if not value:
        return render_template_string(PAGE, error="Please enter a value first")
    script, outfile, label = SCRIPTS.get(kind, SCRIPTS["username"])

    output_path = Path(outfile)

    # Remove old results before starting a new scan
    if output_path.exists():
        output_path.unlink()

    proc = subprocess.run(
        [sys.executable, script, value],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180
    )
    try:
        with open(outfile, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        msg = (proc.stderr or proc.stdout or "").strip()[-300:]
        return render_template_string(PAGE, error="Scan failed: " + msg)
    return render_template_string(RESULT, kind=kind, label=label, value=value, data=data)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)

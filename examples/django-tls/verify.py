"""Run after docker compose up --build --wait. No external Python packages."""
import http.client
import http.cookiejar
import secrets
import ssl
import subprocess
import urllib.parse
import urllib.request


def check(ok, label):
    if not ok:
        raise SystemExit("FAILED: " + label)
    print("OK:", label)


connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=10)
connection.request("GET", "/?probe=1")
response = connection.getresponse()
check(response.status == 308 and response.getheader("Location") ==
      "https://localhost:8443/?probe=1", "redirect preserves query")
connection.close()

origin = "https://localhost:8443"
context = ssl.create_default_context(cafile="tls/localhost.crt")
cookies = http.cookiejar.CookieJar()
browser = urllib.request.build_opener(
    urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context),
    urllib.request.HTTPCookieProcessor(cookies))
probe = urllib.request.Request(origin + "/", headers={"X-Forwarded-Proto": "http"})
with browser.open(probe, timeout=10) as page:
    check(b"<strong>https</strong>" in page.read(), "trusted localhost TLS and forwarded scheme")
token = next(cookie.value for cookie in cookies if cookie.name == "csrftoken")
note = "probe-" + secrets.token_hex(6)
body = urllib.parse.urlencode({"text": note, "csrfmiddlewaretoken": token}).encode()
post = urllib.request.Request(origin + "/", data=body, headers={"Origin": origin})
with browser.open(post, timeout=10) as page:
    check(note.encode() in page.read(), "Django saved and displayed " + note)
row = subprocess.check_output([
    "docker", "compose", "exec", "-T", "db", "psql", "-U", "notes", "-d", "notes",
    "-Atc", f"SELECT text FROM notes_note WHERE text = '{note}'"
], text=True)
check(row.strip() == note, "PostgreSQL contains " + note)

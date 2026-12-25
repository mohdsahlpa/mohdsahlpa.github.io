"""Run in the directory containing compose.yaml."""
import secrets
import subprocess
from pathlib import Path

env = Path(".env")
if not env.exists():
    env.write_text(f"DB_PASSWORD={secrets.token_hex(32)}\nSECRET_KEY={secrets.token_hex(48)}\n")
    env.chmod(0o600)

Path("tls").mkdir(exist_ok=True)
subprocess.run([
    "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
    "-days", "30", "-subj", "/CN=localhost",
    "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
    "-keyout", "tls/localhost.key", "-out", "tls/localhost.crt",
], check=True)
Path("tls/localhost.key").chmod(0o600)
print("Generated a 30-day localhost certificate. Existing .env values were preserved.")

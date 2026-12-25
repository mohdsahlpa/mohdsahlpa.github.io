"""Linux only. Run from the directory containing compose.yaml."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from http.client import HTTPConnection, HTTPException

STATE = Path(".releases.json")
COMPOSE = ["docker", "compose", "-f", "compose.yaml", "-f", "compose.release.yaml"]


def activate(image):
    print("Starting", image, flush=True)
    env = dict(os.environ, WEB_IMAGE=image)
    subprocess.run([*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "120", "db"],
                   check=True, env=env)
    subprocess.run([*COMPOSE, "up", "-d", "--no-build", "--wait", "--no-deps",
                    "--wait-timeout", "120", "--force-recreate", "web"],
                   check=True, env=env)
    # Recreate the proxy so it resolves the new web container address.
    subprocess.run([*COMPOSE, "up", "-d", "--no-deps", "--force-recreate",
                    "--wait", "nginx"], check=True, env=env)
    for attempt in range(30):
        conn = HTTPConnection("127.0.0.1", 8080, timeout=2)
        try:
            conn.request("GET", "/")
            if conn.getresponse().status == 308:
                break
        except (OSError, HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(1)
    subprocess.run([sys.executable, "verify.py"], check=True, timeout=60)


def release(target):
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    current = state.get("current")
    if target == "rollback":
        target = state.get("previous")
        if not target:
            raise SystemExit("No previous successful release")
    if not re.fullmatch(r"notes:[a-z0-9.-]+", target):
        raise SystemExit("Expected notes:<release> or rollback")
    for image in dict.fromkeys([target, current]):
        if image:
            subprocess.run(["docker", "image", "inspect", image],
                           stdout=subprocess.DEVNULL, check=True)
    try:
        activate(target)
        if current != target:
            tmp = STATE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"current": target, "previous": current}))
            tmp.replace(STATE)
    except (subprocess.SubprocessError, OSError) as error:
        if not current or target == current:
            raise
        print("Failed candidate, restoring", current, flush=True)
        activate(current)
        print("Restored and verified", current, flush=True)
        raise SystemExit(2) from error
    print("Verified", target, flush=True)


if __name__ == "__main__":
    import fcntl

    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 release.py notes:<release> | rollback")
    with open(".release.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        release(sys.argv[1])

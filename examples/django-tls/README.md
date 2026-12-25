# Local notes

Use Docker Compose v2 with Linux containers, Python 3.10+ and OpenSSL 3.x on PATH.
Run from this directory. Substitute python3 for python where needed.

```sh
python setup_lab.py
docker compose config --quiet
docker compose up --build --wait
python verify.py
```

Open https://localhost:8443/ or use the verifier, which trusts only the generated
certificate for its HTTPS request. Each run writes a short probe note.
The self-signed certificate expires in 30 days. Regenerate with setup_lab.py
and restart nginx. Keep .env and tls/ private. Use only on localhost.

Run docker compose down to remove containers while keeping notes.
Do not discard .env while retaining the database volume.

Walkthrough: https://mohdsahlpa.github.io/posts/django-postgres-nginx/

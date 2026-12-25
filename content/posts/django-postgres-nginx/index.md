---
title: "django, postgres and nginx with docker compose. did my note survive?"
date: 2025-11-16
author: mohdsahlpa
summary: "Save one line over HTTPS, find it in PostgreSQL, then take all three containers down. Here's how to put the stack together and check what survived."
series: ["devops from scratch"]
tags: ["django", "postgresql", "nginx", "docker", "tls"]
---

The first thing I want you to do once this app is running is type something stupid into it. Something you'll recognise later. I'm going with `where did i keep my charger`.

Then we're going to remove all three containers.

I picked a notes app for this because I can check the whole setup with one line of text. Did the form submission make it past Nginx? Did Django actually write anything to Postgres? And if I bring everything back up, do I still need to look for my charger?

[Download the app, Compose file and checks](django-tls.zip)

This is a local lab. It has no accounts. Anyone who can reach the page can read and add notes. Keep it on your machine and use throwaway text.

## what goes where

```text
browser
   |  https://localhost:8443
   v
nginx :443     <-- :80 redirects here
   |  HTTP
   v
web :8000      Gunicorn running Django
   |  SQL
   v
db :5432       PostgreSQL
   |
   +-- pgdata (Docker volume)
```

Only Nginx has ports published on the host. I used 8080 and 8443 on the loopback interface so you can do this even if something else has claimed 80 and 443. TLS ends at Nginx. The connection from there to Gunicorn is plain HTTP inside the Compose network.

## getting it running

You'll need Docker with a running Linux container engine and a recent Compose v2 with `up --wait`, Python 3.10 or newer and OpenSSL 3.x. Docker Desktop in Linux container mode works for the Docker part on Windows. Use PowerShell or a terminal on Linux or macOS. Substitute `python3` for `python` if that's how it's installed.

```sh
docker version
docker compose version
python --version
openssl version
```

Check that `docker version` prints a **Server** section too. The client can be installed while the engine is off.

Extract the zip and open a terminal in the `django-tls` folder, next to `compose.yaml`. If you've cloned the blog repo, that's `examples/django-tls`. Use one copy throughout so you keep the same credentials and volume.

```sh
python setup_lab.py
docker compose config --quiet
docker compose up --build --wait
docker compose ps
```

The first script writes two random values to `.env`, one for Django's secret key and one for the database password. It also asks OpenSSL for a self-signed certificate valid for 30 days, with `localhost` and `127.0.0.1` in the subject alternative names. Keep the private key and `.env` to yourself.

Compose checks the configuration, builds the web image and starts the services. Look for healthy **db** and **web** containers and a running **nginx** container. Here's a quick check before opening a browser.

```sh
curl -I http://localhost:8080/
curl --cacert tls/localhost.crt https://localhost:8443/
```

Use `curl.exe` in Windows PowerShell. The first request should give you a **308** pointing at `https://localhost:8443/`. The second should give you the HTML for Local notes. That `--cacert` tells curl exactly which certificate to trust for this request.

Your browser doesn't know about that file. Expect a warning at [https://localhost:8443/](https://localhost:8443/). You can do the entire exercise with the Python check below if you'd rather leave the browser alone.

## go on, write something

Open the page, check that it says **Django sees https**, type your note and hit Save. Or run this from the same folder.

```sh
python verify.py
```

Each run saves a new note starting with `probe-`. The script checks the redirect, verifies the certificate and deliberately sends a bogus `X-Forwarded-Proto: http` header over HTTPS. Django should still see HTTPS. It then gets a CSRF cookie, submits the form and queries Postgres for the exact note it just sent.

You can check the rows yourself too.

```sh
docker compose exec db psql -U notes -d notes -c "SELECT id, text FROM notes_note ORDER BY id DESC LIMIT 5;"
```

Pick one row and remember its ID and text. Now for the part I actually wanted to try.

```sh
docker compose down
docker compose up --wait
docker compose exec db psql -U notes -d notes -c "SELECT id, text FROM notes_note ORDER BY id DESC LIMIT 5;"
```

Look for the **same row** before running the verifier again. If you just run the script twice, you can end up proving that a brand new empty database accepts writes. Twice.

The bit of `compose.yaml` responsible for keeping your note around is under `db`.

```yaml
volumes:
  - pgdata:/var/lib/postgresql/data
```

That's the data directory for the Postgres 16 image used here. Compose removes the container on `down` and reuses the named volume on the next `up`. If the disk holding that volume dies, so does the note. I've already done the [keeping everything on one drive experiment]({{< relref "/posts/headless-homelab" >}}).

## why does django care about the port?

Here's the part of `default.conf` I'd pay attention to if the page loads fine but saving a note gives you a 403.

```nginx
location / {
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://web:8000;
}
```

The browser submitted the form from `https://localhost:8443`. Gunicorn got an HTTP request on port 8000. If Django tries to compare those two origins without knowing what happened in between, the CSRF check can fail.

`$http_host` keeps the browser's port. Nginx replaces the incoming scheme header with its own value. In `web/settings.py` I tell Django which header to look at.

```python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
```

That's also why I haven't published port 8000. I want the proxy setting that header. If you change who can connect directly to the app, revisit [Django's warning about trusting proxy headers](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header).

## where's the rest of the django project?

I left out the admin, login and even `manage.py`. The Dockerfile sets `DJANGO_SETTINGS_MODULE=settings`, so I can use `python -m django` directly. There's one model in `web/notes/models.py`.

```python
class Note(models.Model):
    text = models.CharField(max_length=120)
```

The migration ships with the app. On startup Compose waits for Postgres to accept connections, then the web container runs the migration before starting Gunicorn. The web health check loads the page, which reads the latest 20 notes. Nginx waits for that check to pass. You can see which migrations Django applied with:

```sh
docker compose exec web python -m django showmigrations notes
```

Look for `[X] 0001_initial`. The form handler is in `web/app.py`. It trims the input, rejects empty notes and anything over 120 characters, saves the row and redirects to the list. Refreshing the page after that just fetches the list again.

## if it doesn't work

```sh
docker compose ps -a
docker compose logs --tail 50 db web nginx
```

- **Can't connect to Docker.** Start the engine before debugging Django.
- **Database connection refused.** Inside the web container, `localhost` is the web container itself. Check that the database host is `db`. [Compose resolves service names](https://docs.docker.com/compose/how-tos/networking/) for you.
- **Password authentication failed.** Did you delete `.env` and keep the volume? Restore the original password. Generating a new file doesn't change the password inside an existing database.
- **502 from Nginx.** Check the web logs and migration first. If you recreated just the web container, restart Nginx so it resolves `web` again.
- **Certificate expired.** Run `python setup_lab.py` again, then `docker compose restart nginx`. The script replaces the certificate and key but keeps your existing `.env`.

When you're done, run `docker compose down`. Leave off `-v` unless you intend to delete the database volume and every note in it.

If you're changing the startup sequence, the [Compose health check example](https://docs.docker.com/compose/how-tos/startup-order/) is worth a read. For the header settings, here's the [Nginx proxy reference](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header).

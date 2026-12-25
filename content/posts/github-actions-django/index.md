---
title: "i broke one line of html to test my github actions rollback"
date: 2026-02-08
author: mohdsahlpa
series: ["devops from scratch"]
tags: ["github actions", "django", "docker", "ci/cd"]
summary: "The container is healthy. The page returns 200. I still want the old version back. Here's how to try that with the Django notes app."
---

Remember the [notes app]({{< relref "/posts/django-postgres-nginx" >}})? The one with a whole Postgres container to remind me to look for my charger.

There's a line on the page that tells me whether Django thinks I'm using HTTPS.

```html
<p>Django sees <strong>{{ scheme }}</strong></p>
```

Swap `strong` for `span` and the text loses a bit of weight. That's about it. Gunicorn is happy, Nginx returns a 200 and Docker still calls the container healthy.

My little Python script, on the other hand, is looking for the exact string `<strong>https</strong>`. I've accidentally written a test for bold text. Might as well get some use out of it.

[Download the app and the GitHub Actions workflow](notes-actions.zip)

## try it without a server first

You'll need a GitHub repo with Actions enabled, Git and a few Linux runner minutes. Start with an empty repo if you're following along. The zip includes the app from the last post, so you don't have to go digging through that one first.

Extract it and open a terminal in the directory containing both `.github` and `examples`. Check for the hidden folder if you're copying files around. The workflow has to live at the root of the repo.

```text
.github/workflows/notes.yml
examples/django-tls/
    compose.yaml           the original three services
    compose.release.yaml   which web image to run
    web/notes/tests.py     Django tests
    release.py             switch images and keep track of the last two
    test_release.py        test that bookkeeping without Docker
    verify.py              submit a note over HTTPS and look it up in Postgres
```

For a fresh repo, replace the URL below with yours. If you already have a clone, copy those two folders into it and skip the init and remote commands.

```sh
git init -b main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPO.git
git add .github/workflows/notes.yml examples/django-tls
git commit -m "run the notes app in github actions"
git push -u origin main
```

Open **Actions → Notes CI/CD**. You should see a run for that commit. To repeat it, use **Run workflow → check**. Leave the deployment settings alone for now. The whole rollback exercise runs on GitHub's disposable Ubuntu machine.

## what i'd look for in the logs

Open the **check** job. Here's what should happen, in order.

1. **Prepare disposable database and certificate.** Run the release bookkeeping tests, generate temporary credentials and a localhost certificate, then start Postgres.
2. **Build once.** Build the web image from `web/Dockerfile`. Its tag contains the commit SHA, run ID and attempt number. Even a rerun gets its own tag.
3. **Check migrations and run Django tests.** Ask Django whether I changed a model and forgot the migration. Test saving and escaping a note, rejecting bad input and submitting the HTTPS form with and without a CSRF token. Django creates its test database in Postgres here.
4. **Deploy locally and verify HTTPS and SQL.** Start the image behind Nginx. Follow a note through the form into the actual app database. The verifier prints the same random note in the Django and PostgreSQL checks.
5. **Rehearse automatic recovery.** Build a throwaway copy of the image with the HTML change. Try to deploy it, restore the original and run the checks again.

A pull request stops at the runner. A push to `main` or `master` also saves the tested web image as a [workflow artifact](https://docs.github.com/en/actions/tutorials/store-and-share-data) for three days. There's no registry account to set up. The release job can load that exact image on a second machine without running pip again.

## how do i know it rolled back?

Look inside **Rehearse automatic recovery**. These are the lines to look for, with the long image tag shortened here.

```text
Starting notes:broken
FAILED: trusted localhost TLS and forwarded scheme
Failed candidate, restoring notes:...
Restored and verified notes:...
```

That failure message covers several things. In this drill TLS still works. It's the HTML assertion that fails. For an app where I cared about the scheme independently of the markup, I'd check it through a separate endpoint.

I want to know the difference between "the bad version failed and the old one works" and "something crashed halfway through my shell script". So `release.py` exits with **2** after a successful recovery. The drill expects that exact code, inspects the running web container's image tag and submits one more note. If the bad version passes, the drill fails too.

On a real deployment that same exit code makes the release job red. I still want to know my change didn't ship.

## putting it on a machine i can keep

Skip this section if you're just trying the pipeline. The GitHub runner gets wiped at the end of the job. GitHub Pages serves this blog and can't run the Django containers.

For a persistent copy, use a dedicated **x86-64 Linux lab host** reachable over SSH from the runner, with Docker, recent Compose v2, Python 3.11+ and OpenSSL 3. Use a dedicated account with Docker access. Treat that account like root and only let trusted code deploy to it.

Copy the contents of `examples/django-tls` into `~/django-tls` on that host. Start with a fresh directory, separate from your earlier local demo. Run these on the host as the deployment user.

```sh
cd ~/django-tls
python3 setup_lab.py
docker compose config --quiet
docker compose version
docker info
```

Keep the generated `.env` and `tls/` there. This pipeline ships **only the Django image**. The Compose files, verifier, release script and Nginx config stay on the host. If you edit those files later, review and sync them separately before deploying an image that depends on them.

In the GitHub repo, create an [environment](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) named `notes-lab`. Restrict it to the default branch and enable reviewer approval if available. Add these **environment secrets**.

| Name | Value |
| --- | --- |
| `NOTES_DESTINATION` | SSH account and hostname, e.g. `deploy@lab.example.org` |
| `NOTES_SSH_KEY` | Dedicated private key for the runner, with its public key authorised on the host |
| `NOTES_KNOWN_HOSTS` | The host's verified OpenSSH known_hosts entry for that exact hostname |

Use the server console or your provider's verified fingerprint to check the host key. Don't paste an unverified key into the workflow just to get SSH to connect.

Finally, under **Settings → Secrets and variables → Actions → Variables**, add the **repository variable** `NOTES_DEPLOY` with value `true`. This enables deployments on matching default-branch pushes as well as the manual buttons. Leave it unset to keep running CI alone.

Select the default branch under **Actions → Notes CI/CD → Run workflow → deploy**. Once it passes, open an SSH tunnel from your own computer.

```sh
ssh -N -L 8443:127.0.0.1:8443 deploy@lab.example.org
```

Leave that terminal open. Visit [https://localhost:8443/](https://localhost:8443/) with the original local demo stopped. Expect the self-signed certificate warning. You can also run `python3 verify.py` in the host directory. Each check leaves a little probe note behind.

## now roll back a perfectly good release

Save a note you'll recognise. Change the heading in `web/notes/templates/notes.html` from `Local notes` to `Where's my charger?`. Commit and push the change to your default branch. Wait for the second deployment, then refresh the page.

On the host, you can see both tags and the image that's actually running.

```sh
cd ~/django-tls
cat .releases.json
docker compose images web
```

Pick **Run workflow → rollback** on the default branch. This skips the build and switches to the previous successful image already on the host. If GitHub is unavailable you can run `python3 release.py rollback` directly in that directory.

Refresh again. You should see the original heading and the note you wrote before changing it. Check the tags again. The previous and current entries should have swapped places.

A couple of things I'd want to know before pressing that button:

- The first deployment has nothing to fall back to. Keep both recorded images on disk. Pruning the old image removes your way back.
- The app runs migrations on startup. Switching images won't bring back a dropped column. Keep schema changes compatible with both versions and take a database backup before making destructive changes.
- There's a short interruption while the web container and proxy restart. If recovery itself fails, check `docker compose logs --tail 60 web nginx db` on the host.
- The local certificate lasts 30 days. Run `python3 setup_lab.py` and `docker compose restart nginx` to renew it. Keep the original `.env`.

The heading can go back to what it was yesterday. I'd be quite annoyed if my notes did too.

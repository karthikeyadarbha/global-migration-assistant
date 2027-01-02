# Putting the site on a public server

How the public beta was set up on 1 January 2027, written so it can be done again on a new server.

- **What runs:** one server with Caddy (https), the app and PostgreSQL in Docker (`compose.server.yaml`).
- **The model:** Granite, at OpenRouter. The server is too small to run it.
- **Cost:** about US$7.20 a month for the server with weekly backups, before tax, plus OpenRouter use. The name is free.

Commands are marked **Mac** or **server**. On the Mac, run them in the project folder. Replace `<ip>` with the server's address and `<name>` with your DuckDNS name.

## Contents

1. [Make an SSH key](#1-make-an-ssh-key)
2. [Create the server](#2-create-the-server)
3. [Get a name](#3-get-a-name)
4. [Set up the server](#4-set-up-the-server)
5. [Copy the data](#5-copy-the-data)
6. [Start the site](#6-start-the-site)
7. [Connect the model](#7-connect-the-model)
8. [Check before sharing](#8-check-before-sharing)
9. [Day to day](#day-to-day)
10. [If something goes wrong](#if-something-goes-wrong)

## 1. Make an SSH key

**Mac.** Skip this if `~/.ssh/id_ed25519.pub` exists.

```sh
ssh-keygen -t ed25519
cat ~/.ssh/id_ed25519.pub
```

At "Enter file in which to save the key", **press Enter**. A name typed there saves the key in the current folder, which here is a public repository. Set a passphrase.

The line that `cat` prints is the public key, safe to paste into DigitalOcean. Never share the file without `.pub`.

## 2. Create the server

At [DigitalOcean](https://www.digitalocean.com):

1. Create an account and set a billing alert at US$10.
2. Create a droplet: Ubuntu LTS, Bangalore, Basic 1 GB, your SSH key, weekly backups on.
3. Under **Networking → Firewalls**, allow inbound ports 22, 80 and 443 only, and apply it to the droplet.
4. Note the droplet's public IPv4 address.

**Mac**, to check you can get in (`yes` the first time; `exit` to leave):

```sh
ssh root@<ip>
```

**Server**, to install waiting updates:

```sh
apt-get update && apt-get dist-upgrade -y && reboot
```

## 3. Get a name

At [duckdns.org](https://www.duckdns.org), sign in, find **domains**, type the name alone (no `.duckdns.org`) and click **add domain**. Put `<ip>` in its **current ip** box and click **update ip**.

**Mac.** This should print `<ip>`. https cannot work until it does:

```sh
dig +short <name>.duckdns.org
```

A domain of your own works the same way: add an `A` record pointing to `<ip>` and use that name below.

## 4. Set up the server

**Server:**

```sh
git clone https://github.com/karthikeyadarbha/global-migration-assistant.git
cd global-migration-assistant
sh deploy/setup.sh <name>.duckdns.org
echo "alias dc='docker compose -f compose.server.yaml'" >> ~/.bashrc
source ~/.bashrc
nano .env
```

The script installs Docker, adds swap, allows SSH by key only, turns on the firewall and automatic security updates, writes `.env` with new passwords and schedules the nightly backup. It is safe to run again.

In `.env`, fill in `OPERATOR_NAME` and `CONTACT_EMAIL`. Both **appear publicly** on the privacy page. Save with Ctrl+O, Enter, then Ctrl+X. Leave the passwords as they are.

`dc` is short for `docker compose -f compose.server.yaml` and works only inside the project folder. Every time you sign in:

```sh
cd ~/global-migration-assistant
```

## 5. Copy the data

Once, into an empty server database. Access keys and logged questions stay behind.

**Mac:**

```sh
docker desktop start
docker compose up -d postgres
sleep 15
docker compose exec -T postgres pg_dump -U postgres -Fc \
  --exclude-table-data=access_key --exclude-table-data=question_log \
  --exclude-table-data=answer_report gma > ~/gma.dump
scp ~/gma.dump root@<ip>:global-migration-assistant/ && rm ~/gma.dump
```

**Server:**

```sh
dc up -d postgres
sleep 20
dc exec -T postgres pg_restore -U postgres -d gma --exit-on-error < gma.dump && rm gma.dump
```

**From now on the server is the master.** Review and load only there.

## 6. Start the site

**Server:**

```sh
dc build app
dc run --rm admin alembic upgrade head
dc up -d
sleep 30
dc ps
```

Open `https://<name>.duckdns.org`. Questions are not answered until the next step.

## 7. Connect the model

Once this is set, visitors' questions leave the server. The privacy notice and question page say so by themselves.

1. At [OpenRouter](https://openrouter.ai), add a little credit. Leave prompt logging and "use of inputs/outputs" **off**: the privacy notice relies on it. Create a key with a spending limit.
2. **Server.** Remove old model lines, then run the `read` line **on its own** and paste the key when asked. It is not shown:

   ```sh
   sed -i '/^MODEL_\|^GUARD_URL/d' .env
   ```

   ```sh
   read -rsp 'Paste the key, then press Enter: ' KEY; echo
   ```

3. **Server.** Save the settings, restart and test:

   ```sh
   printf 'MODEL_URL=https://openrouter.ai/api\nMODEL_NAME=ibm-granite/granite-4.2-8b\nMODEL_API_KEY=%s\nGUARD_URL=\n' "$KEY" >> .env; unset KEY
   dc up -d
   dc exec app python -m app.gateway "Say hello"
   ```

A short greeting and a time mean it works.

The key lives only in the server's `.env`. Never commit it or paste it into a chat.

### Past exchange rates

Load once on each database, so that "how has the pound moved against the rupee?" can be answered. It is safe to run again.

```sh
dc exec app python -m app.data.rates --history     # server
```

## 8. Check before sharing

- **Safety checks against the hosted model. Mac.** It asks for the key and does not save it:

  ```sh
  sh scripts/test-hosted-safety.sh
  ```

  Compare with "Safety check results" in `docs/beta-go-live.md`. Run it again whenever the model or its wording changes.
- **Test questions against the hosted model. Mac.** It uses the Mac's database and asks for the key:

  ```sh
  sh scripts/test-hosted-eval.sh
  ```

  The report is `reports/eval_hosted.md`. It lists each question that did not behave as expected.
- Open `/privacy`: it should name OpenRouter, you and your contact address.
- On a phone using mobile data, tap **Try the beta** and ask a money question and a safety question.
- Restore a backup once (below).
- Read `docs/beta-go-live.md` for what is still unverified.

## Day to day

All on the **server**, in the project folder, unless marked.

### Update after a change

Push from the Mac first. Then:

```sh
sh deploy/backup.sh && git pull && dc build app && dc run --rm admin alembic upgrade head && dc up -d
```

### Change a setting

Edit `.env`, then `dc up -d`.

### See that it is running

```sh
dc ps
dc logs --tail 50 app
```

A line with `guard model failed` means a question was checked by the word patterns alone.

### Review records

Answers that people reported as wrong are on the same portal, under **Reported answers**.

The public site refuses reviewer sign-in. Issue a key on the server, then open a tunnel from the **Mac** and go to <http://localhost:8002>:

```sh
dc run --rm review python -m app.review.keys issue --name "<you>" --role reviewer
```

```sh
ssh -L 8002:127.0.0.1:8002 root@<ip>     # Mac
```

### Many questions at once, and cost

With a hosted model eight questions are answered at once and 24 more wait. `QUESTIONS_AT_ONCE` in `.env` changes it (1 to 12), then `dc up -d`. Each guest address may ask 60 an hour; `GUEST_QUESTIONS_PER_HOUR` in `.env` changes it, then `dc up -d`. Set a credit limit on the key at OpenRouter: nothing in the app caps the total.

### Is it up?

GitHub runs `.github/workflows/site-check.yml` about every 15 minutes and emails when it fails. If the host name changes, change it there too.

### Backups

One runs each night at 02:30 server time, kept 14 days in `~/backups`, without logged questions. A backup on the same server is lost with it, so copy one to the **Mac** now and then. It holds the access keys' hashes and names, so keep it private and outside the project folder:

```sh
scp root@<ip>:backups/gma-<date>.dump ~/
```

To check that the newest backup restores, without touching the live database. **Server:**

```sh
sh deploy/test-restore.sh
```

After losing a server: follow steps 2 to 4 on a new one, point the name at it, and use a backup as the dump in step 5.

### Stop

- **Pause the site:** `dc stop`. Start again with `dc up -d`.
- **Stop paying:** destroy the droplet in DigitalOcean. Powering it off still bills. Copy a backup first.
- **Replace a leaked model key:** delete it at OpenRouter, then repeat step 7.

## If something goes wrong

| What you see | Cause and fix |
| --- | --- |
| `dc: invalid option` | The `dc` shortcut is missing, so Linux's calculator ran. See step 4 |
| `no configuration file provided` | You are not in the project folder |
| The browser cannot find the site, but `dig @8.8.8.8 +short <name>.duckdns.org` finds it | Your router or Mac remembers an old "no such name". Wait, then on the Mac: `sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder` |
| A certificate warning, or https does not load | The name does not point to the server, or a port is closed. Check steps 2 and 3, then `dc logs caddy` |
| "Question answering is not available right now" | No model settings, a wrong key, or no credit. Run the test in step 7 |
| `usage: python -m app.gateway` | The test needs a question in quotes |
| SSH asks for a passphrase | The one you set for your key. Nothing shows as you type |

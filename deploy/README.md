# Putting the beta on the server

31 December 2026. Follows `docs/hosting-design.md`: one DigitalOcean 1 GB server in Bangalore, about US$7.20 a month with weekly backups, before tax.

**The server alone does not answer questions.** It cannot run a model. Until `MODEL_URL` points to one, the Ask page says answering is not available. See "Connecting the model" below.

## Once

1. Create a DigitalOcean account. Create a droplet: Ubuntu LTS, Bangalore, 1 GB, your SSH key, weekly backups on. Set a billing alert at US$10.
2. Add a cloud firewall: ports 22, 80 and 443 only.
3. Point a name at the server's address (an `A` record).
4. On the server, fetch the code and run the setup script with your name:

   ```sh
   git clone https://github.com/karthikeyadarbha/global-migration-assistant.git && cd global-migration-assistant
   sh deploy/setup.sh <name.example.com>
   ```

   It installs Docker, adds swap, allows SSH by key only, turns on the firewall and automatic security updates, writes `.env` with new passwords, and schedules the nightly backup.

## Copy the data, once

On the Mac, in the project folder. Access keys and logged questions stay behind:

```sh
docker compose exec -T postgres pg_dump -U postgres -Fc \
  --exclude-table-data=access_key --exclude-table-data=question_log gma > gma.dump
scp gma.dump root@<server>:global-migration-assistant/ && rm gma.dump
```

On the server:

```sh
alias dc='docker compose -f compose.server.yaml'
dc up -d postgres
dc exec -T postgres pg_restore -U postgres -d gma --exit-on-error < gma.dump && rm gma.dump
dc build app
dc run --rm admin alembic upgrade head
dc up -d
```

**From now on the server is the master.** Review and load only there.

## Connecting the model

Granite runs at [OpenRouter](https://openrouter.ai/ibm-granite/granite-4.2-8b). Questions then leave the server; the privacy notice says so by itself once this is set.

1. Create an account and add a little credit. Leave prompt logging and "use of inputs/outputs" off. Create a key with a spending limit.
2. On the server, `nano .env` and set (add any line that is missing):

   ```
   MODEL_URL=https://openrouter.ai/api
   MODEL_NAME=ibm-granite/granite-4.2-8b
   MODEL_API_KEY=<the key>
   GUARD_URL=
   ```

3. `dc up -d`, then check the model answers:

   ```sh
   dc exec app python -m app.gateway
   ```

4. Ask a few questions on the site, and read `/privacy`.

Then measure the safety checks against the hosted model, from the Mac. The key is typed, not saved:

```sh
read -s MODEL_API_KEY && export MODEL_API_KEY
MODEL_NAME=ibm-granite/granite-4.2-8b .venv/bin/python -m app.eval.safety \
  --model-url https://openrouter.ai/api --cases tests/eval/safety_cases_fresh.tsv \
  --out reports/guard_hosted.md
unset MODEL_API_KEY
```

## Reviewing

Issue a key on the server, then open a tunnel from the Mac and go to <http://localhost:8002>:

```sh
dc run --rm review python -m app.review.keys issue --name "<you>" --role reviewer
ssh -L 8002:127.0.0.1:8002 root@<server>     # run on the Mac
```

## Backups

The setup script schedules one each night, kept 14 days in `~/backups`. Copy a dump to the Mac from time to time, and restore one into an empty database before the first tester.

## Updating

```sh
alias dc='docker compose -f compose.server.yaml'
sh deploy/backup.sh && git pull && dc build app && dc run --rm admin alembic upgrade head && dc up -d
```

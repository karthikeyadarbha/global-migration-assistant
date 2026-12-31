# Putting the beta on the server

31 December 2026. Follows `docs/hosting-design.md`: one DigitalOcean 1 GB server in Bangalore, about US$7.20 a month with weekly backups, before tax.

**The server alone does not answer questions.** It cannot run the models. Until `MODEL_URL` points to a machine that does, the Ask page says answering is not available. The design's choice is a GPU rented for a fixed hour a day; no provider has been chosen.

## Once

1. Create a DigitalOcean account. Create a droplet: Ubuntu LTS, Bangalore, 1 GB, your SSH key, weekly backups on. Set a billing alert at US$10.
2. Add a cloud firewall: ports 22, 80 and 443 only.
3. Point a name at the server's address (an `A` record).
4. On the server, install Docker from [its own instructions](https://docs.docker.com/engine/install/ubuntu/), add swap, and allow SSH by key only:

   ```sh
   fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
   echo '/swapfile none swap sw 0 0' >> /etc/fstab
   git clone https://github.com/karthikeyadarbha/global-migration-assistant.git && cd global-migration-assistant
   ( umask 077
     sed -e "s/<superuser-password>/$(openssl rand -hex 16)/" \
         -e "s/<owner-password>/$(openssl rand -hex 16)/" \
         -e "s/<app-password>/$(openssl rand -hex 16)/" \
         -e "s/<session-secret>/$(openssl rand -hex 32)/" deploy/server.env.example > .env )
   nano .env        # set SITE_ADDRESS
   ```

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

## Reviewing

Issue a key on the server, then open a tunnel from the Mac and go to <http://localhost:8002>:

```sh
dc run --rm review python -m app.review.keys issue --name "<you>" --role reviewer
ssh -L 8002:127.0.0.1:8002 root@<server>     # run on the Mac
```

## Backups

```sh
( crontab -l 2>/dev/null; echo "30 2 * * * sh $PWD/deploy/backup.sh" ) | crontab -
```

Copy a dump to the Mac from time to time, and restore one into an empty database before the first tester.

## Updating

```sh
sh deploy/backup.sh && git pull && dc build app && dc run --rm admin alembic upgrade head && dc up -d
```

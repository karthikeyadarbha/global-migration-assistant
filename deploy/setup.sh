#!/bin/sh
# Run once, as root, on a new Ubuntu server, from the cloned project:
#   sh deploy/setup.sh <host name>
# Safe to run again: it never replaces an existing .env or swap file.
set -eu
[ $# -eq 1 ] || { echo "usage: sh deploy/setup.sh <host name>" >&2; exit 2; }
[ "$(id -u)" = 0 ] || { echo "run this as root" >&2; exit 2; }
# Passwords are about to be switched off, so there must be a key to get in with.
[ -s /root/.ssh/authorized_keys ] || {
  echo "add your SSH key to /root/.ssh/authorized_keys first" >&2; exit 1; }
cd "$(dirname "$0")/.."

export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q docker.io docker-compose-v2 ufw unattended-upgrades \
  openssh-server openssl cron
# Security updates install themselves.
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' \
  > /etc/apt/apt.conf.d/20auto-upgrades

# 1 GB of memory is tight while the app image is built.
if [ ! -e /swapfile ]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n' \
  > /etc/ssh/sshd_config.d/00-gma.conf
mkdir -p /run/sshd
sshd -t
systemctl reload ssh

ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

if [ ! -e .env ]; then
  ( umask 077
    sed -e "s/<name.example.com>/$1/" \
        -e "s/<superuser-password>/$(openssl rand -hex 16)/" \
        -e "s/<owner-password>/$(openssl rand -hex 16)/" \
        -e "s/<app-password>/$(openssl rand -hex 16)/" \
        -e "s/<session-secret>/$(openssl rand -hex 32)/" \
        deploy/server.env.example > .env )
fi

line="30 2 * * * sh $PWD/deploy/backup.sh"
( crontab -l 2>/dev/null | grep -vF deploy/backup.sh || true; echo "$line" ) | crontab -

echo "Ready. Next: copy the data, as in deploy/README.md."

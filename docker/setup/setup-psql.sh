#!/usr/bin/env bash
set -Eeuo pipefail

POSTGRES_PACKAGE=postgresql-client-16
APT_INSTALL="apt-get -qq --yes --allow-downgrades --allow-remove-essential --allow-change-held-packages --auto-remove install"
APT_PURGE="apt-get -qq --yes --allow-remove-essential --allow-change-held-packages --auto-remove purge"

# add postgres apt repo to get more recent postgres versions
echo "deb http://apt.postgresql.org/pub/repos/apt/ $(lsb_release -cs)-pgdg main" > /etc/apt/sources.list.d/pgdg.list
wget --quiet -O - https://www.postgresql.org/media/keys/ACCC4CF8.asc | gpg --dearmor | tee /etc/apt/trusted.gpg.d/postgresql.gpg
${APT_PURGE} wget > /dev/null

apt-get update -qq > /dev/null
${APT_INSTALL} ${POSTGRES_PACKAGE} > /dev/null

#!/usr/bin/env bash

function check_openssl {
    which openssl > /dev/null
}

function gen_random_string {
    openssl rand -hex 16 | tr -d "\n"
}

function gen_env {
    cat << EOF

APP_DOMAIN=api.thebiblesays.com
APP_URL=http://api.thebiblesays.com

APP_ADMIN_PASSWORD=$(gen_random_string)

APP_PGHOST=db
APP_PGPORT=5432
APP_PGUSER=thebiblesays_user
APP_PGPASSWORD=$(gen_random_string)
APP_DB_NAME=thebiblesays_db

ACME_DEFAULT_EMAIL=noreply@scriptdeskng.com

EMAIL_HOST=smtp.zeptomail.com
EMAIL_HOST_USER=emailapikey

DJANGO_SECRET_KEY=$(gen_random_string)$(gen_random_string)$(gen_random_string)

DEBUG_TOOLBAR_ENABLED=true
FAIL_FAST=true

EOF
}

check_openssl
RET=$?
if [ $RET -eq 1 ]; then
    echo "Please install 'openssl' >  https://www.openssl.org/"
    exit 1
fi

set -Eeuo pipefail

silent="no"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --silent | -s )
            silent="yes"
            shift
        ;;

        * )
            shift
        ;;
    esac
done

gen_env > .env

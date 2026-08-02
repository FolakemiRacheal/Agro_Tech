#!/usr/bin/env bash
set -Eeuo pipefail

chmod -Rf 755 ${APP_RUN_DIR}/*

chown -Rf "${APP_UID}":"${APP_UID}" ${APP_RUN_DIR}/*

chown -Rf "${APP_UID}":"${APP_UID}" ./* || true

chown -Rf "${APP_UID}":"${APP_UID}" ${STATIC_ROOT:-/var/www/static/}/* || true

apt-get -qq --yes clean
apt-get -qq --yes autoclean
apt-get -qq --yes autoremove

rm -rf /var/lib/apt/lists/* /var/tmp/* /tmp/* /root/.cache/pip

#!/usr/bin/env bash
set -Eeuo pipefail


################################################################################
# set folder permissions
################################################################################

# shellcheck disable=SC2086
chmod -Rf 755 ${APP_RUN_DIR}/*

# shellcheck disable=SC2086
chown -Rf "${APP_UID}":"${APP_UID}" ${APP_RUN_DIR}/*

chown -Rf "${APP_UID}":"${APP_UID}" ./* || true

# shellcheck disable=SC2086
chown -Rf "${APP_UID}":"${APP_UID}" ${STATIC_ROOT:-/var/www/static/}/* || true


################################################################################
# cleaning
################################################################################


apt-get -qq --yes clean
apt-get -qq --yes autoclean
apt-get -qq --yes autoremove

rm -rf /var/lib/apt/lists/* /var/tmp/* /tmp/* /root/.cache/pip

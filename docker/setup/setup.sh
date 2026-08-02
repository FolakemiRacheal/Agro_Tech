#!/usr/bin/env bash
set -Eeuo pipefail

APT_INSTALL="apt-get -qq --yes --allow-downgrades --allow-remove-essential --allow-change-held-packages --auto-remove install"

mkdir -p "${VIRTUAL_ENV}"
python3 -m venv "${VIRTUAL_ENV}"
python3 -m pip install -q --upgrade uv
uv pip install -q --upgrade setuptools

source "${VIRTUAL_ENV}/bin/activate"

useradd -s /bin/false "${APP_UID}"

mkdir -p "${APP_RUN_DIR}/log/"
touch    "${APP_RUN_DIR}/uwsgi.pid"

mkdir -p "${UV_CACHE_DIR}"
chown -Rf "${APP_UID}":"${APP_UID}" "${UV_CACHE_DIR}"
chmod -Rf 755 "${UV_CACHE_DIR}"

#!/usr/bin/env bash
set -Eeuo pipefail

APT_INSTALL="apt-get -qq --yes --allow-downgrades --allow-remove-essential --allow-change-held-packages --auto-remove install"


################################################################################
# install packages
################################################################################

# install missing packages of slim distribution and app required ones
# PACKAGE_LIST=/tmp/apt-packages.txt
# if [ -f "${PACKAGE_LIST}" ]; then
#     apt-get update -qq > /dev/null
#     # shellcheck disable=SC2046
#     ${APT_INSTALL} $(cat ${PACKAGE_LIST}) > /dev/null
# fi


################################################################################
# install python dependencies
################################################################################

# setup python environment
mkdir -p "${VIRTUAL_ENV}"
python3 -m venv "${VIRTUAL_ENV}"
python3 -m pip install -q --upgrade uv
uv pip install -q --upgrade setuptools

# shellcheck source=/dev/null
source "${VIRTUAL_ENV}/bin/activate"

################################################################################
# create user and folders
################################################################################

useradd -s /bin/false "${APP_UID}"

mkdir -p "${APP_RUN_DIR}/log/"
touch    "${APP_RUN_DIR}/uwsgi.pid"

# Required to run uv commands in a restricted security context
# https://docs.astral.sh/uv/concepts/cache/#cache-directory
mkdir -p "${UV_CACHE_DIR}"
chown -Rf "${APP_UID}":"${APP_UID}" "${UV_CACHE_DIR}"
chmod -Rf 755 "${UV_CACHE_DIR}"

#!/usr/bin/env bash
set -Eeuo pipefail

mkdir -p "${VIRTUAL_ENV}"
python3 -m venv "${VIRTUAL_ENV}"
python3 -m pip install -q --upgrade uv

uv pip install -q --upgrade setuptools
uv pip install -q --upgrade wheel

source "${VIRTUAL_ENV}/bin/activate"

VERSION=$(cat "${APP_RUN_DIR}/VERSION")
echo "__version__ = '${VERSION}'" > "./${PY_MODULE}/__init__.py"

rm -rf dist build "./${PY_MODULE}.egg-info"

find . -name "tests" -type d -exec rm -rf "{}" +

rm -rf "./${PY_MODULE}/static/docs"
find . -name "*.rst" -type f -delete
find . -name "*.csv" -type f -delete

uv run --active python setup.py bdist_egg --exclude-source-files
uv run --active python -m wheel convert dist/*.egg --dest-dir dist

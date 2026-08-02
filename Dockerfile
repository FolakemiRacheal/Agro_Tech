FROM python:3.12-slim-bookworm

WORKDIR /code/

ENTRYPOINT ["/entrypoint.sh"]

CMD ["start_uwsgi"]

ENV APP_UID="app"
ENV APP_RUN_DIR="/var/run/${APP_UID}/"
ENV PY_MODULE="app"
ENV UV_CACHE_DIR="${APP_RUN_DIR}/.cache/uv"
ENV VIRTUAL_ENV="${APP_RUN_DIR}venv"
ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
    lsb-release \
    wget \
    gnupg \
    ca-certificates \
    gdal-bin \
    libgdal-dev \
    python3-gdal \
    binutils \
    libproj-dev \
    libgeos-dev

COPY ./docker/setup /tmp/
RUN chmod +x /tmp/*.sh && \
    /tmp/setup.sh && \
    /tmp/setup-psql.sh

COPY ./pip/* /tmp/
RUN python3 -m pip install uv && \
    uv pip install -q -r /tmp/requirements.txt && \
    (cp /tmp/cleanup.sh /usr/local/bin/cleanup.sh || true) && \
    rm -rf /tmp/*

COPY --chmod=755 entrypoint.sh /entrypoint.sh

COPY --chown=app:app manage.py /code/manage.py
COPY --chown=app:app ./app /code/app/

RUN mkdir -p /code/logs /code/static && \
    chmod +x /entrypoint.sh /code/manage.py

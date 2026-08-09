################################################################################
## build django app
################################################################################
FROM python:3.12-slim-bookworm

WORKDIR /code/

# Put entrypoint OUTSIDE /code/ so the volume mount doesn't hide it
ENTRYPOINT ["/entrypoint.sh"]
CMD ["start_dev"]

ENV APP_UID="app"
ENV APP_RUN_DIR="/var/run/${APP_UID}/"
ENV PY_MODULE="app"
ENV UV_CACHE_DIR="${APP_RUN_DIR}/.cache/uv"
ENV VIRTUAL_ENV="${APP_RUN_DIR}venv"
ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

# 1. Install system tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    lsb-release \
    wget \
    gnupg \
    ca-certificates\
    gdal-bin \
    libgdal-dev \
    python3-gdal \
    binutils \
    libproj-dev \
    libgeos-dev

# 2. Copy and run setup scripts
COPY ./docker/setup /tmp/
RUN sed -i 's/\r//g; 1s/^\xef\xbb\xbf//' /tmp/*.sh && \
    chmod +x /tmp/*.sh && \
    /tmp/setup.sh && \
    /tmp/setup-psql.sh

# 3. Python dependencies
COPY ./pip/* /tmp/
RUN python3 -m pip install uv && \
    uv pip install -q -r /tmp/requirements.txt && \
    (cp /tmp/cleanup.sh /usr/local/bin/cleanup.sh || true) && \
    rm -rf /tmp/*

## Copy entrypoint to the root path outside /code/ so volume mounts don't hide it
COPY --chmod=755 entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r//g; 1s/^\xef\xbb\xbf//' /entrypoint.sh

# Copy manage.py and application files into the working directory
COPY --chown=app:app manage.py /code/manage.py
COPY --chown=app:app ./app /code/app/

# Create necessary directories and set permissions safely
RUN mkdir -p /code/logs /code/static && \
    chmod +x /entrypoint.sh /code/manage.py
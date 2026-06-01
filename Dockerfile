FROM alpine AS app_res
WORKDIR /tmp
COPY ./.git /tmp/.git

FROM python:3.12-slim-bookworm
ENV PIP_DEFAULT_TIMEOUT=1000


LABEL description="Kaloon & Bloom, One stop site for beautiful outfits" \
      name="Kaloon & Bloom" \
      author="Script Desk"

WORKDIR /code/
ENTRYPOINT ["/code/entrypoint.sh"]
CMD ["start_prod"]

ENV APP_UID="app"
ENV APP_RUN_DIR="/var/run/${APP_UID}/"
ENV PY_MODULE="app"
ENV UV_CACHE_DIR="${APP_RUN_DIR}/.cache/uv"
ENV VIRTUAL_ENV="${APP_RUN_DIR}venv"
ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

COPY ./docker/setup /tmp/
RUN chmod +x /tmp/*.sh

# STURDY INSTALL LOGIC FOR SLOW CONNECTIONS
# We install them here so the scripts don't have to
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc gettext gnupg lsb-release procps wget && \
    export SKIP_APT_INSTALL=1 && \
    /tmp/setup.sh && \
    /tmp/setup-psql.sh && \
    rm -rf /var/lib/apt/lists/*

COPY ./app/pip/* /tmp/
RUN pip install -q -f /tmp/ -r /tmp/requirements.txt && \
    /tmp/cleanup.sh && \
    rm -rf /tmp/*

COPY ./app /code/

# Now these files will be exactly where the command expects them
RUN mkdir -p /code/logs && chmod +x /code/entrypoint.sh /code/manage.py

EXPOSE 8000
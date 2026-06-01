#!/usr/bin/env bash
set -Eeo pipefail

function show_help {
    echo """
Commands
--------------------------------------------------------------------------------

bash | sh     : run bash
eval          : eval shell command
python        : invoke python command
manage        : invoke django manage.py commands

prepare_db    : creates db and prepares data model migrations
setup_db      : creates db and data model tables
backup_db     : create db dump (${BACKUP_DIR}/${DB_NAME}-backup-{timestamp}.sql)
restore_dump  : restore db dump (${BACKUP_DIR}/${DB_NAME}-backup.sql)


The following commands are only available locally.
Do not run them in production.


init          : set up the system (collect static content, setup db and create/update the admin user)
start_uwsgi   : start uwsgi server
start_dev     : start django server
start         : set up the system and start uwsgi server

test          : run all tests
test_lint     : run code style tests
test_py       : run python tests with coverage
test_setup    : prepare database and generate app docs

pip_freeze    : freeze pip dependencies and write them into 'requirements.prod.txt'

--------------------------------------------------------------------------------
"""
}


function check_db {
    local MAX_RETRIES=15

    local retries=1
    until pg_isready -q; do
        >&2 echo "Waiting for postgres... ${retries}"

        ((retries++))
        if [[ ${retries} -gt ${MAX_RETRIES} ]]; then
            echo "It was not possible to connect to postgres"
            exit 1
        fi
        sleep 1
    done
}


function create_db {
    check_db

    if psql -c "" "${DB_NAME}"; then
        echo "${DB_NAME} database exists!"
    else
        createdb -e "${DB_NAME}" -e ENCODING=UTF8
        echo "${DB_NAME} database created!"
    fi
}


function prepare_db {
    create_db

    $MANAGE makemigrations
}

function setup_db {
    prepare_db

    # migrate data model if needed
    $MANAGE migrate --noinput
}



function backup_db {
    check_db

    if psql -c "" "${DB_NAME}"; then
        echo "${DB_NAME} database exists!"

        mkdir -p "${BACKUP_DIR}"
        chown -Rf "${APP_UID}":"${APP_UID}" "${BACKUP_DIR}"

        # shellcheck disable=SC2155
        local BACKUP_FILE="${BACKUP_DIR}/${DB_NAME}-backup-$(date "+%Y%m%d%H%M%S").sql"

        pg_dump "${DB_NAME}" > "${BACKUP_FILE}"
        chown -f "${APP_UID}":"${APP_UID}" "${BACKUP_FILE}"
        echo "${DB_NAME} database backup created in [${BACKUP_FILE}]."
    fi
}



function restore_db {
    local BACKUP_FILE="${BACKUP_DIR}/${DB_NAME}-backup.sql"
    if [ ! -f "${BACKUP_FILE}" ]; then
        echo "${BACKUP_FILE} does not exist"
        exit 1
    fi

    check_db

    # backup current data
    backup_db

    # delete DB is exists
    if psql -c "" "${DB_NAME}"; then
        dropdb -e "${DB_NAME}"
        echo "${DB_NAME} database deleted."
    fi

    createdb -e "${DB_NAME}" -e ENCODING=UTF8
    echo "${DB_NAME} database created."

    # load dump
    psql -e "${DB_NAME}" < "${BACKUP_FILE}"
    echo "${DB_NAME} database dump restored from [${BACKUP_FILE}]."

    # prepare DB
    setup_db
}



function setup_admin_user {
    if [ -n "$ADMIN_PASSWORD" ]; then

        echo $ADMIN_USER_EMAIL
        echo $ADMIN_PASSWORD
        $MANAGE setup_admin -e="olushola@scriptdeskng.com" -p=$ADMIN_PASSWORD

        echo "Created user admin."
    else
        echo "Missing 'ADMIN_PASSWORD' environment variable."
        exit 1
    fi
}

function run_celery {
    celery -A app worker -Q maintenance,reports  -l info --logfile=logs/celery.log
}


function run_flower {
    celery -A app worker --port=5555 --broker=redis://redis:6379/0
}



function pip_freeze {
    local REQ_TMP="/tmp/req.prod.txt"
    local REQ_HEADER="/tmp/req.header.txt"
    local REQ_SRC="./pip/requirements.txt"
    local REQ_FILE="./pip/requirements.prod.txt"
    # shellcheck disable=SC2155
    local REQ_DATE="$(date "--utc" "--rfc-3339=seconds")"

    # remove requirements file before or no updates will be detected.
    rm "${REQ_FILE}"
    uv pip compile "${REQ_SRC}" -o "${REQ_FILE}"

    touch "${REQ_HEADER}"

    echo "" | tee "${REQ_HEADER}"
    echo "# ----------------------------" | tee -a "${REQ_HEADER}"
    echo "# Generated automatically"      | tee -a "${REQ_HEADER}"
    echo "# ${REQ_DATE}" | tee -a "${REQ_HEADER}"
    echo "# ----------------------------" | tee -a "${REQ_HEADER}"
    echo "" | tee -a "${REQ_HEADER}"

    cat "${REQ_HEADER}" "${REQ_FILE}" > "${REQ_TMP}"
    mv "${REQ_TMP}" "${REQ_FILE}"

    chown -f "${APP_UID}":"${APP_UID}" "${REQ_FILE}"
}


function get_licenses {
    echo "Generating licenses file..."

    local VENV="/tmp/env-lic"
    local REQ_FILE="./pip/requirements.prod.txt"
    local LIC_FILE="./licenses-pip.csv"

    rm -rf "${VENV}"
    mkdir -p "${VENV}"
    uv venv "${VENV}"
    # shellcheck disable=SC2034
    local VIRTUAL_ENV="${VENV}"

    echo "Installing production dependencies..."
    uv pip install -q -r ${REQ_FILE}

    # generate 3rd party licenses file
    ${UV_RUN} pip-licenses \
        --python="${VENV}/bin/python3" \
        --format="csv" \
        --with-authors \
        --output-file="${LIC_FILE}"

    chown -f "${APP_UID}":"${APP_UID}" "${LIC_FILE}"

    echo "Licenses file generated!"
}



function collect_static {
    $MANAGE collectstatic --noinput --clear --verbosity 0
    chown -Rf ${APP_UID}:${APP_UID} ${STATIC_ROOT}
    chmod -Rf 755 ${STATIC_ROOT}
    echo "Static content collected!"
}



function start_uwsgi {
    uwsgi --socket ${PORT:-8000} --workers 4 --master --enable-threads --module app.wsgi
}


function start_gunicorn {
    # gunicorn --config gunicorn_config.py app.wsgi:application
    gunicorn app.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 360 --worker-class gevent
}



function setup_django {
    setup_db
    # setup_admin_user

    collect_static

}

function setup_django_prod {
    collect_static
    setup_db
    # setup_admin_user
}

function test_setup {
    $MANAGE collectstatic --noinput --clear --verbosity 0 --dry-run
}


function test_lint {
    ${UV_RUN} ruff check
    ${UV_RUN} rstcheck --config=pyproject.toml -r .
}



# --------------------------------------------------------------------------
UV_RUN="uv run --active"
MANAGE="python manage.py" 

export STATIC_URL=${STATIC_URL:-/static/}
export STATIC_ROOT=${STATIC_ROOT:-/var/www/static/}

export BACKUP_DIR=./data

DEFAULT_DJANGO_SETTINGS_MODULE=${PY_MODULE}.settings
echo ${DEFAULT_DJANGO_SETTINGS_MODULE}
export DJANGO_SETTINGS_MODULE=${DEFAULT_DJANGO_SETTINGS_MODULE}
echo ${DJANGO_SETTINGS_MODULE}
export DEBUG=
export ADMIN_USERNAME=${ADMIN_USERNAME:-admin}
# --------------------------------------------------------------------------


case "$1" in

    bash | sh )
        bash
    ;;

    eval )
        eval "${@:2}"
    ;;

    python )
        ${UV_RUN} python "${@:2}"
    ;;

    manage )
        $MANAGE "${@:2}"
        # required to change migration files owner
        chown -Rf ${APP_UID}:${APP_UID} *
    ;;

    prepare_db )
        prepare_db
    ;;

    setup_db )
        setup_db
    ;;

    backup_db )
        backup_db
    ;;

    restore_dump )
        restore_db
    ;;









    # --------------------------------------------------------------------------
    # DEVELOPMENT mode
    # --------------------------------------------------------------------------

    start_dev )
        setup_django

        export DEBUG=true

        # start_worker

        $MANAGE runserver 0.0.0.0:${PORT:-8000}




    ;;


    pip_freeze )
        pip_freeze || true

    ;;

    run_celery )
        run_celery
    ;;


     # --------------------------------------------------------------------------
    # DEVELOPMENT mode
    # --------------------------------------------------------------------------

    start_prod )
        setup_django_prod

        start_gunicorn

    ;;


    # --------------------------------------------------------------------------
    # TESTS
    # --------------------------------------------------------------------------

    test )
        # Linting tasks first
        test_lint

        # Run python tests
        test_coverage "${@:2}"

        test_setup
    ;;

    test_lint )
        test_lint
    ;;

    test_py )
        test_coverage "${@:2}"
    ;;

    test_setup )
        test_setup
    ;;


    # Otherwise
    * )
        show_help
    ;;

esac

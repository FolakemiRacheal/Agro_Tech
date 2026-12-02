import os
from pathlib import Path
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parent.parent

def get_required(name):
    try:
        return os.environ[name]
    except KeyError:
        raise RuntimeError(f"Missing {name} environment variable!")

APP_NAME_DEFAULT = os.getenv("APP_NAME", "Agrotech")
APP_NAME_HTML_DEFAULT = os.getenv(
    "APP_NAME_HTML",
    "<b>Agrotech </b>",
)
APP_DES_DEFAULT = os.getenv(
    "APP_DES",
    "Agrotech",
)

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = get_required("DJANGO_SECRET_KEY")

DEBUG = os.getenv("DEBUG", "False") == "True"

APP_RUN_DIR = os.getenv("APP_RUN_DIR")
try:
    with open(f"{APP_RUN_DIR}RELEASE") as fp:
        RELEASE = fp.read().strip()
except Exception:
    RELEASE = ""

try:
    with open(f"{APP_RUN_DIR}VERSION") as fp:
        VERSION = fp.read().strip()
except Exception:
    VERSION = ""

ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "*").split(",")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")

ADMINS = [
    admin_email.strip()
    for admin_email in os.getenv("ADMIN_EMAILS", "").split(",")
    if admin_email.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",

    "ums",
    "farms",
    "logistics",
]

INSTALLED_APPS += [

    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework.authtoken",
    "corsheaders",
    "drf_spectacular",
    "django_filters",
    "dj_rest_auth",
    "dj_rest_auth.registration",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "storages",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",  
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "app.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            os.path.join(BASE_DIR, "templates"),
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


TOMORROW_IO_API_KEY = os.environ.get("TOMORROW_IO_API_KEY", "")
NIMET_API_KEY = os.environ.get("NIMET_API_KEY", "")
OPENWEATHER_API_KEY = os.environ.get("OPENWEATHER_API_KEY", "")
NIMET_API_URL = os.environ.get("NIMET_API_URL", "")
TERMII_API_KEY = os.environ.get("TERMII_API_KEY", "")
TERMII_SENDER_ID = os.environ.get("TERMII_SENDER_ID", "HarvestLink")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
USSD_CALLBACK_TOKEN = os.environ.get("USSD_CALLBACK_TOKEN", "")


WSGI_APPLICATION = "app.wsgi.application"

AUTH_USER_MODEL = "ums.User"

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "HOST": get_required("PGHOST"),
        "PORT": os.getenv("PGPORT", "5432"),
        "USER": get_required("PGUSER"),
        "PASSWORD": get_required("PGPASSWORD"),
        "NAME": get_required("DB_NAME"),
    },
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = os.getenv("LOCALE", "en")
TIME_ZONE = os.getenv("TZ", "Africa/Lagos")

USE_I18N = True
USE_TZ = True
FIRST_DAY_OF_WEEK = 1

STATIC_URL = os.getenv("STATIC_URL", "static/")
STATIC_ROOT = os.getenv("STATIC_ROOT", "/var/www/static/")

STATICFILES_STORAGE = "whitenoise.storage.CompressedStaticFilesStorage"

STATICFILES_DIRS = [
    os.path.join(BASE_DIR, "static"),
]

GDAL_LIBRARY_PATH = os.environ.get('GDAL_LIBRARY_PATH', '')
GEOS_LIBRARY_PATH = os.environ.get('GEOS_LIBRARY_PATH', '')

STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",

    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
        "rest_framework.filters.SearchFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

REST_AUTH = {
    "USE_JWT": True,
    "JWT_AUTH_COOKIE": "jwt-auth",
    "JWT_AUTH_REFRESH_COOKIE": "jwt-refresh",
   
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=60),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

ACCOUNT_AUTHENTICATION_METHOD = "email"
ACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_USERNAME_REQUIRED = False
ACCOUNT_EMAIL_SUBJECT_PREFIX = "Agrotech"
LOGIN_REDIRECT_URL = "/"
ACCOUNT_LOGOUT_ON_GET = True
LOGIN_URL = "dashboard:login"

CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
]

CSRF_TRUSTED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

SPECTACULAR_SETTINGS = {
    "TITLE": "AGROTECH E-Commerce API",
    "DESCRIPTION": "API for AGROTECH E-Commerce Platform",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

AUTO_MAIL_FROM = os.getenv("AUTO_MAIL_FROM", "noreply@scriptdeskng.com")
SERVER_EMAIL = AUTO_MAIL_FROM
DEFAULT_FROM_EMAIL = AUTO_MAIL_FROM
EMAIL_SUBJECT_PREFIX = f"[{APP_NAME_DEFAULT}]"

EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.zeptomail.com")
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "emailapikey")
EMAIL_HOST_PASSWORD = os.getenv(
    "EMAIL_HOST_PASSWORD",
    "wSsVR61y/RemCqwoyGCvdOY8mV5cAQn0QE0s2lSjvyf1Gv/CoMc/lUPKBAGlSaJMEmc8FzsQoe4unBZV2zRd2tp4ywsDCSiF9mqRe1U4J3x17qnvhDzCXmhckBCBLo8OwA9pm2VhGoU=",
)
EMAIL_PORT = os.getenv("EMAIL_PORT", 587)
EMAIL_TIMEOUT = 360
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", True)
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", False)
EMAIL_SSL_KEYFILE = os.getenv("EMAIL_SSL_KEYFILE", "")
EMAIL_SSL_CERTFILE = os.getenv("EMAIL_SSL_CERTFILE", "")

ZEPTO_API_BASE_URL = os.getenv("ZEPTO_API_BASE_URL", "https://api.zeptomail.com/v1.1")
ZEPTO_API_KEY = os.getenv(
    "ZEPTO_API_KEY",
    "wSsVR61y/RemCqwoyGCvdOY8mV5cAQn0QE0s2lSjvyf1Gv/CoMc/lUPKBAGlSaJMEmc8FzsQoe4unBZV2zRd2tp4ywsDCSiF9mqRe1U4J3x17qnvhDzCXmhckBCBLo8OwA9pm2VhGoU=",
)
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

CELERY_BROKER_URL = os.getenv("CELERY_BROKER", "redis://redis:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_BROKER", "redis://redis:6379/0")

CELERY_ACCEPT_CONTENT = ["application/json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "Africa/Lagos"

CELERY_TASK_ALWAYS_EAGER = False

CELERY_TASK_ROUTES = {

}

CELERY_BEAT_SCHEDULE = {
    "refresh-active-harvest-weather-every-six-hours": {
        "task": "farms.tasks.refresh_active_harvest_weather",
        "schedule": 6 * 60 * 60,
    },
}

DJANGO_HTTP_ENABLED = DEBUG

DO_SPACES_ACCESS_KEY_ID = os.getenv("DO_SPACE_ACCESS_KEY")
DO_SPACES_SECRET_ACCESS_KEY = os.getenv("DO_SPACE_SECRET_KEY")
DO_SPACES_BUCKET_NAME = "fortune-fact"
DO_SPACES_REGION_NAME = "sfo3"
DO_SPACES_ENDPOINT_URL = "https://sfo3.digitaloceanspaces.com"

AWS_ACCESS_KEY_ID = DO_SPACES_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY = DO_SPACES_SECRET_ACCESS_KEY
AWS_STORAGE_BUCKET_NAME = DO_SPACES_BUCKET_NAME
AWS_S3_REGION_NAME = DO_SPACES_REGION_NAME
AWS_S3_ENDPOINT_URL = DO_SPACES_ENDPOINT_URL
AWS_S3_SIGNATURE_VERSION = "s3v4"
AWS_QUERYSTRING_AUTH = False
AWS_S3_FILE_OVERWRITE = False
AWS_S3_VERIFY = True
AWS_S3_USE_SSL = True
AWS_S3_ADDRESSING_STYLE = "virtual"

AWS_S3_CUSTOM_DOMAIN = "fortune-fact.sfo3.digitaloceanspaces.com"

AWS_DEFAULT_ACL = "public-read"
AWS_S3_OBJECT_PARAMETERS = {
    "CacheControl": "max-age=86400",
}

DEFAULT_FILE_STORAGE = "storages.backends.s3boto3.S3Boto3Storage"
MEDIA_URL = f"https://{AWS_S3_CUSTOM_DOMAIN}/"
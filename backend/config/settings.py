"""Django settings for the Aerrand Developer API. Secrets come from backend/.env."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name, default=None):
    return os.environ.get(name, default)


SECRET_KEY = env("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")
DEBUG = env("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [h for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]

# On Render: its address (e.g. aerrand-api.onrender.com) is set automatically, so allow it.
RENDER_HOST = env("RENDER_EXTERNAL_HOSTNAME")
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)

# Sites allowed to submit forms (the Django admin login). Add the Netlify URL here when live.
CSRF_TRUSTED_ORIGINS = [o for o in env("CSRF_TRUSTED_ORIGINS", "").split(",") if o]
if RENDER_HOST:
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

# Render serves the site over HTTPS through a proxy; trust its header so Django knows.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

INSTALLED_APPS = [
    "config.apps.MongoAdminConfig",  # Django admin at /admin/ (staff only)
    "config.apps.MongoContentTypesConfig",
    "config.apps.MongoAuthConfig",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "developer",
    "accounts",
    "public_api",  # the public /v1 API used with API keys
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves the Django admin's CSS/JS in production
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# MongoDB Atlas via django-mongodb-backend
DATABASES = {
    "default": {
        "ENGINE": "django_mongodb_backend",
        "HOST": env("MONGODB_URI", "mongodb://localhost:27017"),
        "NAME": env("MONGODB_DB_NAME", "aerrand_dev"),
    }
}
DEFAULT_AUTO_FIELD = "django_mongodb_backend.fields.ObjectIdAutoField"

# Some networks (college/office Wi-Fi) have DNS servers that can't look up mongodb+srv:// records.
# Set MONGODB_DNS_SERVERS=8.8.8.8,1.1.1.1 in .env to use these DNS servers for that lookup instead.
if env("MONGODB_DNS_SERVERS"):
    import dns.resolver

    dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
    dns.resolver.default_resolver.nameservers = [s.strip() for s in env("MONGODB_DNS_SERVERS").split(",") if s.strip()]

# Django's built-in apps need Mongo-compatible migrations (ObjectId primary keys).
MIGRATION_MODULES = {
    "admin": "mongo_migrations.admin",
    "auth": "mongo_migrations.auth",
    "contenttypes": "mongo_migrations.contenttypes",
}

# Business users log in with Django's normal check (auth_user).
# Aerrand admins log in to /admin/ with the aerrand_admins collection.
AUTHENTICATION_BACKENDS = [
    "accounts.admin_backend.BusinessUserBackend",
    "accounts.admin_backend.AerrandAdminBackend",
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"  # filled by `python manage.py collectstatic` on deploy

# Developer API secrets
API_KEY_HASH_PEPPER = env("API_KEY_HASH_PEPPER", "")
# Most requests one API key may make per minute. Over it, the API answers 429 rate_limited.
API_RATE_LIMIT_PER_MINUTE = int(env("API_RATE_LIMIT_PER_MINUTE", "300"))
WEBHOOK_SECRET_ENCRYPTION_KEY = env("WEBHOOK_SECRET_ENCRYPTION_KEY", "")
REDIS_URL = env("REDIS_URL", "")
# Where the customer tracking page lives (used for tracking.public_url).
AERRAND_BUSINESS_WEB_URL = env("AERRAND_BUSINESS_WEB_URL", "https://business.aerrand.com")

# True while `python manage.py test` runs. Tests then run background work right away,
# never call the internet, and don't wait between simulation steps.
TESTING = "test" in sys.argv

# Background work (driver simulation, webhook sending) runs in a thread, except in tests.
BACKGROUND_TASKS_INLINE = TESTING

# Driver simulation (POST /v1/errands/{id}/simulate): seconds between steps.
SIMULATION_STEP_SECONDS = 0 if TESTING else float(env("SIMULATION_STEP_SECONDS", "4"))

# Quotes use real driving distance from OSRM. Off in tests (no internet), and you can switch it off.
ROAD_DISTANCE_ENABLED = not TESTING and env("ROAD_DISTANCE_ENABLED", "true").lower() == "true"
OSRM_URL = env("OSRM_URL", "https://router.project-osrm.org")

# Showcase page (/showcase) with its own demo business and test key. Those only exist while this
# is on. It defaults to on when DEBUG is on; set DEMO_MODE=true on a live server to demo there.
DEMO_MODE = env("DEMO_MODE", "true" if DEBUG else "false").lower() == "true"
# The showcase's demo business. Its data is deleted by "Reset demo", and its API key is refused when DEMO_MODE is off.
SHOWCASE_EMAIL = "showcase-demo@aerrand.dev"
SHOWCASE_SIMULATION_STEP_SECONDS = 0 if TESTING else 2

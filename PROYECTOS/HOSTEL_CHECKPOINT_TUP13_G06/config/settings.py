"""
Configuración de CHECKPOINT (sistema de gestión de un hostel).

Los secretos y lo que cambia según la máquina se leen de variables de entorno,
cargadas desde el archivo .env con python-dotenv (AP/01DJANGOsettings.md, cap23).
Ver .env.example para las variables que hacen falta.
"""

import os
from pathlib import Path

from django.contrib.messages import constants as messages
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

# Seguridad: con corchetes, si falta la clave el proyecto no arranca (AP/01DJANGOsettings.md:30).
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG", "False") == "True"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")


# Aplicaciones: reservas depende de huespedes y habitaciones, nunca al revés.
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "huespedes",
    "habitaciones",
    "reservas",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

# Templates del proyecto en la carpeta templates/ de la raíz, con una subcarpeta por app.
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

WSGI_APPLICATION = "config.wsgi.application"


# Base de datos: SQLite en desarrollo (cap16).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}


AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# Idioma y zona horaria de Argentina (cap15:400-418).
LANGUAGE_CODE = "es-ar"
TIME_ZONE = "America/Argentina/Buenos_Aires"
USE_I18N = True
USE_TZ = True


# Archivos estáticos: un solo static/ en la raíz (CSS propio, logo y favicon).
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Mensajes: messages.error genera la clase alert-error, que Bootstrap no tiene.
# [EXTERNO] (D-23): se traduce a "danger" para que el aviso salga rojo.
MESSAGE_TAGS = {messages.ERROR: "danger"}


# Autenticación del personal (cap21:201-221).
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "reservas:listar_reservas"
LOGOUT_REDIRECT_URL = "habitaciones:portada"

# Los mails de recuperación de contraseña se muestran en la consola (cap21:771).
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

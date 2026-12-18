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

# Carpeta de los datos: base, fotos y archivos privados. Por defecto es la del proyecto.
# Con DJANGO_DATOS se prueba la demo en otra carpeta sin tocar los datos de trabajo (D-72).
DATOS_DIR = Path(os.environ.get("DJANGO_DATOS") or BASE_DIR)

# Seguridad: con corchetes, si falta la clave el proyecto no arranca (AP/01DJANGOsettings.md:30).
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG", "False") == "True"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")


# Aplicaciones: reservas depende de huespedes y habitaciones, y oficina de las tres.
# Nunca al revés: ninguna de las tres conoce a oficina (D-65).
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
    "oficina",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "oficina.historial.RecordarUsuarioMiddleware",  # quién hace cada cambio, para el historial (D-88)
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
                "config.context_processors.contacto",  # mail y WhatsApp en todos los templates (D-64)
                "oficina.context_processors.empleado_actual",  # nombre y puesto en el menú (D-68)
                "oficina.context_processors.actividades",  # la portada las muestra sin importar oficina (D-97)
                "reservas.context_processors.pedidos_nuevos",  # pedidos sin responder, en el menú (D-91)
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Base de datos: SQLite en desarrollo (cap16).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATOS_DIR / "db.sqlite3",
        # [EXTERNO] (D-74): la transacción toma la base al empezar, no al primer guardado.
        # Así dos reservas simultáneas de la misma habitación se atienden de a una.
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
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

# Archivos subidos (fotos de las habitaciones). [EXTERNO] (D-57): ImageField + Pillow.
# En desarrollo los sirve config/urls.py; en producción, el servidor web.
MEDIA_URL = "media/"
MEDIA_ROOT = DATOS_DIR / "media"

# Archivos que no son públicos: los comprobantes de pago (D-69).
# No hay ninguna URL para esta carpeta: los entrega una vista con login.
PRIVADO_ROOT = DATOS_DIR / "privado"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Mensajes: messages.error genera la clase alert-error, que Bootstrap no tiene.
# [EXTERNO] (D-23): se traduce a "danger" para que el aviso salga rojo.
MESSAGE_TAGS = {messages.ERROR: "danger"}


# Autenticación del personal (cap21:201-221).
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "reservas:panel"  # el personal entra al panel "Hoy" (D-61)
LOGOUT_REDIRECT_URL = "reservas:portada"

# Los mails de recuperación de contraseña se muestran en la consola (cap21:771).
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Contacto del hostel (D-64). El visitante no reserva en la página: consulta por
# WhatsApp o mail y el personal carga la reserva. Los valores por defecto son de ejemplo;
# los reales van en el .env. El número va sin "+" ni espacios, como lo pide wa.me.
# Con "or", una variable vacía en el .env también usa el valor de ejemplo (no deja el link roto).
CONTACTO_EMAIL = os.environ.get("CONTACTO_EMAIL") or "hola@checkpoint.example"
CONTACTO_WHATSAPP = os.environ.get("CONTACTO_WHATSAPP") or "5492940000000"

# Dirección ficticia del complejo (D-66). Se muestra en el pie y en la portada.
CONTACTO_DIRECCION = "Costanera del Lago 1250, San Carlos de Bariloche"

# Datos para transferir que se mandan al huésped (ficticios por defecto)
PAGO_ALIAS = os.environ.get("PAGO_ALIAS") or "checkpoint.bariloche"
PAGO_TITULAR = os.environ.get("PAGO_TITULAR") or "Hostel CHECKPOINT"

# Horarios del complejo: los usa el estado de las habitaciones (D-70).
HORA_INGRESO = 14
HORA_EGRESO = 10

# Clave de los usuarios de ejemplo de cargar_demo. Sin clave, o sin DEBUG, no se crean (D-68).
DEMO_CLAVE = os.environ.get("DEMO_CLAVE", "")

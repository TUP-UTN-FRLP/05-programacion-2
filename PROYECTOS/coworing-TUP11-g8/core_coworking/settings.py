"""
Configuración de Django para el proyecto core_coworking.

Arquitectura Monolítica MVT (Model-View-Template) - Programación 2 (UTN FRLP).
"""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    'SECRET_KEY',
    'django-insecure-utn-frlp-prog2-coworking-2026-clave-academica'
)

DEBUG = os.environ.get('DEBUG', 'True').lower() in {'true', '1', 'yes'}

# En desarrollo alcanza con localhost; en producción se definen por entorno
# (ej: ALLOWED_HOSTS="nexowork.com.ar,www.nexowork.com.ar").
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1,[::1]').split(',')
    if host.strip()
]

# Definición de aplicaciones del proyecto segmentadas por dominio de negocio
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Aplicaciones propias del dominio de Coworking
    'base',
    'usuarios',
    'espacios',
    'peticiones',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    # Impide que otro sitio muestre el sistema dentro de un iframe (clickjacking)
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# Orígenes extra aceptados por la protección CSRF (separados por coma), solo si
# el sistema se publica detrás de otro dominio. En desarrollo no hace falta.
CSRF_TRUSTED_ORIGINS = [
    origen.strip()
    for origen in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origen.strip()
]
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
# Fuera de desarrollo las cookies de sesión y CSRF viajan solo por HTTPS
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

ROOT_URLCONF = 'core_coworking.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'core_coworking.wsgi.application'

# Base de datos relacional SQLite3 en directorio raíz
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Modelo de usuario personalizado con jerarquía de 3 niveles (Regla 4 de Cátedra)
AUTH_USER_MODEL = 'usuarios.CustomUser'

# Rutas de redirección para autenticación
LOGIN_URL = 'usuarios:acceso_usuario'
LOGIN_REDIRECT_URL = 'usuarios:redireccion_post_login'
LOGOUT_REDIRECT_URL = 'base:landing'

# Validadores de contraseñas nativos de Django
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internacionalización y localización académica (Argentina)
LANGUAGE_CODE = 'es-ar'
TIME_ZONE = 'America/Argentina/Buenos_Aires'
USE_I18N = True
USE_TZ = True

# Correo electrónico (confirmación de reservas aceptadas, Regla 6 de cátedra).
# Por defecto los correos se imprimen en la consola de `runserver`, sin necesitar
# un servidor SMTP. Para enviarlos de verdad, definir EMAIL_BACKEND como
# 'django.core.mail.backends.smtp.EmailBackend' y las variables EMAIL_HOST,
# EMAIL_PORT, EMAIL_HOST_USER y EMAIL_HOST_PASSWORD en el entorno.
EMAIL_BACKEND = os.environ.get(
    'EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend'
)
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'localhost')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True').lower() in {'true', '1', 'yes'}
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'NexoWork Coworking <no-responder@nexowork.com.ar>')

# Archivos estáticos
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']

# Clave primaria por defecto
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Las pruebas usan un hasher rápido: el hasher por defecto es deliberadamente lento
if 'test' in sys.argv:
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

"""Configuración aislada para ejecutar la suite automatizada localmente."""

from .settings import *  # noqa: F401,F403


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

# Acelera las pruebas sin modificar el comportamiento de autenticación.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

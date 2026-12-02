"""Configuración WSGI para el proyecto core_coworking."""

import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core_coworking.settings')

application = get_wsgi_application()

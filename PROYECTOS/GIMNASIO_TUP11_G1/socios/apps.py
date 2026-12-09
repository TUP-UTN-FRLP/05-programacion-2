from django.apps import AppConfig
from django.db.backends.signals import connection_created

from gimnasio.alfabeto import registrar_orden


class SociosConfig(AppConfig):
    name = 'socios'

    def ready(self):
        connection_created.connect(registrar_orden)

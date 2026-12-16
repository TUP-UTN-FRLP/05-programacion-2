from django.apps import AppConfig
from django.db.backends.signals import connection_created
from django.db.models.signals import post_migrate

from gimnasio.alfabeto import registrar_orden
from gimnasio.roles import crear_roles


class SociosConfig(AppConfig):
    name = 'socios'

    def ready(self):
        connection_created.connect(registrar_orden)
        # Despues de migrar, crea los grupos Staff y Entrenadores
        post_migrate.connect(crear_roles)

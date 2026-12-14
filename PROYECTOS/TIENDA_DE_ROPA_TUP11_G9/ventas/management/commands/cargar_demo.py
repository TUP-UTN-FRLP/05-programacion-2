from django.core.management.base import BaseCommand

from clientes.models import Cliente
from productos.models import Producto


class Command(BaseCommand):
    help = "Carga datos de ejemplo en la base"

    def handle(self, *args, **options):
        productos = [
            ("Remera basica", "S", 1500, 10),
            ("Jean recto", "L", 25000, 12),
            ("Campera puffer", "L", 52000, 3),
            ("Vestido de flores", "XL", 27500, 2),
            ("Camisa", "M", 16000, 0),
            ("Jogging", "S", 17600, 26),
        ]
        for nombre, talle, precio, stock in productos:
            Producto.objects.get_or_create(
                nombre=nombre,
                defaults={"talle": talle, "precio": precio, "stock": stock},
            )

        clientes = [
            ("matias perez", "16345676", "matias@gmail.com"),
            ("ana gomez", "12345678", "ana@gmail.com"),
            ("luis perez", "28999888", "luis@gmail.com"),
        ]
        for nombre, dni, email in clientes:
            Cliente.objects.get_or_create(
                dni=dni,
                defaults={"nombre": nombre, "email": email},
            )

        self.stdout.write("Datos de ejemplo cargados.")
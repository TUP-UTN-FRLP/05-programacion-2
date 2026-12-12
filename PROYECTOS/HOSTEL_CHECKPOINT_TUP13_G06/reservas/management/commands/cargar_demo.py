"""Comando cargar_demo: carga datos de ejemplo del hostel sin duplicar si se repite."""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from habitaciones.models import Comodidad, Habitacion
from huespedes.models import Huesped
from reservas import servicios
from reservas.models import Reserva

COMODIDADES = ["Wifi", "Lockers", "Baño privado", "Aire acondicionado", "Cocina compartida", "Desayuno"]

# numero, camas, precio, descripcion, comodidades, activo
HABITACIONES = [
    (1, 8, "8500.00", "Dormitorio mixto de 8 camas", ["Wifi", "Lockers"], True),
    (2, 6, "10500.00", "Dormitorio mixto de 6 camas", ["Wifi", "Lockers", "Aire acondicionado"], True),
    (3, 4, "13000.00", "Dormitorio de 4 camas con baño", ["Wifi", "Lockers", "Baño privado"], True),
    (4, 4, "13500.00", "Dormitorio femenino de 4 camas", ["Wifi", "Lockers", "Aire acondicionado"], True),
    (5, 2, "26000.00", "Privada con dos camas", ["Wifi", "Baño privado", "Desayuno"], True),
    (6, 2, "28000.00", "Privada con aire acondicionado", ["Wifi", "Baño privado", "Aire acondicionado"], True),
    (7, 1, "35000.00", "Privada individual", ["Wifi", "Baño privado", "Cocina compartida"], True),
    (8, 10, "7500.00", "Dormitorio grande en refacción", ["Wifi"], False),
]

# nombre, documento, país, email, activo
HUESPEDES = [
    ("Lucía Pérez", "AB123456", "Argentina", "lucia.perez@example.com", True),
    ("Martín Gómez", "30123456", "Argentina", "martin.gomez@example.com", True),
    ("Camila Souza", "BR789012", "Brasil", "camila.souza@example.com", True),
    ("Pierre Dubois", "FR456789", "Francia", "pierre.dubois@example.com", True),
    ("Anna Schmidt", "DE345678", "Alemania", "anna.schmidt@example.com", True),
    ("John Smith", "US901234", "Estados Unidos", "john.smith@example.com", True),
    ("Valentina Rojas", "CL567890", "Chile", "valentina.rojas@example.com", True),
    ("Diego Fernández", "UY234567", "Uruguay", "", True),
    ("Sofía Rossi", "IT678901", "Italia", "sofia.rossi@example.com", True),
    ("Tomás Álvarez", "27654321", "Argentina", "", False),
]


class Command(BaseCommand):
    """Carga comodidades, habitaciones, huéspedes y reservas de ejemplo (idempotente)."""

    help = "Carga datos de demostración del hostel. Se puede ejecutar varias veces sin duplicar."

    def handle(self, *args, **options):
        creadas = {"comodidades": 0, "habitaciones": 0, "huespedes": 0, "reservas": 0}

        comodidades = {}
        for nombre in COMODIDADES:
            obj = Comodidad.objects.filter(nombre=nombre).first()
            if obj is None:
                obj = Comodidad(nombre=nombre)
                obj.full_clean()
                obj.save()
                creadas["comodidades"] += 1
            comodidades[nombre] = obj

        habitaciones = {}
        for numero, camas, precio, descripcion, nombres, activo in HABITACIONES:
            obj = Habitacion.objects.filter(numero=numero).first()
            if obj is None:
                obj = Habitacion(numero=numero, camas=camas, precio_noche=Decimal(precio),
                                 descripcion=descripcion, activo=activo)
                obj.full_clean()
                obj.save()
                obj.comodidades.set([comodidades[n] for n in nombres])
                creadas["habitaciones"] += 1
            habitaciones[numero] = obj

        huespedes = {}
        for nombre, documento, pais, email, activo in HUESPEDES:
            obj = Huesped.objects.filter(documento=documento).first()
            if obj is None:
                obj = Huesped(nombre=nombre, documento=documento, pais=pais,
                              email=email, activo=activo)
                obj.full_clean()
                obj.save()
                creadas["huespedes"] += 1
            huespedes[documento] = obj

        # Las reservas se crean solo si no hay ninguna: así dos corridas no las duplican.
        if not Reserva.objects.exists():
            creadas["reservas"] = self._crear_reservas(huespedes, habitaciones)

        self.stdout.write(self.style.SUCCESS(
            "Demo cargada: {comodidades} comodidades, {habitaciones} habitaciones, "
            "{huespedes} huéspedes y {reservas} reservas nuevas.".format(**creadas)
        ))

    def _crear_reservas(self, huespedes, habitaciones):
        """Crea reservas con fechas relativas a hoy, siempre vía servicios.crear_reserva."""
        hoy = timezone.localdate()

        def dia(n):
            return hoy + timedelta(days=n)

        # huésped, habitación, ingreso, egreso, personas
        planes = [
            ("AB123456", 3, dia(0), dia(3), 2),    # en curso (ingreso hoy)
            ("BR789012", 1, dia(0), dia(2), 1),    # en curso
            ("FR456789", 5, dia(5), dia(9), 2),
            ("DE345678", 2, dia(7), dia(12), 4),
            ("US901234", 6, dia(10), dia(14), 2),
            ("CL567890", 7, dia(3), dia(6), 1),
            ("30123456", 4, dia(15), dia(20), 3),
        ]
        cantidad = 0
        for documento, numero, ingreso, egreso, personas in planes:
            servicios.crear_reserva(huespedes[documento], habitaciones[numero],
                                    ingreso, egreso, personas)
            cantidad += 1

        # Una cancelada: se crea normal y se cancela (libera las fechas).
        cancelada = servicios.crear_reserva(huespedes["UY234567"], habitaciones[5],
                                            dia(20), dia(23), 2)
        cancelada.cancelar()
        return cantidad + 1

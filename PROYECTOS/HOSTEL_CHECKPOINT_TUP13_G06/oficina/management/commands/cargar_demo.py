"""Comando cargar_demo: hostel de Bariloche con 22 habitaciones y 68 plazas, sin duplicar si se repite.

Las fotos de ejemplo están en static/img/fotos/habitaciones/<clave>/N.jpg y se copian
una sola vez por clave a media/habitaciones/ (las habitaciones de la misma clave las comparten).
Todos los nombres, mails y teléfonos son ficticios.
"""
import shutil
from contextlib import nullcontext
from datetime import date, datetime, time, timedelta
from io import BytesIO
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw

from habitaciones.models import Comodidad, FotoHabitacion, Habitacion, Temporada
from habitaciones.precios import redondear
from huespedes.models import Huesped
from oficina import servicios as servicios_oficina
from oficina.historial import actuando_como
from oficina.models import Actividad, CierreCaja, Empleado, FechaEspecial, Gasto, PaginaWeb, Promocion
from oficina.permisos import GRUPO_DUENIO, GRUPO_RECEPCION, crear_grupos
from reservas import eventos, servicios
from reservas.models import Evento, Pago, Pedido, Resena, Reserva

CARPETA_FOTOS = settings.BASE_DIR / "static" / "img" / "fotos" / "habitaciones"

# nombre, ícono (Bootstrap Icons)
COMODIDADES = [
    ("Wi-Fi por fibra", "bi-wifi"),
    ("Desayuno regional", "bi-cup-hot"),
    ("Parrilla y quincho", "bi-fire"),
    ("Calefacción central", "bi-thermometer-sun"),
    ("Baño privado", "bi-droplet"),
    ("Lockers", "bi-lock"),
    ("Vista al lago", "bi-water"),
    ("Estacionamiento", "bi-car-front"),
    ("Ropa de cama y toallas", "bi-house-heart"),
    ("Guardaesquíes", "bi-snow"),
    ("Cocina compartida", "bi-people"),
    ("Smart TV", "bi-tv"),
    ("Escritorio", "bi-laptop"),
    ("Cuna disponible", "bi-check2-circle"),
    ("Vista a la montaña", "bi-tree"),
    ("Fogón", "bi-fire"),
]

# nombre, teléfono, en cuántos días llega, noches, personas, mensaje
PEDIDOS = [
    ("Florencia Acuña", "2944550181", 9, 3, 2, "Llegamos en auto cerca de las 18."),
    ("Tomás Iriarte", "1155550182", 20, 5, 4, "¿Tienen lugar para guardar esquíes?"),
]

# clave -> camas, capacidad, precio, título, texto, comodidades
TIPOS = {
    "individual": (1, 1, "48000.00", "Individual con vista a la montaña",
                   "Una cama, escritorio y calma para viajar solo o trabajar unos días frente al cerro.",
                   ["Wi-Fi por fibra", "Calefacción central", "Baño privado", "Ropa de cama y toallas",
                    "Escritorio", "Desayuno regional", "Vista a la montaña"]),
    "matrimonial": (1, 2, "78000.00", "Matrimonial con desayuno regional",
                    "Cama matrimonial, baño privado y desayuno con dulces y panes de la zona.",
                    ["Wi-Fi por fibra", "Calefacción central", "Baño privado", "Ropa de cama y toallas",
                     "Desayuno regional", "Smart TV"]),
    "matrimonial_lago": (1, 2, "95000.00", "Matrimonial con vista al lago",
                         "Ventanal al Nahuel Huapi, cama matrimonial y la mejor luz de la tarde.",
                         ["Wi-Fi por fibra", "Calefacción central", "Baño privado", "Ropa de cama y toallas",
                          "Vista al lago", "Smart TV", "Escritorio", "Desayuno regional"]),
    "doble_matrimonial": (2, 4, "128000.00", "Doble matrimonial para familias",
                          "Dos camas matrimoniales y espacio de sobra para cuatro, con cuna si hace falta.",
                          ["Wi-Fi por fibra", "Calefacción central", "Baño privado", "Ropa de cama y toallas",
                           "Smart TV", "Desayuno regional", "Cuna disponible", "Vista a la montaña",
                           "Estacionamiento"]),
    "cuadruple": (4, 4, "112000.00", "Cuádruple con lockers y guardaesquíes",
                  "Cuatro camas, baño propio y lugar para dejar las tablas: pensada para grupos de amigos.",
                  ["Wi-Fi por fibra", "Calefacción central", "Baño privado", "Ropa de cama y toallas",
                   "Lockers", "Guardaesquíes", "Parrilla y quincho"]),
    "familiar": (5, 6, "165000.00", "Familiar de cinco camas",
                 "Un cuarto grande para toda la familia, con cuna, Smart TV y acceso al fogón.",
                 ["Wi-Fi por fibra", "Calefacción central", "Baño privado", "Ropa de cama y toallas",
                  "Cuna disponible", "Smart TV", "Desayuno regional", "Estacionamiento",
                  "Parrilla y quincho", "Fogón"]),
    "compartida": (6, 6, "138000.00", "Habitación compartida de seis camas",
                   "Seis camas en cuchetas, lockers y cocina compartida; se reserva entera para el grupo.",
                   ["Wi-Fi por fibra", "Calefacción central", "Lockers", "Ropa de cama y toallas",
                    "Guardaesquíes", "Cocina compartida", "Parrilla y quincho", "Fogón"]),
}

# Qué fotos de cada clave sirven de portada. Se van turnando, así dos habitaciones
# del mismo tipo no muestran siempre la misma foto. Las que no están usan la primera.
PORTADAS = {
    "matrimonial": [0, 1, 2],
    "matrimonial_lago": [0, 2],
    "doble_matrimonial": [0, 1],
    "cuadruple": [0, 1, 2],
    "familiar": [0, 1],
    "compartida": [0, 1],
}

# número, clave, variante corta de la descripción, comodidades extra
HABITACIONES = [
    (101, "individual", "Da al frente de la casa.", []),
    (102, "individual", "Está cerca de la recepción.", []),
    (103, "individual", "Tiene el jardín justo abajo de la ventana.", []),
    (104, "individual", "Es la más silenciosa del primer piso.", []),
    (105, "matrimonial", "Da al jardín.", []),
    (106, "matrimonial", "Tiene ventana al este.", []),
    (107, "matrimonial", "Está junto a la escalera de madera.", []),
    (108, "matrimonial", "Es la más cálida del pasillo.", []),
    (201, "matrimonial_lago", "Vista de frente al lago.", []),
    (202, "matrimonial_lago", "Balcón chico con sillas.", []),
    (203, "matrimonial_lago", "Amanece con sol directo.", []),
    (204, "matrimonial_lago", "La más tranquila del segundo piso.", []),
    (205, "doble_matrimonial", "Tiene sillón de lectura junto a la ventana.", []),
    (206, "doble_matrimonial", "Tiene mesa para cuatro.", []),
    (207, "doble_matrimonial", "Ideal para venir con chicos.", []),
    (208, "cuadruple", "Está cerca del guardaesquíes.", []),
    (301, "cuadruple", "Con techo de madera a la vista.", []),
    (302, "cuadruple", "Tiene ventana a la montaña.", []),
    (303, "familiar", "Con vista al lago desde las camas.", ["Vista al lago"]),
    (304, "familiar", "Está al fondo del pasillo.", []),
    (305, "compartida", "Con cocina compartida en el mismo piso.", []),
    (306, "compartida", "Con ventana a la montaña.", []),
]

# clave de huésped, nombre, documento, país, teléfono, mail, alergias, activo
HUESPEDES = [
    ("lucia", "Lucía Pérez", "30123456", "Argentina", "+5492944550101", "lucia.perez@example.com", "", True),
    ("martin", "Martín Gómez", "28456789", "Argentina", "+5491155550102", "martin.gomez@example.com", "", True),
    ("camila", "Camila Souza", "BR789012", "Brasil", "+5511955550103", "camila.souza@example.com", "", True),
    ("pierre", "Pierre Dubois", "FR456789", "Francia", "", "pierre.dubois@example.com", "", True),
    ("anna", "Anna Schmidt", "DE345678", "Alemania", "", "anna.schmidt@example.com", "Celíaca", True),
    ("john", "John Smith", "US901234", "Estados Unidos", "", "john.smith@example.com", "", True),
    ("valentina", "Valentina Rojas", "CL567890", "Chile", "+56955550104", "valentina.rojas@example.com", "", True),
    ("diego", "Diego Fernández", "UY234567", "Uruguay", "+59899550105", "", "", True),
    ("sofia", "Sofía Rossi", "IT678901", "Italia", "", "sofia.rossi@example.com", "", True),
    ("tomas", "Tomás Álvarez", "27654321", "Argentina", "", "", "", False),
    ("joaquin", "Joaquín Méndez", "35123987", "Argentina", "+5492984550106", "joaquin.mendez@example.com",
     "Maní y nueces", True),
    ("akira", "Akira Tanaka", "JP246810", "Japón", "", "akira.tanaka@example.com", "", True),
    ("mariana", "Mariana Costa", "PT135792", "Portugal", "", "mariana.costa@example.com", "", True),
    ("emma", "Emma Wilson", "GB864209", "Reino Unido", "", "emma.wilson@example.com", "", True),
    ("nicolas", "Nicolás Herrera", "CO572839", "Colombia", "", "", "Sin lactosa", True),
    ("ana", "Ana Lima", "BR246135", "Brasil", "+5521955550107", "ana.lima@example.com", "", True),
    ("florencia", "Florencia Ibarra", "33987654", "Argentina", "+5491155550108", "florencia.ibarra@example.com", "", True),
    ("bruno", "Bruno Acosta", "UY998877", "Uruguay", "", "bruno.acosta@example.com", "", True),
    ("rocio", "Rocío Navarro", "", "", "+5492944550109", "", "", True),   # solo nombre y WhatsApp
    ("ignacio", "Ignacio Villalba", "", "", "+5492944550110", "", "", True),  # solo nombre y WhatsApp
]

# Reservas nuevas (ingresan hoy o después): pasan por servicios.crear_reserva.
# huésped, habitación, días desde hoy (ingreso, egreso), personas
RESERVAS_NUEVAS = [
    ("rocio", 103, 0, 3, 1),        # llegan hoy
    ("florencia", 202, 0, 4, 2),
    ("ignacio", 102, 1, 3, 1),
    ("martin", 107, 2, 5, 2),
    ("camila", 204, 3, 6, 2),
    ("akira", 301, 4, 7, 4),
    ("anna", 103, 5, 8, 1),
    ("john", 202, 6, 9, 2),
    ("pierre", 207, 7, 12, 4),
    ("emma", 305, 8, 11, 6),
    ("bruno", 304, 10, 14, 5),
    ("ana", 201, 20, 23, 2),
]

# Historial: estadías que ya empezaron (ingreso en el pasado). Mismos datos.
# Las primeras 9 duermen acá esta noche; las 3 siguientes se van hoy; el resto ya terminó.
HISTORIAL = [
    ("lucia", 101, -2, 1, 1),
    ("sofia", 105, -1, 2, 2),
    ("joaquin", 108, -3, 2, 2),
    ("valentina", 201, -2, 1, 2),
    ("nicolas", 205, -1, 3, 4),
    ("mariana", 207, -4, 1, 3),
    ("diego", 208, -1, 2, 4),
    ("camila", 303, -2, 2, 5),
    ("bruno", 305, -1, 3, 4),
    ("emma", 102, -3, 0, 1),
    ("akira", 204, -2, 0, 2),
    ("pierre", 301, -4, 0, 3),
    ("john", 104, -12, -9, 1),
    ("ana", 106, -10, -7, 2),
    ("camila", 203, -15, -11, 2),
    ("martin", 206, -8, -5, 4),
    ("lucia", 302, -20, -14, 4),
    ("anna", 304, -9, -6, 6),
    ("sofia", 306, -6, -3, 6),
]

# Estadías ya terminadas desde que abrió la temporada: dan plata cobrada a los meses anteriores,
# para que "Este año" y "Mes pasado" en Números cierren con los sueldos de esas fechas.
DIAS_DE_TEMPORADA = 75
ESTADIAS_ANTERIORES = 28

# Esperando el pago: huésped, habitación, días desde hoy (ingreso, egreso), personas, horas de plazo
RESERVAS_EN_ESPERA = [
    ("lucia", 106, 12, 15, 2, 24),
    ("valentina", 203, 9, 11, 2, 2),
]
# Una más, con el plazo ya vencido: se ve el botón "Recuperar"
RESERVA_VENCIDA = ("joaquin", 208, 6, 9, 3)

# Cómo pagó cada uno: se van turnando
FORMAS_DE_PAGO = [Reserva.TRANSFERENCIA, Reserva.EFECTIVO, Reserva.TRANSFERENCIA]

# dni, nombre, puesto, sueldo, ART, póliza, usuario, ya no trabaja
EMPLEADOS = [
    ("20111222", "Raúl Echeverría", Empleado.DUENIO, "0", "Andina ART", "AND-0001", "duenio", False),
    ("33222111", "Paula Quiroga", Empleado.RECEPCION, "1100000", "Andina ART", "AND-0102", "recepcion", False),
    ("36333444", "Gonzalo Peralta", Empleado.RECEPCION, "1050000", "Andina ART", "AND-0103", "", False),
    ("29444555", "Marta Díaz", Empleado.LIMPIEZA, "900000", "Andina ART", "AND-0104", "", False),
    ("38555666", "Celeste Molina", Empleado.LIMPIEZA, "850000", "Andina ART", "AND-0105", "", True),
    ("27666777", "Héctor Sandoval", Empleado.MANTENIMIENTO, "1200000", "Andina ART", "AND-0106", "", False),
]

USUARIOS_DEMO = [("duenio", GRUPO_DUENIO), ("recepcion", GRUPO_RECEPCION)]

CATEGORIAS_DE_GASTO = ["Supermercado", "Luz y gas", "Mantenimiento", "Lavandería", "Impuestos"]

# día del mes, categoría, detalle, monto, anulado (si el día no llegó todavía, se usa hoy)
GASTOS_ESTE_MES = [
    (1, "Impuestos", "Monotributo y tasas municipales", "185000", False),
    (2, "Luz y gas", "Gas natural", "320000", False),
    (3, "Supermercado", "Compra del mes: desayunos y limpieza", "540000", False),
    (5, "Mantenimiento", "Arreglo de la calefacción", "260000", False),
    (7, "Lavandería", "Lavado de sábanas y toallas", "210000", False),
    (9, "Supermercado", "Frutas, verduras y fiambres", "175000", False),
    (12, "Luz y gas", "Factura de luz", "280000", False),
]
GASTOS_MES_PASADO = [
    (2, "Impuestos", "Ingresos brutos", "210000", False),
    (4, "Luz y gas", "Factura de luz", "295000", False),
    (6, "Supermercado", "Compra del mes", "510000", False),
    (10, "Mantenimiento", "Pintura de pasillos", "340000", False),
    (14, "Lavandería", "Lavado de ropa blanca", "190000", False),
    (18, "Supermercado", "Reposición de desayunos", "160000", False),
    (22, "Mantenimiento", "Cambio de cerradura (se cargó dos veces)", "85000", True),
]
# nombre, descripción, en cuántos días, hora, lugar, precio por persona (0 = incluida), se repite cada semana
ACTIVIDADES = [
    ("Noche de pizza", "Amasamos entre todos y cada uno arma la suya. Hay opción sin gluten si avisás antes.",
     0, time(21, 0), "Quincho", "0", True),
    ("Mate y tortas fritas", "La merienda del hostel, para conocer a quienes recién llegan.",
     1, time(17, 30), "Comedor", "0", True),
    ("Noche de sushi", "Aprendés a armar los rolls y después los comemos. Incluye una bebida.",
     1, time(20, 30), "Cocina compartida", "18000", True),
    ("Caminata al mirador", "Dos horas de sendero fácil con vista al lago. Llevá agua y calzado cómodo.",
     2, time(10, 0), "Recepción", "0", True),
    ("Trivia y cerveza artesanal", "Equipos mezclados, preguntas de viajes y premio. Incluye la primera pinta.",
     2, time(21, 30), "Sala común", "8000", True),
    ("Asado de bienvenida", "Carne, verduras a la parrilla y ensaladas. Hay menú vegetariano.",
     3, time(21, 0), "Quincho", "22000", True),
    ("Yoga frente al lago", "Una hora para estirar antes del desayuno. Los mats los ponemos nosotros.",
     4, time(8, 0), "Jardín", "0", True),
    ("Noche de juegos de mesa", "Truco, ajedrez y cartas. Si no sabés jugar al truco, te enseñamos.",
     4, time(21, 0), "Sala común", "0", True),
    ("Fogón y guitarra", "Ronda junto al fuego con chocolate caliente. Traé tu instrumento.",
     5, time(22, 0), "Patio del hostel", "0", True),
    ("Cine con pochoclo", "La película se vota esa tarde en la pizarra de recepción.",
     6, time(21, 30), "Sala común", "0", True),
    ("Paseo en kayak", "Dos horas con guía. Bote, remo y chaleco incluidos. Para quienes saben nadar.",
     3, time(9, 30), "Muelle del lago", "38000", False),
    ("Circuito Chico en bici", "Salimos en grupo. Incluye bicicleta, casco y una vianda.",
     5, time(10, 0), "Recepción", "29000", False),
    ("Taller de chocolate", "Hacés tu propia tableta y te la llevás.",
     8, time(17, 0), "Comedor", "15000", False),
    ("Salida de rafting", "Excursión de día entero con traslado, equipo y almuerzo.",
     10, time(8, 0), "Recepción", "95000", False),
]
# Un evento para ver el circuito: 26 personas en varias habitaciones, con una parte de los nombres cargada
EVENTO = {
    "nombre": "Cumpleaños de 50 de Marcela", "en_dias": 40, "noches": 2, "personas": 26,
    "titular": ("Marcela Ocampo", "2944550190", "24567890", "Argentina"),
}
INVITADOS = [
    ("Jorge Ocampo", "23111222"), ("Delfina Ocampo", "45222333"), ("Bautista Ocampo", "47333444"),
    ("Silvia Roldán", "22444555"), ("Hernán Roldán", "21555666"), ("Mora Roldán", ""),
    ("Gabriela Funes", "25666777"), ("Andrés Funes", "24777888"), ("Olivia Funes", ""),
    ("Patricia Leiva", "26888999"), ("Ramiro Leiva", "27999000"), ("Elsa Ocampo", "10111213"),
]

# título, qué incluye, (mes, día) de llegada y noches
FECHAS_ESPECIALES = [
    ("Pasá la Navidad con nosotros", "Cena del 24 con mesa larga, brindis a las 12 y desayuno especial el 25.", (12, 23), 3),
    ("Año Nuevo en la montaña", "Asado, fogón y brindis bajo las estrellas. Incluye el desayuno tardío del 1.", (12, 30), 3),
]

# puntaje, texto, estado (una por estadía anterior, de la más nueva a la más vieja)
OPINIONES = [
    (5, "Dormimos bárbaro y el desayuno es abundante. La vista al lago vale el viaje.", Resena.NUEVA),
    (5, "Nos recibieron tarde y con una sonrisa. La habitación estaba impecable.", Resena.PUBLICADA),
    (4, "Muy buena ubicación. El agua caliente tardaba un poco a la mañana.", Resena.PUBLICADA),
    (5, "Fuimos en familia y entramos todos cómodos. El fogón, lo mejor.", Resena.PUBLICADA),
    (4, "Cocina completa y buena onda. Volvería en invierno.", Resena.PUBLICADA),
    (3, "Texto repetido por error.", Resena.OCULTA),
]
# dni, día del mes pasado, sueldo nuevo
AUMENTO_DE_SUELDO = ("33222111", 15, "1250000")


class Command(BaseCommand):
    """Carga habitaciones con fotos, huéspedes, reservas, temporadas y personal de ejemplo (idempotente)."""

    help = "Carga datos de demostración del hostel. Se puede ejecutar varias veces sin duplicar."

    def handle(self, *args, **options):
        creadas = {"comodidades": 0, "habitaciones": 0, "huespedes": 0, "reservas": 0,
                   "temporadas": 0, "empleados": 0, "gastos": 0}
        crear_grupos()

        comodidades = {}
        for nombre, icono in COMODIDADES:
            obj = Comodidad.objects.filter(nombre=nombre).first()
            if obj is None:
                obj = Comodidad(nombre=nombre, icono=icono)
                obj.full_clean()
                obj.save()
                creadas["comodidades"] += 1
            comodidades[nombre] = obj

        habitaciones = self._cargar_habitaciones(comodidades, creadas)

        huespedes = {}
        for clave, nombre, documento, pais, telefono, email, alergias, activo in HUESPEDES:
            if documento:
                obj = Huesped.objects.filter(documento=documento).first()
            else:
                obj = Huesped.objects.filter(nombre=nombre, telefono=telefono).first()
            if obj is None:
                obj = Huesped(nombre=nombre, documento=documento or None, pais=pais, telefono=telefono,
                              email=email, tiene_alergias=bool(alergias), alergias=alergias, activo=activo)
                obj.full_clean()
                obj.save()
                creadas["huespedes"] += 1
            huespedes[clave] = obj

        # Las reservas se crean solo si no hay ninguna: así dos corridas no las duplican.
        if not Reserva.objects.exists():
            creadas["reservas"] = self._crear_reservas(huespedes, habitaciones)

        self._cargar_temporadas(creadas)
        if not Pedido.objects.exists():
            self._crear_pedidos()  # después de las temporadas: el pedido muestra el precio de esas fechas
        empleados = self._cargar_empleados(creadas)
        self._cargar_usuarios(empleados)
        self._cargar_gastos(creadas)
        self._cargar_actividades()
        self._cargar_promocion()
        self._cargar_opiniones()
        self._cargar_evento()
        self._cargar_pagina()
        self._cargar_cierre()

        self.stdout.write(self.style.SUCCESS(
            "Demo cargada: {comodidades} comodidades, {habitaciones} habitaciones, {huespedes} huéspedes, "
            "{reservas} reservas, {temporadas} temporadas, {empleados} empleados y {gastos} gastos nuevos.".format(**creadas)
        ))

    def _fotos_de(self, clave):
        """Copia (una vez) las fotos de la clave a media/ y devuelve sus nombres, en orden."""
        origen = CARPETA_FOTOS / clave
        if not origen.is_dir():
            return None
        nombres = []
        for archivo in sorted(origen.glob("*.jpg")):
            relativo = f"habitaciones/{clave}_{archivo.name}"
            destino = Path(settings.MEDIA_ROOT) / relativo
            if not destino.exists():
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(archivo, destino)
            nombres.append(relativo)
        return nombres

    def _cargar_habitaciones(self, comodidades, creadas):
        """Crea las 22 habitaciones con sus fotos (principal + galería) y comodidades."""
        fotos = {}
        for clave in TIPOS:
            fotos[clave] = self._fotos_de(clave)
            if not fotos[clave]:
                self.stdout.write(self.style.WARNING(
                    f"Sin fotos para '{clave}' (static/img/fotos/habitaciones/{clave}/): se carga sin foto."))

        habitaciones = {}
        for numero, clave, variante, extra in HABITACIONES:
            camas, capacidad, precio, titulo, texto, nombres = TIPOS[clave]
            obj = Habitacion.objects.filter(numero=numero).first()
            if obj is None:
                obj = Habitacion(numero=numero, camas=camas, capacidad=capacidad,
                                 precio_noche=Decimal(precio), activo=True,
                                 descripcion=f"{titulo}\n{texto} {variante}")
                galeria = list(fotos[clave] or [])
                if galeria:
                    turnos = PORTADAS.get(clave, [0])
                    turno = turnos[numero % len(turnos)]
                    obj.foto = galeria.pop(turno if turno < len(galeria) else 0)
                obj.full_clean()
                obj.save()
                obj.comodidades.set([comodidades[n] for n in nombres + extra])
                for orden, nombre_foto in enumerate(galeria, start=2):
                    FotoHabitacion.objects.create(habitacion=obj, foto=nombre_foto, orden=orden)
                creadas["habitaciones"] += 1
            habitaciones[numero] = obj
        return habitaciones

    def _cargar_temporadas(self, creadas):
        """La próxima (o actual) temporada de cada tipo y un fin de semana largo futuro."""
        hoy = timezone.localdate()

        def proxima(mes_desde, dia_desde, mes_hasta, dia_hasta):
            # Si la de este año ya terminó, se carga la del año que viene.
            anio = hoy.year if date(hoy.year, mes_hasta, dia_hasta) >= hoy else hoy.year + 1
            return date(anio, mes_desde, dia_desde), date(anio, mes_hasta, dia_hasta)

        lista = [
            ("Temporada alta de verano", *proxima(1, 1, 2, 28), 25),
            ("Temporada de invierno", *proxima(7, 1, 7, 31), 40),
            ("Temporada baja", *proxima(5, 1, 5, 31), -15),
            ("Fin de semana largo", hoy + timedelta(days=30), hoy + timedelta(days=33), 20),
        ]
        for nombre, desde, hasta, ajuste in lista:
            if not Temporada.objects.filter(nombre=nombre).exists():  # por nombre: las fechas cambian según el día
                temporada = Temporada(nombre=nombre, desde=desde, hasta=hasta, ajuste=ajuste)
                temporada.full_clean()
                temporada.save()
                creadas["temporadas"] += 1

    def _cargar_empleados(self, creadas):
        """6 empleados ficticios, desde que abrió la temporada; uno dado de baja el mes pasado."""
        hoy = timezone.localdate()
        ingreso = hoy - timedelta(days=DIAS_DE_TEMPORADA)
        empleados = {}
        for dni, nombre, puesto, sueldo, art, poliza, usuario, baja in EMPLEADOS:
            obj = Empleado.objects.filter(dni=dni).first()
            if obj is None:
                obj = Empleado(
                    nombre=nombre, dni=dni, puesto=puesto, sueldo_mensual=Decimal(sueldo),
                    fecha_ingreso=ingreso, art=art, poliza=poliza, activo=not baja,
                    fecha_egreso=(hoy.replace(day=1) - timedelta(days=5)) if baja else None,
                )
                obj.full_clean()
                obj.save()
                creadas["empleados"] += 1
            if usuario:
                empleados[usuario] = obj
        return empleados

    def _cargar_usuarios(self, empleados):
        """Usuarios duenio y recepcion, solo con DEBUG y DEMO_CLAVE. Nunca se muestra la clave."""
        if not (settings.DEBUG and settings.DEMO_CLAVE):
            self.stdout.write(
                "Usuarios de ejemplo no creados: necesitan DJANGO_DEBUG=True y DEMO_CLAVE en el .env. "
                "O creá uno a mano con: python manage.py createsuperuser")
            return
        Usuario = get_user_model()
        for nombre_usuario, grupo in USUARIOS_DEMO:
            usuario = Usuario.objects.filter(username=nombre_usuario).first()
            if usuario is None:  # si ya existe, no se le toca la clave
                usuario = Usuario.objects.create_user(
                    username=nombre_usuario, password=settings.DEMO_CLAVE,
                    email=f"{nombre_usuario}@example.com")
            usuario.groups.add(Group.objects.get(name=grupo))
            empleado = empleados.get(nombre_usuario)
            if empleado and empleado.usuario_id is None:
                empleado.usuario = usuario
                empleado.save()
        self.stdout.write("Usuarios de ejemplo listos: duenio y recepcion (la clave es DEMO_CLAVE).")

    def _cargar_gastos(self, creadas):
        """Categorías, gastos de este mes y del anterior (uno anulado) y un aumento de sueldo.

        Si existe el usuario duenio, una parte se carga "a su nombre" para que el Historial tenga ejemplos.
        """
        hoy = timezone.localdate()
        ultimo_pasado = hoy.replace(day=1) - timedelta(days=1)
        categorias = {nombre: servicios_oficina.categoria_para(nombre) for nombre in CATEGORIAS_DE_GASTO}
        duenio = get_user_model().objects.filter(username="duenio").first()

        def como_duenio(activar):
            return actuando_como(duenio) if duenio and activar else nullcontext()

        if not Gasto.objects.exists():
            este = [(hoy.replace(day=min(d, hoy.day)), *resto) for d, *resto in GASTOS_ESTE_MES]
            pasado = [(ultimo_pasado.replace(day=min(d, ultimo_pasado.day)), *resto) for d, *resto in GASTOS_MES_PASADO]
            for numero, (dia, categoria, detalle, monto, anulado) in enumerate(pasado + este):
                with como_duenio(numero % 2 == 0 or anulado):
                    gasto = Gasto(fecha=dia, categoria=categorias[categoria], detalle=detalle, monto=Decimal(monto))
                    gasto.full_clean()
                    gasto.save()
                    if anulado:
                        gasto.anular()
                creadas["gastos"] += 1

        dni, dia_del_mes, sueldo = AUMENTO_DE_SUELDO
        empleado = Empleado.objects.filter(dni=dni, activo=True).first()
        if empleado and not empleado.cambios_sueldo.exists():
            desde = ultimo_pasado.replace(day=min(dia_del_mes, ultimo_pasado.day))
            with como_duenio(True):
                servicios_oficina.cambiar_sueldo(empleado, Decimal(sueldo), desde)

    def _cargar_actividades(self):
        """Las actividades de ejemplo: unas incluidas en la estadía y otras con precio (D-97, D-113)."""
        if Actividad.objects.exists():
            return
        hoy = timezone.localdate()
        for nombre, descripcion, en_dias, hora, lugar, precio, semanal in ACTIVIDADES:
            actividad = Actividad(nombre=nombre, descripcion=descripcion, dia=hoy + timedelta(days=en_dias),
                                  hora=hora, lugar=lugar, precio=Decimal(precio), semanal=semanal)
            actividad.full_clean()
            actividad.save()

    def _cargar_promocion(self):
        """Una promoción de una semana, en la primera fecha de acá a tres meses donde entre (D-114)."""
        if Promocion.objects.exists():
            return
        hoy = timezone.localdate()
        for en_dias in range(21, 91, 7):
            desde = hoy + timedelta(days=en_dias)
            try:
                servicios_oficina.crear_promocion(Promocion(
                    nombre="Semana de lago y montaña", descuento=15, desde=desde, hasta=desde + timedelta(days=6),
                    mensaje="Te extrañamos: volvé a desayunar mirando el lago."))
            except ValidationError:  # cruza un cambio de temporada: se prueba la semana siguiente
                continue
            return

    def _cargar_opiniones(self):
        """Seis opiniones de ejemplo, cada una sobre una estadía terminada (D-96)."""
        if Resena.objects.exists():
            return
        terminadas = Reserva.objects.filter(
            estado=Reserva.CONFIRMADA, egreso__lt=timezone.localdate(),
        ).select_related("huesped").order_by("-egreso", "pk")
        for reserva, (puntaje, texto, estado) in zip(terminadas, OPINIONES):
            resena = servicios.crear_resena(reserva, {
                "nombre": reserva.huesped.nombre.split()[0], "puntaje": puntaje, "texto": texto})
            if estado != Resena.NUEVA:
                servicios.revisar_opinion(resena, estado)

    def _cargar_evento(self):
        """Un cumpleaños de 26 personas, con la opción más barata y la seña pagada (D-116)."""
        if Evento.objects.exists():
            return
        ingreso = timezone.localdate() + timedelta(days=EVENTO["en_dias"])
        egreso = ingreso + timedelta(days=EVENTO["noches"])
        opciones = eventos.opciones_para_evento(ingreso, egreso, EVENTO["personas"])
        if not opciones:
            return
        nombre, telefono, documento, pais = EVENTO["titular"]
        evento = eventos.crear_evento(
            {
                "nombre": nombre, "telefono": telefono, "documento": documento, "pais": pais,
                "forma_pago": Reserva.TRANSFERENCIA, "pago": "ahora", "monto": redondear(opciones[0]["total"] * 30 / 100),
                "acompanantes": [{"nombre": n, "documento": d} for n, d in INVITADOS],
            },
            EVENTO["nombre"], ingreso, egreso, EVENTO["personas"],
            [fila["habitacion"].pk for fila in opciones[0]["filas"]],
        )
        self.stdout.write(f"Evento de ejemplo: {evento}.")

    def _cargar_pagina(self):
        """La temática de la portada según la época del año, y las invitaciones para las fiestas (D-119)."""
        hoy = timezone.localdate()
        if not PaginaWeb.objects.exists():
            navidad = date(hoy.year, 12, 26)
            tema = {1: "verano", 2: "verano", 3: "verano", 4: "otonio", 5: "otonio", 6: "invierno", 7: "invierno",
                    8: "invierno", 9: "invierno", 12: "verano"}.get(hoy.month, "siempre")
            es_navidad = hoy.month == 12 and hoy <= navidad
            pagina = PaginaWeb(tema="navidad" if es_navidad else tema, hasta=navidad if es_navidad else None)
            pagina.full_clean()
            pagina.save()
        if not FechaEspecial.objects.exists():
            for titulo, texto, (mes, dia), noches in FECHAS_ESPECIALES:
                ingreso = date(hoy.year, mes, dia)
                if ingreso < hoy:
                    ingreso = date(hoy.year + 1, mes, dia)
                fecha = FechaEspecial(titulo=titulo, texto=texto, ingreso=ingreso, egreso=ingreso + timedelta(days=noches))
                fecha.full_clean()
                fecha.save()

    def _cargar_cierre(self):
        """La caja de ayer, ya cerrada: la de hoy queda abierta con lo que entró hoy (D-120)."""
        if CierreCaja.objects.exists():
            return
        hoy = timezone.localdate()
        ayer = [
            timezone.make_aware(datetime.combine(hoy - timedelta(days=1), hora)) for hora in (time.min, time(22, 0))
        ]
        efectivo = sum(
            (p.monto for p in Pago.objects.filter(medio=Reserva.EFECTIVO, creado__range=ayer)), Decimal("0"),
        )
        cierre = CierreCaja(desde=ayer[0], esperado=efectivo, contado=efectivo, quien="Paula Quiroga")
        cierre.full_clean()
        cierre.save()
        cierre.creado = ayer[1]  # auto_now_add pone la hora de ahora: se corrige después
        cierre.save()

    def _crear_pedidos(self):
        """Dos pedidos de la página sin responder, para ver el circuito en "Hoy" (D-90)."""
        hoy = timezone.localdate()
        for nombre, telefono, en_dias, noches, personas, mensaje in PEDIDOS:
            ingreso = hoy + timedelta(days=en_dias)
            egreso = ingreso + timedelta(days=noches)
            libres = servicios.habitaciones_disponibles(ingreso, egreso, personas)
            servicios.crear_pedido({
                "nombre": nombre, "telefono": telefono, "habitacion": libres[0]["habitacion"],
                "ingreso": ingreso, "egreso": egreso, "personas": personas, "mensaje": mensaje,
            })

    @transaction.atomic
    def _crear_reservas(self, huespedes, habitaciones):
        """Crea las reservas con fechas relativas a hoy."""
        hoy = timezone.localdate()

        def dia(n):
            return hoy + timedelta(days=n)

        cantidad = 0
        for clave, numero, desde, hasta, personas in RESERVAS_NUEVAS:
            reserva = servicios.crear_reserva(
                huespedes[clave], habitaciones[numero], dia(desde), dia(hasta), personas,
                forma_pago=FORMAS_DE_PAGO[cantidad % len(FORMAS_DE_PAGO)])
            self._pagar(reserva, por_ciento=30, fecha=dia(-(cantidad % 5)))  # dejaron una seña
            cantidad += 1

        for clave, numero, desde, hasta, personas in HISTORIAL:
            reserva = self._crear_historica(
                huespedes[clave], habitaciones[numero], dia(desde), dia(hasta), personas,
                FORMAS_DE_PAGO[cantidad % len(FORMAS_DE_PAGO)])
            debe = hasta > 0 and cantidad % 3 == 0  # algunos de los que están alojados deben la mitad
            self._pagar(reserva, por_ciento=50 if debe else 100, fecha=dia(desde))
            cantidad += 1

        # Un día de por medio, de 4 a 6 noches, rotando habitación y huésped. Terminan 21 días atrás o
        # antes, así no se cruzan con HISTORIAL; la misma habitación se repite recién a los 44 días.
        claves = [clave for clave, *_ in HUESPEDES if huespedes[clave].activo]
        numeros = sorted(habitaciones)
        for i in range(ESTADIAS_ANTERIORES):
            habitacion = habitaciones[numeros[i % len(numeros)]]
            desde = -DIAS_DE_TEMPORADA + i * 2
            noches = min(4 + i % 3, -21 - desde)
            if noches < 1 or not habitacion.activo:
                continue
            reserva = self._crear_historica(
                huespedes[claves[i % len(claves)]], habitacion, dia(desde), dia(desde + noches),
                max(1, habitacion.capacidad - i % 2), FORMAS_DE_PAGO[cantidad % len(FORMAS_DE_PAGO)])
            self._pagar(reserva, por_ciento=100, fecha=dia(desde))
            cantidad += 1

        for clave, numero, desde, hasta, personas, horas in RESERVAS_EN_ESPERA:
            servicios.crear_reserva(huespedes[clave], habitaciones[numero], dia(desde), dia(hasta),
                                    personas, forma_pago=Reserva.TRANSFERENCIA, horas=horas)
            cantidad += 1
        clave, numero, desde, hasta, personas = RESERVA_VENCIDA
        vencida = servicios.crear_reserva(huespedes[clave], habitaciones[numero], dia(desde), dia(hasta),
                                          personas, forma_pago=Reserva.TRANSFERENCIA, horas=2)
        vencida.vence_en = timezone.now() - timedelta(hours=3)
        vencida.full_clean()
        vencida.save()
        cantidad += 1

        # Las dos marcas que Recepción pone a mano.
        habitaciones[206].marcar_sucia()
        habitaciones[302].marcar_mantenimiento(dia(2))

        # Una cancelada: se crea normal y se cancela (libera las fechas).
        cancelada = servicios.crear_reserva(huespedes["diego"], habitaciones[107],
                                            dia(30), dia(33), 2)
        cancelada.cancelar()
        return cantidad + 1

    def _pagar(self, reserva, por_ciento, fecha):
        """Registra un pago de ejemplo; si fue por transferencia, con un comprobante dibujado."""
        comprobante = None
        if reserva.forma_pago == Reserva.TRANSFERENCIA:
            imagen = Image.new("RGB", (480, 260), "#F6F8F7")
            ImageDraw.Draw(imagen).multiline_text(
                (30, 40), f"COMPROBANTE DE EJEMPLO\n\nReserva {reserva.pk}\nTransferencia recibida",
                fill="#14262B", spacing=10)
            memoria = BytesIO()
            imagen.save(memoria, "PNG")
            comprobante = ContentFile(memoria.getvalue(), name="ejemplo.png")
        monto = redondear(reserva.total * por_ciento / 100)
        pago = servicios.registrar_pago(reserva, monto, reserva.forma_pago, comprobante)
        pago.fecha = fecha
        if fecha < timezone.localdate():  # si no, todo el efectivo de la temporada aparecería en la caja de hoy
            pago.creado = timezone.make_aware(datetime.combine(fecha, time(12, 0)))
        pago.full_clean()
        pago.save()

    def _crear_historica(self, huesped, habitacion, ingreso, egreso, personas, forma_pago):
        """Historial: una estadía que ya empezó. Pasa por RN-02, RN-03 y RN-04.

        La regla "el ingreso no puede estar en el pasado" es para reservas NUEVAS
        (Reserva.clean() la aplica solo si pk is None), así que estas se guardan
        primero y se validan después como reservas existentes. Si algo falla, el
        transaction.atomic deshace el guardado.
        """
        servicios.validar_capacidad(habitacion, personas)
        servicios.validar_disponibilidad(habitacion, ingreso, egreso)
        reserva = Reserva(huesped=huesped, habitacion=habitacion,
                          ingreso=ingreso, egreso=egreso, personas=personas, forma_pago=forma_pago)
        reserva.total = reserva.total_lista = servicios.calcular_total(reserva)
        with transaction.atomic():
            reserva.save()
            reserva.full_clean()
        return reserva

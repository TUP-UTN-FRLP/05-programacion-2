"""Carga datos de ejemplo: python manage.py cargar_demo [--borrar]

Crea roles (áreas), usuarios internos y externos (todos con la clave CLAVE_DEMO),
categorías y tickets que pasan por distintas áreas, con comentarios.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from categorias.models import Categoria
from tickets import servicios
from tickets.models import Asignacion, Comentario, Ticket
from usuarios import servicios as servicios_usuarios
from usuarios.models import Rol, Usuario

CLAVE_DEMO = "Ayuda2026!"

# (nombre, interno, descripción)
ROLES = [
    ("Usuario externo", False, "Abre tickets y sigue los suyos."),
    ("Soporte", True, "Mesa de ayuda técnica: recibe, deriva y resuelve tickets."),
    ("Área Administrativa", True, "Altas en sistemas, facturación, sueldos y trámites internos."),
    ("Compras", True, "Compra de repuestos, insumos y equipos."),
]

# (nombre, legajo, email, rol)
# Los internos son los integrantes del grupo del TP.
USUARIOS = [
    ("Rodolfo Zualet", "20003", "rodolfo.zualet@soporte.com", "Soporte"),
    ("Nahuel Rubio", "20001", "nahuel.rubio@soporte.com", "Soporte"),
    ("Pablo Courtis", "20002", "pablo.courtis@administracion.com", "Área Administrativa"),
    ("Sofia Reyna", "20004", "sofia.reyna@compras.com", "Compras"),
    ("Ana Pérez", "10234", "ana.perez@empresa.com", "Usuario externo"),
    ("Juan Gómez", "10567", "juan.gomez@empresa.com", "Usuario externo"),
    ("María López", "11002", "maria.lopez@empresa.com", "Usuario externo"),
    ("Carlos Díaz", "11345", "carlos.diaz@empresa.com", "Usuario externo"),
]

CATEGORIAS = [
    ("Caída de servicio", 1, "Sistemas o servidores que no responden."),
    ("Redes", 1, "Problemas de conexión a internet, wifi o VPN."),
    ("Hardware", 2, "PCs, impresoras, monitores y periféricos."),
    ("Software", 2, "Instalación y errores de programas."),
    ("Consultas", 3, "Dudas generales y pedidos de información."),
]

# Cada ticket: (solicitante, categoría, asunto, descripción, días atrás, pasos)
# Pasos, en orden:
#   ("asignar", legajo_asignado, legajo_quien_asigna)   -> asigna o deriva
#   ("comentar", legajo_autor, texto)
#   ("resolver", legajo_quien_resuelve, solución)
TICKETS = [
    ("10234", "Redes", "Sin conexión a internet",
     "Desde esta mañana no tengo internet en la PC del escritorio.", 5, [
         ("asignar", "20003", "20003"),
         ("comentar", "20003", "¿Probaste reiniciar el router? ¿Las luces están encendidas?"),
         ("comentar", "10234", "Sí, lo reinicié y sigue igual. La luz de internet está en rojo."),
         ("resolver", "20003", "Se reemplazó el cable de red dañado. Ya tenés conexión."),
     ]),
    ("10567", "Hardware", "La impresora no imprime",
     "La impresora del segundo piso muestra error de papel atascado.", 3, [
         ("asignar", "20001", "20001"),
         ("comentar", "20001", "Revisé la impresora: el fusor está roto. Lo paso a Compras para pedir el repuesto."),
         ("asignar", "20004", "20001"),
         ("comentar", "20004", "Pedimos el fusor al proveedor; llega en 48 horas."),
     ]),
    ("11002", "Software", "Instalar planilla de cálculo",
     "Necesito tener instalada una planilla de cálculo para el informe mensual.", 1, []),
    ("11345", "Caída de servicio", "No funciona el sistema de facturación",
     "El sistema de facturación devuelve error 500 al ingresar.", 2, [
         ("asignar", "20003", "20003"),
         ("comentar", "20003", "El servidor responde bien; el error aparece por un usuario sin permisos. Lo derivo a Administración."),
         ("asignar", "20002", "20003"),
         ("comentar", "20002", "Estamos revisando los permisos de tu usuario en facturación."),
     ]),
    ("10234", "Consultas", "Cambio de contraseña",
     "¿Cómo hago para cambiar la contraseña del correo?", 4, [
         ("asignar", "20001", "20001"),
         ("resolver", "20001", "Desde la web del correo, en Configuración > Seguridad > Cambiar contraseña."),
     ]),
    ("11002", "Consultas", "Alta en el sistema de sueldos",
     "Ingresé este mes y no puedo ver mis recibos de sueldo.", 6, [
         ("asignar", "20001", "20001"),
         ("comentar", "20001", "Las altas en sueldos las hace Administración; te lo derivo."),
         ("asignar", "20002", "20001"),
         ("comentar", "20002", "Te dimos de alta. Para entrar usá tu legajo."),
         ("resolver", "20002", "Alta realizada en el sistema de sueldos. Ya podés ver tus recibos."),
     ]),
    ("10567", "Redes", "VPN lenta",
     "La VPN anda muy lenta cuando trabajo desde casa.", 0, []),
]


class Command(BaseCommand):
    help = "Carga roles, usuarios (con clave), categorías y tickets de ejemplo."

    def add_arguments(self, parser):
        parser.add_argument("--borrar", action="store_true", help="Borra los datos existentes antes de cargar.")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["borrar"]:
            Asignacion.objects.all().delete()
            Comentario.objects.all().delete()
            Ticket.objects.all().delete()
            Categoria.objects.all().delete()
            get_user_model().objects.filter(usuario__isnull=False).delete()
            Rol.objects.all().delete()
            self.stdout.write("Datos anteriores borrados.")

        for nombre, interno, descripcion in ROLES:
            Rol.objects.update_or_create(nombre=nombre, defaults={"interno": interno, "descripcion": descripcion})

        for nombre, legajo, email, rol in USUARIOS:
            rol = Rol.objects.get(nombre=rol)
            existente = Usuario.objects.filter(legajo=legajo).first()
            if existente is None:
                servicios_usuarios.crear_usuario(nombre=nombre, legajo=legajo, email=email, rol=rol, clave=CLAVE_DEMO)
            else:
                # Si el legajo ya existía (de una carga anterior) se pone al día.
                existente.nombre, existente.email, existente.rol = nombre, email, rol
                servicios_usuarios.actualizar_usuario(existente, clave=CLAVE_DEMO)

        for nombre, prioridad, descripcion in CATEGORIAS:
            Categoria.objects.update_or_create(
                nombre=nombre, defaults={"prioridad": prioridad, "descripcion": descripcion}
            )

        def usuario(legajo):
            return Usuario.objects.get(legajo=legajo)

        creados = 0
        ahora = timezone.now()
        for solicitante, categoria, asunto, descripcion, dias, pasos in TICKETS:
            if Ticket.objects.filter(asunto=asunto).exists():
                continue
            # Se usan los servicios para que los datos de ejemplo respeten las reglas de negocio.
            ticket = servicios.crear_ticket(
                usuario=usuario(solicitante),
                categoria=Categoria.objects.get(nombre=categoria),
                asunto=asunto,
                descripcion=descripcion,
            )
            inicio = ahora - timedelta(days=dias, hours=1)
            Ticket.objects.filter(pk=ticket.pk).update(fecha=inicio)
            ticket.refresh_from_db()

            for numero, paso in enumerate(pasos, start=1):
                # Cada paso ocurre unas horas después del anterior, para que el seguimiento se vea real.
                momento = inicio + timedelta(hours=3 * numero)
                accion = paso[0]
                if accion == "asignar":
                    servicios.asignar_ticket(ticket, usuario(paso[1]), por=usuario(paso[2]))
                    Asignacion.objects.filter(pk=ticket.asignaciones.latest("pk").pk).update(fecha=momento)
                    Ticket.objects.filter(pk=ticket.pk).update(fecha_asignacion=momento)
                elif accion == "comentar":
                    comentario = servicios.comentar(ticket, usuario(paso[1]), paso[2])
                    Comentario.objects.filter(pk=comentario.pk).update(fecha=momento)
                elif accion == "resolver":
                    servicios.resolver_ticket(ticket, paso[2], por=usuario(paso[1]))
                    Ticket.objects.filter(pk=ticket.pk).update(fecha_cierre=momento)
                ticket.refresh_from_db()
            creados += 1

        self.stdout.write(self.style.SUCCESS(
            f"Demo cargada: {Rol.objects.count()} roles, {Usuario.objects.count()} usuarios, "
            f"{Categoria.objects.count()} categorías, {creados} tickets nuevos."
        ))
        self.stdout.write(f"Todos los usuarios de ejemplo ingresan con la clave: {CLAVE_DEMO}")
        self.stdout.write("  Soporte:             20003 Rodolfo Zualet, 20001 Nahuel Rubio")
        self.stdout.write("  Área Administrativa: 20002 Pablo Courtis")
        self.stdout.write("  Compras:             20004 Sofia Reyna")
        self.stdout.write("  Usuarios externos:   10234, 10567, 11002, 11345")

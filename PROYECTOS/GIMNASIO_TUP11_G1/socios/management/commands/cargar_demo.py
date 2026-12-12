'''Carga datos de ejemplo para mostrar el sistema.

Uso: python manage.py cargar_demo
Se puede correr varias veces: lo que ya existe no se duplica.'''
from datetime import time
import random

from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand

from avisos.models import Aviso, Tipo
from avisos.servicios import enviar_aviso
from clases.models import Clase, Dia
from gimnasio.roles import crear_roles
from inscripciones.servicios import inscribir_socio
from socios.models import Socio

CLAVE = 'Gimnasio.2026'

PERSONAL = [
    # usuario, nombre, grupo
    ('recepcion', 'Carla', 'Staff'),
    ('entrenador', 'Tomás', 'Entrenadores'),
    ('entrenadora', 'Laura', 'Entrenadores'),
]

SOCIOS = [
    ('Lucía', 'Fernández', '30111222', 'F'),
    ('Martín', 'Gómez', '31222333', 'M'),
    ('Diego', 'Ruiz', '32333444', 'M'),
    ('Sofía', 'Acosta', '33444555', 'F'),
    ('Julián', 'Benítez', '34555666', 'M'),
    ('Valentina', 'Castro', '35666777', 'F'),
    ('Tomás', 'Domínguez', '36777888', 'M'),
    ('Camila', 'Herrera', '37888999', 'F'),
    ('Mateo', 'Ledesma', '38999000', 'M'),
    ('Agustina', 'Molina', '39000111', 'F'),
    ('Nicolás', 'Navarro', '40111222', 'M'),
    ('Florencia', 'Ortiz', '41222333', 'F'),
    ('Joaquín', 'Paz', '42333444', 'M'),
    ('Micaela', 'Quiroga', '43444555', 'F'),
    ('Facundo', 'Ríos', '29555666', 'M'),
    ('Paula', 'Sánchez', '28666777', 'F'),
    ('Gonzalo', 'Torres', '27777888', 'M'),
    ('Rocío', 'Vega', '26888999', 'F'),
    ('Lautaro', 'Silva', '44999000', 'M'),
    ('Milagros', 'Romero', '45000111', 'F'),
]

CLASES = [
    # actividad, hora, minutos, días (1 = lunes), cupo
    ('Crossfit', 7, 0, [1, 3, 5], 15),
    ('Yoga', 8, 30, [2, 4], 12),
    ('Pilates', 9, 30, [1, 3], 10),
    ('Spinning', 12, 30, [2, 4], 5),
    ('Zumba', 18, 0, [1, 3, 5], 20),
    ('Boxeo', 19, 0, [2, 4], 12),
    ('Crossfit', 19, 30, [1, 3, 5], 15),
    ('Yoga', 20, 0, [2, 4], 12),
    ('Pilates', 10, 0, [6], 10),
    ('Zumba', 11, 0, [6], 20),
]

# DNI y clases (posición en CLASES) de los socios que se muestran en la demo
LUCIA = '30111222'
MARTIN = '31222333'
DIEGO = '32333444'
CLASES_DE_LUCIA = [0, 4, 5]


class Command(BaseCommand):
    help = 'Carga socios, clases, inscripciones y avisos de ejemplo.'

    def handle(self, *args, **options):
        crear_roles()
        self.crear_personal()
        socios = self.crear_socios()
        clases = self.crear_clases()
        self.inscribir(socios, clases)
        self.enviar_avisos(socios, clases)
        self.mostrar_usuarios()

    def crear_personal(self):
        for usuario, nombre, grupo in PERSONAL:
            user, creado = User.objects.get_or_create(
                username=usuario,
                defaults={'first_name': nombre, 'is_staff': True},
            )
            if creado:
                user.set_password(CLAVE)
                user.save()
            user.groups.add(Group.objects.get(name=grupo))

    def crear_socios(self):
        socios = {}
        for nombre, apellido, dni, sexo in SOCIOS:
            socio, creado = Socio.objects.get_or_create(dni=dni, defaults={
                'nombre': nombre, 'apellido': apellido, 'sexo': sexo,
                'telefono': '221' + dni[:7],
                'mail': f'{nombre.lower()}@ejemplo.com'.replace('í', 'i')
                        .replace('á', 'a').replace('ó', 'o'),
            })
            # Martín queda como recién dado de alta: entra con su DNI
            if creado and dni != MARTIN:
                socio.usuario.set_password(CLAVE)
                socio.usuario.save()
                socio.clave_cambiada = True
                socio.save()
            socios[dni] = socio
        return socios

    def crear_clases(self):
        entrenadores = [
            User.objects.get(username=usuario)
            for usuario, _, grupo in PERSONAL if grupo == 'Entrenadores'
        ]
        clases = []
        for n, (actividad, hora, minutos, dias, cupo) in enumerate(CLASES):
            clase, creada = Clase.objects.get_or_create(
                actividad=actividad, horario=time(hora, minutos),
                defaults={'cupo_maximo': cupo},
            )
            if creada:
                clase.dias.set(Dia.objects.filter(numero__in=dias))
            if clase.entrenador is None:
                # Se reparten las clases entre los entrenadores
                clase.entrenador = entrenadores[n % len(entrenadores)]
                clase.save()
            clases.append(clase)
        return clases

    def inscribir(self, socios, clases):
        azar = random.Random(2026)  # Siempre los mismos, para la demo
        pedidos = [(socios[LUCIA], clases[i]) for i in CLASES_DE_LUCIA]
        otros = [s for dni, s in socios.items() if dni not in (LUCIA, MARTIN)]
        for clase in clases:
            cupo = min(len(otros), clase.cupo_maximo)
            for socio in azar.sample(otros, cupo):
                if azar.random() < 0.55 or clase.cupo_maximo <= 5:
                    pedidos.append((socio, clase))
        for socio, clase in pedidos:
            try:
                inscribir_socio(socio, clase)
            except ValidationError:
                pass  # Ya inscripto o sin cupo
        # Diego queda dado de baja, para mostrar el aviso al ingresar
        diego = socios[DIEGO]
        diego.activo = False
        diego.save()

    def enviar_avisos(self, socios, clases):
        if Aviso.objects.filter(titulo='Bienvenidos a UTN Fitness').exists():
            return
        activos = Socio.objects.filter(activo=True)
        enviar_aviso(Aviso(
            tipo=Tipo.MENSAJE, titulo='Bienvenidos a UTN Fitness',
            mensaje='Desde esta semana podés inscribirte a tus clases '
                    'desde la web.',
        ), activos)
        enviar_aviso(Aviso(
            tipo=Tipo.PROMOCION, titulo='Traé a un amigo',
            mensaje='Si se inscribe este mes, los dos tienen una semana '
                    'gratis.',
        ), activos)
        zumba = clases[4]
        enviar_aviso(Aviso(
            tipo=Tipo.MENSAJE, titulo='Cambio de horario',
            mensaje='El viernes la clase de Zumba empieza a las 18:30.',
        ), activos.filter(inscripciones__clase=zumba))

    def mostrar_usuarios(self):
        self.stdout.write(self.style.SUCCESS('Datos de demo cargados.'))
        self.stdout.write(f'''
Usuarios para la demo (contraseña: {CLAVE}):
  recepcion     Staff
  entrenador    Entrenador
  entrenadora   Entrenadora
  {LUCIA}      Socia con clases (Lucía Fernández)
  {DIEGO}      Socio dado de baja (Diego Ruiz)
  {MARTIN}      Socio nuevo: usuario y contraseña son su DNI
''')

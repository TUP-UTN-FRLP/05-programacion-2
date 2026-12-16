"""
Comando `python manage.py cargar_demo` para poblar la base de datos con:
- Configuración institucional de la empresa propietaria del coworking.
- Espacios de trabajo disponibles.
- Usuarios de los 3 niveles jerárquicos (Nivel 1, Nivel 2 y Nivel 3).
- Peticiones pendientes y resueltas de demostración.
"""

from datetime import time, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from base.models import ConfiguracionEmpresa
from espacios.models import EspacioTrabajo
from peticiones.models import Peticion
from usuarios.models import CustomUser


class Command(BaseCommand):
    """Carga datos iniciales de prueba respetando todas las validaciones de los modelos."""

    help = 'Carga datos iniciales de demostración para el sistema de coworking (UTN FRLP).'

    def _crear_o_actualizar_usuario(self, username, password, datos):
        """Crea o actualiza un usuario estableciendo su contraseña antes de invocar save()."""
        usuario = CustomUser.objects.filter(username=username).first()
        if usuario is None:
            usuario = CustomUser(username=username, **datos)
        else:
            for clave, valor in datos.items():
                setattr(usuario, clave, valor)
        usuario.set_password(password)
        usuario.save()
        return usuario

    def handle(self, *args, **options):
        # 1. Configuración institucional de la empresa propietaria
        empresa, _ = ConfiguracionEmpresa.objects.update_or_create(
            cuit='30-71549821-9',
            defaults={
                'nombre_comercial': 'NexoWork Hub La Plata',
                'razon_social': 'NexoWork Espacios Profesionales S.A.',
                'eslogan_bienvenida': (
                    'Impulsamos el trabajo colaborativo, la innovación profesional '
                    'y el crecimiento empresarial en el corazón de La Plata.'
                ),
                'descripcion_institucional': (
                    'NexoWork Espacios Profesionales S.A. es una empresa dedicada al diseño '
                    'y gestión integral de ecosistemas de coworking para profesionales '
                    'independientes, estudios técnicos, startups y equipos corporativos. '
                    'Contamos con más de 1.400 m² distribuidos en cuatro niveles con '
                    'conectividad simétrica redundante por fibra óptica, oficinas privadas '
                    'acustizadas, salas de directorio equipadas y auditorio para eventos.'
                ),
                'direccion_sede': 'Av. 7 N° 842 entre 48 y 49, La Plata, Provincia de Buenos Aires',
                'telefono_contacto': '+54 221 425-8900',
                'email_institucional': 'administracion@nexowork.com.ar',
                'hora_apertura': time(8, 0),
                'hora_cierre': time(20, 0),
                'activa': True,
            }
        )

        # 2. Catálogo de espacios físicos
        datos_espacios = [
            {
                'codigo': 'BOX-A01',
                'nombre': 'Isla Flex Dardo Rocha',
                'tipo': EspacioTrabajo.TipoEspacio.PUESTO_FLEX,
                'piso': 1,
                'capacidad': 4,
                'tarifa_hora': Decimal('3200.00'),
                'equipamiento': 'Puestos ergonómicos, lockers individuales y Wi-Fi 6 simétrico',
            },
            {
                'codigo': 'OFI-B02',
                'nombre': 'Oficina Privada Diagonal 74',
                'tipo': EspacioTrabajo.TipoEspacio.OFICINA_PRIVADA,
                'piso': 2,
                'capacidad': 8,
                'tarifa_hora': Decimal('8500.00'),
                'equipamiento': 'Pizarra de vidrio, TV 55" 4K, climatización independiente y acceso biométrico',
            },
            {
                'codigo': 'SALA-C01',
                'nombre': 'Sala de Directorio Catedral',
                'tipo': EspacioTrabajo.TipoEspacio.SALA_REUNIONES,
                'piso': 3,
                'capacidad': 14,
                'tarifa_hora': Decimal('12400.00'),
                'equipamiento': 'Sistema de videoconferencia 360°, pantalla interactiva 75" y servicio de cafetería',
            },
            {
                'codigo': 'AUD-D01',
                'nombre': 'Auditorio Tecnológico Bosque',
                'tipo': EspacioTrabajo.TipoEspacio.AUDITORIO,
                'piso': 4,
                'capacidad': 60,
                'tarifa_hora': Decimal('28000.00'),
                'equipamiento': 'Sonido profesional, proyector láser Full HD, micrófonos inalámbricos y foyer',
            },
        ]
        espacios_creados = {}
        for item in datos_espacios:
            esp, _ = EspacioTrabajo.objects.update_or_create(
                codigo=item['codigo'],
                defaults=item,
            )
            espacios_creados[item['codigo']] = esp

        # 3. Usuarios de los 3 niveles jerárquicos
        # Nivel 3 - Superadministrador
        superadmin = self._crear_o_actualizar_usuario(
            username='superadmin',
            password='Cowork2026!',
            datos={
                'first_name': 'Martín',
                'last_name': 'Echeverría',
                'email': 'martin.echeverria@nexowork.com.ar',
                'dni': '26845120',
                'telefono': '+54 221 501-0001',
                'empresa_o_profesion': 'Dirección General NexoWork S.A.',
                'nivel_jerarquia': CustomUser.NivelJerarquia.NIVEL_3_SUPERADMIN,
                'legajo_staff': 'SUP-0001',
                'codigo_seguridad_staff': 'SUPER-UTN-2026',
            },
        )

        # Nivel 2 - Administrador
        admin_sede = self._crear_o_actualizar_usuario(
            username='admin_sede',
            password='Cowork2026!',
            datos={
                'first_name': 'Lucía',
                'last_name': 'Fernández',
                'email': 'lucia.fernandez@nexowork.com.ar',
                'dni': '33910450',
                'telefono': '+54 221 502-0002',
                'empresa_o_profesion': 'Coordinación Operativa de Sede',
                'nivel_jerarquia': CustomUser.NivelJerarquia.NIVEL_2_ADMIN,
                'legajo_staff': 'ADM-1001',
                'codigo_seguridad_staff': 'STAFF-2026',
                'creado_por': superadmin,
            },
        )

        # Nivel 1 - Usuarios Comunes
        usuario1 = self._crear_o_actualizar_usuario(
            username='jpereyra',
            password='Cowork2026!',
            datos={
                'first_name': 'Julián',
                'last_name': 'Pereyra',
                'email': 'jpereyra@estudiocontable.com.ar',
                'dni': '40215780',
                'telefono': '+54 221 610-3344',
                'empresa_o_profesion': 'Estudio Contable Pereyra & Asociados',
                'nivel_jerarquia': CustomUser.NivelJerarquia.NIVEL_1_COMUN,
                'creado_por': admin_sede,
            },
        )

        usuario2 = self._crear_o_actualizar_usuario(
            username='vramirez',
            password='Cowork2026!',
            datos={
                'first_name': 'Valentina',
                'last_name': 'Ramírez',
                'email': 'vramirez@arquitecturalp.com.ar',
                'dni': '42789310',
                'telefono': '+54 221 644-8899',
                'empresa_o_profesion': 'Estudio de Arquitectura BairesSur',
                'nivel_jerarquia': CustomUser.NivelJerarquia.NIVEL_1_COMUN,
                'creado_por': admin_sede,
            },
        )

        # 4. Peticiones de ejemplo (Pendientes y Resueltas)
        if not Peticion.objects.exists():
            Peticion.objects.create(
                solicitante=usuario1,
                espacio=espacios_creados['SALA-C01'],
                tipo=Peticion.TipoPeticion.RESERVA_ESPACIO,
                asunto='Reserva de Sala Catedral para auditoría trimestral',
                descripcion=(
                    'Solicitamos disponibilidad de la Sala de Directorio Catedral para el '
                    'equipo contable de 10 integrantes de 09:00 a 13:00 hs con proyector activo.'
                ),
                fecha_solicitada=timezone.localdate() + timedelta(days=1),
                hora_inicio=time(9, 0),
                horas=4,
                cantidad_personas=10,
                estado=Peticion.EstadoPeticion.PENDIENTE,
            )
            Peticion.objects.create(
                solicitante=usuario2,
                espacio=espacios_creados['OFI-B02'],
                tipo=Peticion.TipoPeticion.MEMBRESIA_MENSUAL,
                asunto='Consulta por membresía corporativa para 6 arquitectos',
                descripcion=(
                    'Quisiéramos conocer el arancel mensual bonificado para ocupar la Oficina '
                    'Privada Diagonal 74 de lunes a viernes en horario completo.'
                ),
                cantidad_personas=6,
                estado=Peticion.EstadoPeticion.PENDIENTE,
            )
            peticion_aprobada = Peticion.objects.create(
                solicitante=usuario1,
                espacio=espacios_creados['BOX-A01'],
                tipo=Peticion.TipoPeticion.EQUIPAMIENTO_SOPORTE,
                asunto='Habilitación de monitor externo HDMI en puesto flex',
                descripcion=(
                    'Necesito conectar una segunda pantalla durante la jornada del jueves '
                    'para revisión de balances anuales.'
                ),
                cantidad_personas=1,
            )
            peticion_aprobada.resolver(
                operador_staff=admin_sede,
                nuevo_estado=Peticion.EstadoPeticion.ACEPTADA,
                observacion='Monitor 27 pulgadas asignado en recepción para el puesto A01.',
            )

        self.stdout.write(self.style.SUCCESS(
            f'Datos de demostración cargados correctamente para "{empresa.nombre_comercial}".'
        ))

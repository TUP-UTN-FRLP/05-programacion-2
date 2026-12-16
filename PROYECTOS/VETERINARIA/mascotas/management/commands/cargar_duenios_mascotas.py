"""Carga masiva de dueños y mascotas desde CSVs.

    python manage.py cargar_duenios_mascotas                  # usa mascotas/data/
    python manage.py cargar_duenios_mascotas --duenios a.csv --mascotas b.csv
    python manage.py cargar_duenios_mascotas --simular        # muestra qué haría, sin guardar
    python manage.py cargar_duenios_mascotas --crear-accesos  # además crea la cuenta de cada persona física nueva

Dueños (`duenios.csv`): `tipo` (fisica o juridica), `nombre`, `apellido`, `dni`,
`cuit_cuil`, `fecha_nacimiento`, `email`, `telefono`, `direccion`.
  * Persona física: obligatorios nombre, apellido, dni, cuit_cuil y fecha_nacimiento.
  * Persona jurídica: obligatorios nombre (razón social) y cuit_cuil.

Mascotas (`mascotas.csv`): `nombre`, `especie`, `raza`, `sexo` (M o H), `fecha_nacimiento`,
`peso`, `color`, `microchip`, `castrado` (si o no), `dueno_principal` y `otros_duenios`.
  * El dueño se indica por DNI (persona física) o por CUIT/CUIL (cualquiera).
    `otros_duenios` admite varios separados con `|`.
  * La especie y la raza tienen que existir (ver `cargar_especies_razas`).
    Si la raza queda vacía se usa «Mestizo».

Las fechas van como AAAA-MM-DD (también se acepta DD/MM/AAAA). Sirve coma o punto y coma
como separador. Se puede correr varias veces: un dueño que ya existe (por DNI o CUIT) y una
mascota que ya existe (mismo nombre y mismo dueño principal) no se tocan ni se duplican.
Si hay algún error no se carga nada y se muestran todos los errores juntos.
"""
import csv
import re
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from accesos.servicios import crear_acceso
from duenios.models import Duenio, PersonaFisica, PersonaJuridica
from mascotas.models import Especie, Mascota, MascotaDuenio, Raza

DIR_DATOS = Path(__file__).resolve().parents[2] / 'data'

COLUMNAS_DUENIOS = ('tipo', 'nombre', 'apellido', 'dni', 'cuit_cuil', 'fecha_nacimiento',
                    'email', 'telefono', 'direccion')
COLUMNAS_MASCOTAS = ('nombre', 'especie', 'raza', 'sexo', 'fecha_nacimiento', 'peso', 'color',
                     'microchip', 'castrado', 'dueno_principal', 'otros_duenios')
MAX_ERRORES_A_MOSTRAR = 25


def _limpiar(texto):
    """Saca espacios de más (también los del medio)."""
    return ' '.join((texto or '').split())


def _sin_tildes(texto):
    return ''.join(
        c for c in unicodedata.normalize('NFD', texto.lower()) if unicodedata.category(c) != 'Mn'
    )


def _digitos(texto):
    return re.sub(r'\D', '', texto or '')


def _leer_csv(ruta, columnas):
    """Devuelve [(número de línea, fila)] o corta si falta el archivo o una columna."""
    if not ruta.is_file():
        raise CommandError(f'No existe el archivo: {ruta}')
    with ruta.open(encoding='utf-8-sig', newline='') as archivo:
        encabezado = archivo.readline()
        archivo.seek(0)
        delimitador = ';' if ';' in encabezado else ','
        lector = csv.DictReader(archivo, delimiter=delimitador)
        encontradas = [_limpiar(c).lower() for c in (lector.fieldnames or [])]
        faltan = [c for c in columnas if c not in encontradas]
        if faltan:
            raise CommandError(f'{ruta.name}: faltan las columnas: {", ".join(faltan)}.')
        lector.fieldnames = encontradas
        filas = []
        for numero, datos in enumerate(lector, start=2):
            fila = {c: _limpiar(datos.get(c)) for c in columnas}
            if any(fila.values()):
                filas.append((numero, fila))
    return filas


def _mensaje(error):
    """Aplana un ValidationError de Django en una sola línea."""
    if hasattr(error, 'message_dict'):
        partes = []
        for campo, mensajes in error.message_dict.items():
            texto = ' '.join(mensajes)
            partes.append(texto if campo == '__all__' else f'{campo}: {texto}')
        return '; '.join(partes)
    return ' '.join(error.messages)


class _DatoInvalido(Exception):
    """Un dato del CSV no se puede interpretar (el mensaje sale tal cual en el error)."""


def _fecha(texto):
    if not texto:
        return None
    for formato in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    raise _DatoInvalido(f'fecha_nacimiento: «{texto}» no es una fecha válida (usar AAAA-MM-DD).')


def _peso(texto):
    if not texto:
        return None
    try:
        return Decimal(texto.replace(',', '.'))
    except InvalidOperation:
        raise _DatoInvalido(f'peso: «{texto}» no es un número.')


def _sexo(texto):
    sexos = {'m': 'M', 'macho': 'M', 'h': 'H', 'hembra': 'H'}
    try:
        return sexos[_sin_tildes(texto)]
    except KeyError:
        raise _DatoInvalido(f'sexo: «{texto}» no es válido (usar M o H).')


def _si_no(texto):
    valor = _sin_tildes(texto)
    if valor in ('si', 's', '1', 'true', 'x'):
        return True
    if valor in ('no', 'n', '0', 'false', ''):
        return False
    raise _DatoInvalido(f'castrado: «{texto}» no es válido (usar si o no).')


class Command(BaseCommand):
    help = 'Carga dueños y mascotas desde CSVs (por defecto mascotas/data/).'

    def add_arguments(self, parser):
        parser.add_argument('--duenios', default=str(DIR_DATOS / 'duenios.csv'), help='CSV de dueños.')
        parser.add_argument('--mascotas', default=str(DIR_DATOS / 'mascotas.csv'), help='CSV de mascotas.')
        parser.add_argument('--simular', action='store_true', help='No guarda nada: solo cuenta lo que se cargaría.')
        parser.add_argument(
            '--crear-accesos', action='store_true',
            help='Crea la cuenta del portal de cada persona física nueva y muestra su contraseña temporal.',
        )

    def handle(self, *args, duenios, mascotas, simular, crear_accesos, **options):
        ruta_duenios, ruta_mascotas = Path(duenios), Path(mascotas)
        filas_duenios = _leer_csv(ruta_duenios, COLUMNAS_DUENIOS)
        filas_mascotas = _leer_csv(ruta_mascotas, COLUMNAS_MASCOTAS)

        self.errores = []
        self.cuentas = []
        resumen = {'duenios_nuevos': 0, 'duenios_existentes': 0,
                   'mascotas_nuevas': 0, 'mascotas_existentes': 0}

        with transaction.atomic():
            for numero, fila in filas_duenios:
                self._cargar_duenio(ruta_duenios.name, numero, fila, crear_accesos, resumen)
            for numero, fila in filas_mascotas:
                self._cargar_mascota(ruta_mascotas.name, numero, fila, resumen)
            if self.errores or simular:
                transaction.set_rollback(True)

        if self.errores:
            self._cortar_por_errores()

        prefijo = '[Simulación, no se guardó nada] ' if simular else ''
        self.stdout.write(self.style.SUCCESS(
            f'{prefijo}Dueños: {resumen["duenios_nuevos"]} nuevos, {resumen["duenios_existentes"]} existentes. '
            f'Mascotas: {resumen["mascotas_nuevas"]} nuevas, {resumen["mascotas_existentes"]} existentes.'
        ))
        if self.cuentas:
            self.stdout.write('\nCuentas creadas (la contraseña temporal se muestra una sola vez):')
            for dni, nombre, clave in self.cuentas:
                self.stdout.write(f'  DNI: {dni}  ({nombre})  Contraseña: {clave}')

    # ---------- errores ----------
    def _error(self, archivo, numero, mensaje):
        self.errores.append(f'{archivo}, línea {numero}: {mensaje}')

    def _cortar_por_errores(self):
        mostrados = self.errores[:MAX_ERRORES_A_MOSTRAR]
        resto = len(self.errores) - len(mostrados)
        texto = '\n'.join(f'  - {e}' for e in mostrados)
        if resto:
            texto += f'\n  ... y {resto} más.'
        raise CommandError(
            f'Hay {len(self.errores)} error(es) en los CSV; no se cargó nada:\n{texto}'
        )

    def _guardar(self, archivo, numero, objeto, **extra):
        """full_clean + save con las mismas reglas del admin. Devuelve True si se guardó."""
        try:
            objeto.full_clean()
            with transaction.atomic():
                objeto.save(**extra)
        except ValidationError as error:
            self._error(archivo, numero, _mensaje(error))
        except IntegrityError:
            self._error(archivo, numero, 'ya existe un registro con esos datos.')
        else:
            return True
        return False

    # ---------- dueños ----------
    def _cargar_duenio(self, archivo, numero, fila, crear_accesos, resumen):
        tipo = _sin_tildes(fila['tipo'])
        try:
            if tipo in ('fisica', 'f'):
                self._cargar_persona_fisica(archivo, numero, fila, crear_accesos, resumen)
            elif tipo in ('juridica', 'j'):
                self._cargar_persona_juridica(archivo, numero, fila, resumen)
            else:
                self._error(archivo, numero, f'tipo: «{fila["tipo"]}» no es válido (usar fisica o juridica).')
        except _DatoInvalido as error:
            self._error(archivo, numero, str(error))

    def _faltan(self, archivo, numero, fila, obligatorios):
        faltan = [c for c in obligatorios if not fila[c]]
        if faltan:
            self._error(archivo, numero, f'falta {", ".join(faltan)}.')
        return bool(faltan)

    def _cargar_persona_fisica(self, archivo, numero, fila, crear_accesos, resumen):
        if self._faltan(archivo, numero, fila, ('nombre', 'apellido', 'dni', 'cuit_cuil', 'fecha_nacimiento')):
            return
        dni = _digitos(fila['dni'])
        if PersonaFisica.objects.filter(dni=dni).exists():
            resumen['duenios_existentes'] += 1
            return
        persona = PersonaFisica(
            nombre=fila['nombre'], apellido=fila['apellido'], dni=dni,
            cuit_cuil=_digitos(fila['cuit_cuil']), fecha_nacimiento=_fecha(fila['fecha_nacimiento']),
            email=fila['email'], telefono=fila['telefono'], direccion=fila['direccion'],
        )
        if not self._guardar(archivo, numero, persona):
            return
        resumen['duenios_nuevos'] += 1
        if crear_accesos:
            try:
                _, clave = crear_acceso(persona)
            except ValidationError as error:
                self._error(archivo, numero, f'no se pudo crear la cuenta: {_mensaje(error)}')
            else:
                if clave:
                    self.cuentas.append((persona.dni, f'{persona.apellido}, {persona.nombre}', clave))

    def _cargar_persona_juridica(self, archivo, numero, fila, resumen):
        if self._faltan(archivo, numero, fila, ('nombre', 'cuit_cuil')):
            return
        cuit = _digitos(fila['cuit_cuil'])
        if PersonaJuridica.objects.filter(cuit_cuil=cuit).exists():
            resumen['duenios_existentes'] += 1
            return
        persona = PersonaJuridica(
            nombre=fila['nombre'], cuit_cuil=cuit,
            email=fila['email'], telefono=fila['telefono'], direccion=fila['direccion'],
        )
        if self._guardar(archivo, numero, persona):
            resumen['duenios_nuevos'] += 1

    # ---------- mascotas ----------
    def _buscar_duenio(self, clave):
        """Busca un dueño por DNI (7-8 dígitos) o por CUIT/CUIL (11). Devuelve (dueño, error)."""
        numero = _digitos(clave)
        if len(numero) in (7, 8):
            persona = PersonaFisica.objects.filter(dni=numero).first()
            return persona, None if persona else f'no hay ningún dueño con DNI {numero}.'
        if len(numero) == 11:
            duenio = Duenio.objects.filter(cuit_cuil=numero).first()
            return duenio, None if duenio else f'no hay ningún dueño con CUIT/CUIL {numero}.'
        return None, f'«{clave}» no es un DNI ni un CUIT/CUIL.'

    def _buscar_raza(self, fila):
        especie = Especie.objects.filter(nombre__iexact=fila['especie']).first()
        if especie is None:
            disponibles = ', '.join(Especie.objects.values_list('nombre', flat=True)) or 'ninguna cargada'
            raise _DatoInvalido(f'la especie «{fila["especie"]}» no existe (hay: {disponibles}).')
        nombre_raza = fila['raza'] or 'Mestizo'
        raza = Raza.objects.filter(especie=especie, nombre__iexact=nombre_raza).first()
        if raza is None:
            raise _DatoInvalido(f'la raza «{nombre_raza}» no existe para la especie {especie.nombre}.')
        return raza

    def _cargar_mascota(self, archivo, numero, fila, resumen):
        try:
            self._cargar_mascota_validada(archivo, numero, fila, resumen)
        except _DatoInvalido as error:
            self._error(archivo, numero, str(error))

    def _cargar_mascota_validada(self, archivo, numero, fila, resumen):
        if self._faltan(archivo, numero, fila, ('nombre', 'especie', 'sexo', 'dueno_principal')):
            return

        principal, problema = self._buscar_duenio(fila['dueno_principal'])
        if problema:
            self._error(archivo, numero, f'dueno_principal: {problema}')
            return
        otros = []
        for clave in filter(None, (_limpiar(c) for c in fila['otros_duenios'].split('|'))):
            otro, problema = self._buscar_duenio(clave)
            if problema:
                self._error(archivo, numero, f'otros_duenios: {problema}')
                return
            if otro.pk != principal.pk and all(otro.pk != ya.pk for ya in otros):
                otros.append(otro)

        if Mascota.objects.filter(
            nombre__iexact=fila['nombre'],
            mascota_duenios__duenio=principal, mascota_duenios__es_principal=True,
        ).exists():
            resumen['mascotas_existentes'] += 1
            return

        mascota = Mascota(
            nombre=fila['nombre'], raza=self._buscar_raza(fila), sexo=_sexo(fila['sexo']),
            fecha_nacimiento=_fecha(fila['fecha_nacimiento']), peso=_peso(fila['peso']),
            color=fila['color'], microchip=fila['microchip'] or None, castrado=_si_no(fila['castrado']),
        )
        if not self._guardar(archivo, numero, mascota):
            return
        MascotaDuenio.objects.create(mascota=mascota, duenio=principal, es_principal=True)
        for otro in otros:
            MascotaDuenio.objects.create(mascota=mascota, duenio=otro, es_principal=False)
        resumen['mascotas_nuevas'] += 1

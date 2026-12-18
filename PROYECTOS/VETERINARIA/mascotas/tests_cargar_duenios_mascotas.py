import tempfile
from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase

from accesos.models import PerfilSeguridad
from duenios.models import Duenio, PersonaFisica, PersonaJuridica

from .models import Mascota, MascotaDuenio

COLS_DUENIOS = 'tipo,nombre,apellido,dni,cuit_cuil,fecha_nacimiento,email,telefono,direccion\n'
COLS_MASCOTAS = ('nombre,especie,raza,sexo,fecha_nacimiento,peso,color,microchip,castrado,'
                 'dueno_principal,otros_duenios\n')

# Una persona física y una jurídica válidas (los CUIT/CUIL tienen dígito verificador correcto).
ANA = 'fisica,Ana,Pérez,30214587,20302145874,1983-03-14,ana@example.com,2214567890,Calle 7\n'
LUIS = 'fisica,Luis,Gómez,33458216,27334582162,1988-07-02,,,\n'
REFUGIO = 'juridica,Refugio Patitas,,,30307123459,,,,\n'


def cargar(**kwargs):
    salida = StringIO()
    call_command('cargar_duenios_mascotas', stdout=salida, **kwargs)
    return salida.getvalue()


class CSVs:
    """Un par de CSV en una carpeta temporal, para probar el comando con contenido propio."""

    def __init__(self, duenios=COLS_DUENIOS + ANA, mascotas=COLS_MASCOTAS):
        self.duenios, self.mascotas = duenios, mascotas

    def __enter__(self):
        self._dir = tempfile.TemporaryDirectory()
        carpeta = Path(self._dir.name)
        (carpeta / 'duenios.csv').write_text(self.duenios, encoding='utf-8')
        (carpeta / 'mascotas.csv').write_text(self.mascotas, encoding='utf-8')
        return {'duenios': str(carpeta / 'duenios.csv'), 'mascotas': str(carpeta / 'mascotas.csv')}

    def __exit__(self, *exc):
        self._dir.cleanup()


class ConArchivosPorDefectoTests(TestCase):
    def setUp(self):
        call_command('cargar_especies_razas', stdout=StringIO())

    def test_carga_los_dos_archivos_por_defecto(self):
        salida = cargar()
        self.assertEqual(PersonaFisica.objects.count(), 16)
        self.assertEqual(PersonaJuridica.objects.count(), 3)
        self.assertEqual(Mascota.objects.count(), 31)
        self.assertIn('Dueños: 19 nuevos, 0 existentes', salida)
        self.assertIn('Mascotas: 31 nuevas, 0 existentes', salida)

    def test_correrlo_dos_veces_no_duplica(self):
        cargar()
        salida = cargar()
        self.assertEqual(Duenio.objects.count(), 19)
        self.assertEqual(Mascota.objects.count(), 31)
        self.assertIn('Dueños: 0 nuevos, 19 existentes', salida)
        self.assertIn('Mascotas: 0 nuevas, 31 existentes', salida)

    def test_cada_mascota_tiene_un_unico_responsable_principal(self):
        cargar()
        for mascota in Mascota.objects.all():
            with self.subTest(mascota=mascota.nombre):
                self.assertEqual(mascota.mascota_duenios.filter(es_principal=True).count(), 1)

    def test_una_mascota_con_dos_duenios(self):
        cargar()
        luna = Mascota.objects.get(nombre='Luna')
        principal = luna.mascota_duenios.get(es_principal=True).duenio
        otro = luna.mascota_duenios.get(es_principal=False).duenio
        self.assertEqual(principal.personafisica.dni, '33458216')
        self.assertEqual(otro.personafisica.dni, '30214587')

    def test_una_mascota_de_una_persona_juridica_se_indica_por_cuit(self):
        cargar()
        tigre = Mascota.objects.get(nombre='Tigre')
        self.assertEqual(tigre.duenios.get().nombre, 'Refugio Patitas Felices')

    def test_guarda_los_datos_de_la_mascota(self):
        cargar()
        thor = Mascota.objects.get(nombre='Thor')
        self.assertEqual(str(thor.raza), 'Canino - Labrador Retriever')
        self.assertEqual((thor.sexo, thor.castrado), ('M', True))
        self.assertEqual(thor.fecha_nacimiento, date(2019, 4, 10))
        self.assertEqual(thor.peso, Decimal('32.50'))
        self.assertEqual(thor.microchip, '981020000000101')

    def test_la_mascota_sin_microchip_queda_con_null(self):
        cargar()
        self.assertIsNone(Mascota.objects.get(nombre='Mora').microchip)

    def test_simular_no_guarda_nada(self):
        salida = cargar(simular=True)
        self.assertEqual(Duenio.objects.count(), 0)
        self.assertEqual(Mascota.objects.count(), 0)
        self.assertIn('Simulación', salida)
        self.assertIn('Dueños: 19 nuevos', salida)

    def test_por_defecto_no_crea_cuentas(self):
        cargar()
        self.assertEqual(get_user_model().objects.count(), 0)
        self.assertFalse(PersonaFisica.objects.exclude(user=None).exists())

    def test_con_crear_accesos_crea_la_cuenta_de_cada_persona_fisica(self):
        salida = cargar(crear_accesos=True)
        self.assertEqual(get_user_model().objects.count(), 16)  # las jurídicas no entran al portal
        ana = PersonaFisica.objects.get(dni='30214587')
        self.assertEqual(ana.user.username, '30214587')
        self.assertTrue(PerfilSeguridad.objects.get(user=ana.user).debe_cambiar_clave)
        self.assertIn('DNI: 30214587', salida)
        self.assertIn('Contraseña:', salida)

    def test_crear_accesos_con_simular_no_deja_cuentas(self):
        cargar(crear_accesos=True, simular=True)
        self.assertEqual(get_user_model().objects.count(), 0)


class ConArchivosPropiosTests(TestCase):
    def setUp(self):
        call_command('cargar_especies_razas', stdout=StringIO())

    def intentar(self, duenios=COLS_DUENIOS + ANA, mascotas=COLS_MASCOTAS, **kwargs):
        with CSVs(duenios, mascotas) as rutas:
            return cargar(**rutas, **kwargs)

    def assertError(self, mensaje, **archivos):
        with CSVs(**archivos) as rutas:
            with self.assertRaisesMessage(CommandError, mensaje):
                cargar(**rutas)

    def test_acepta_punto_y_coma_bom_fechas_con_barras_y_peso_con_coma(self):
        duenios = '﻿tipo;nombre;apellido;dni;cuit_cuil;fecha_nacimiento;email;telefono;direccion\n' \
                  'fisica;  Ana ;Pérez;30.214.587;20-30214587-4;14/03/1983;;;\n'
        mascotas = '﻿nombre;especie;raza;sexo;fecha_nacimiento;peso;color;microchip;castrado;' \
                   'dueno_principal;otros_duenios\n' \
                   'Thor;canino;;macho;10/04/2019;12,5;;;SÍ;30214587;\n'
        self.intentar(duenios, mascotas)
        ana = PersonaFisica.objects.get()
        self.assertEqual((ana.nombre, ana.dni, ana.cuit_cuil), ('Ana', '30214587', '20302145874'))
        self.assertEqual(ana.fecha_nacimiento, date(1983, 3, 14))
        thor = Mascota.objects.get()
        self.assertEqual(str(thor.raza), 'Canino - Mestizo')   # raza vacía: Mestizo
        self.assertEqual((thor.sexo, thor.castrado, thor.peso), ('M', True, Decimal('12.50')))

    def test_el_dueno_se_puede_indicar_por_cuil(self):
        self.intentar(mascotas=COLS_MASCOTAS + 'Thor,Canino,,M,,,,,no,20302145874,\n')
        self.assertEqual(Mascota.objects.get().duenios.get().personafisica.dni, '30214587')

    def test_una_mascota_ya_cargada_se_respeta_aunque_cambien_los_datos(self):
        fila = 'Thor,Canino,,M,,,,,no,30214587,\n'
        self.intentar(mascotas=COLS_MASCOTAS + fila)
        salida = self.intentar(mascotas=COLS_MASCOTAS + 'thor,Felino,,H,,,Blanco,,si,30214587,\n')
        self.assertEqual(Mascota.objects.count(), 1)
        self.assertEqual(Mascota.objects.get().raza.especie.nombre, 'Canino')
        self.assertIn('Mascotas: 0 nuevas, 1 existentes', salida)

    def test_dos_mascotas_con_el_mismo_nombre_de_distinto_dueno(self):
        duenios = COLS_DUENIOS + ANA + LUIS
        mascotas = COLS_MASCOTAS + 'Luna,Canino,,H,,,,,no,30214587,\nLuna,Felino,,H,,,,,no,33458216,\n'
        self.intentar(duenios, mascotas)
        self.assertEqual(Mascota.objects.filter(nombre='Luna').count(), 2)

    def test_dueno_que_ya_existia_no_se_toca(self):
        PersonaFisica.objects.create(
            nombre='Anita', apellido='Otra', dni='30214587', cuit_cuil='20302145874',
            fecha_nacimiento=date(1990, 1, 1))
        salida = self.intentar()
        self.assertEqual(PersonaFisica.objects.get().nombre, 'Anita')
        self.assertIn('Dueños: 0 nuevos, 1 existentes', salida)

    def test_archivo_inexistente(self):
        with self.assertRaisesMessage(CommandError, 'No existe el archivo'):
            cargar(duenios='no-existe.csv')

    def test_faltan_columnas(self):
        self.assertError('faltan las columnas: dni, cuit_cuil', duenios='tipo,nombre,apellido\nfisica,Ana,Pérez\n')

    # ---------- errores: no se carga nada y se informan todos juntos ----------
    def test_un_error_no_deja_cargar_nada(self):
        mascotas = COLS_MASCOTAS + 'Thor,Canino,,M,,,,,no,30214587,\nRex,Dinosaurio,,M,,,,,no,30214587,\n'
        with CSVs(mascotas=mascotas) as rutas:
            with self.assertRaisesMessage(CommandError, 'no se cargó nada'):
                cargar(**rutas)
        self.assertEqual(Duenio.objects.count(), 0)
        self.assertEqual(Mascota.objects.count(), 0)

    def test_informa_todos_los_errores_juntos_con_su_linea(self):
        mascotas = COLS_MASCOTAS + 'Rex,Dinosaurio,,M,,,,,no,30214587,\nLeo,Canino,,X,,,,,no,30214587,\n'
        with CSVs(mascotas=mascotas) as rutas:
            with self.assertRaises(CommandError) as contexto:
                cargar(**rutas)
        mensaje = str(contexto.exception)
        self.assertIn('2 error(es)', mensaje)
        self.assertIn('mascotas.csv, línea 2: la especie «Dinosaurio» no existe', mensaje)
        self.assertIn('mascotas.csv, línea 3: sexo: «X» no es válido', mensaje)

    def test_errores_en_duenios(self):
        casos = {
            'tipo: «otra» no es válido': 'otra,Ana,Pérez,30214587,20302145874,1983-03-14,,,\n',
            'falta apellido, dni': 'fisica,Ana,,,20302145874,1983-03-14,,,\n',
            'dni: El DNI debe tener 7 u 8 dígitos': 'fisica,Ana,Pérez,123,20302145874,1983-03-14,,,\n',
            'dígito verificador': 'fisica,Ana,Pérez,30214587,20302145875,1983-03-14,,,\n',
            'nombre: Sólo se permiten letras': 'fisica,An4,Pérez,30214587,20302145874,1983-03-14,,,\n',
            'no es una fecha válida': 'fisica,Ana,Pérez,30214587,20302145874,14-03-83,,,\n',
            'email': 'fisica,Ana,Pérez,30214587,20302145874,1983-03-14,no-es-mail,,\n',
            'falta cuit_cuil': 'juridica,Refugio,,,,,,,\n',
        }
        for mensaje, fila in casos.items():
            with self.subTest(mensaje=mensaje):
                self.assertError(mensaje, duenios=COLS_DUENIOS + fila)
                self.assertEqual(Duenio.objects.count(), 0)

    def test_errores_en_mascotas(self):
        casos = {
            'la raza «Pug» no existe para la especie Canino': 'Rex,Canino,Pug,M,,,,,no,30214587,\n',
            'dueno_principal: no hay ningún dueño con DNI 99999999': 'Rex,Canino,,M,,,,,no,99999999,\n',
            'otros_duenios: no hay ningún dueño con DNI 99999999': 'Rex,Canino,,M,,,,,no,30214587,99999999\n',
            'no es un DNI ni un CUIT/CUIL': 'Rex,Canino,,M,,,,,no,123,\n',
            'peso: «mucho» no es un número': 'Rex,Canino,,M,,mucho,,,no,30214587,\n',
            'La fecha de nacimiento no puede ser futura': 'Rex,Canino,,M,2999-01-01,,,,no,30214587,\n',
            'castrado: «quizás» no es válido': 'Rex,Canino,,M,,,,,quizás,30214587,\n',
            'falta dueno_principal': 'Rex,Canino,,M,,,,,no,,\n',
        }
        for mensaje, fila in casos.items():
            with self.subTest(mensaje=mensaje):
                self.assertError(mensaje, mascotas=COLS_MASCOTAS + fila)
                self.assertEqual(Mascota.objects.count(), 0)

    def test_microchip_repetido(self):
        mascotas = (COLS_MASCOTAS + 'Rex,Canino,,M,,,,123,no,30214587,\nLeo,Canino,,M,,,,123,no,30214587,\n')
        self.assertError('línea 3', mascotas=mascotas)
        self.assertEqual(MascotaDuenio.objects.count(), 0)

    def test_dni_repetido_en_el_archivo_cuenta_como_existente(self):
        salida = self.intentar(COLS_DUENIOS + ANA + ANA)
        self.assertEqual(PersonaFisica.objects.count(), 1)
        self.assertIn('Dueños: 1 nuevos, 1 existentes', salida)

    def test_con_demasiados_errores_muestra_un_resumen(self):
        filas = ''.join(f'Rex{i},Dinosaurio,,M,,,,,no,30214587,\n' for i in range(30))
        with CSVs(mascotas=COLS_MASCOTAS + filas) as rutas:
            with self.assertRaises(CommandError) as contexto:
                cargar(**rutas)
        self.assertIn('30 error(es)', str(contexto.exception))
        self.assertIn('y 5 más', str(contexto.exception))

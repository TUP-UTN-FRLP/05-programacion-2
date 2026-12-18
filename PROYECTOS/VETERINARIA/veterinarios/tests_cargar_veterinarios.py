import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import TestCase

from .models import Veterinario

ENCABEZADO = 'nombre,apellido,dni,matricula,especialidad\n'


def cargar(*args, **kwargs):
    salida = StringIO()
    call_command('cargar_veterinarios', *args, stdout=salida, **kwargs)
    return salida.getvalue()


class CSVTemporal:
    """Un CSV en un archivo temporal, para probar el comando con contenido propio."""

    def __init__(self, contenido):
        self.contenido = contenido

    def __enter__(self):
        self._dir = tempfile.TemporaryDirectory()
        ruta = Path(self._dir.name) / 'veterinarios.csv'
        ruta.write_text(self.contenido, encoding='utf-8')
        return str(ruta)

    def __exit__(self, *exc):
        self._dir.cleanup()


class CargarVeterinariosTests(TestCase):
    def test_carga_el_archivo_por_defecto(self):
        salida = cargar()
        self.assertEqual(Veterinario.objects.count(), 12)
        self.assertIn('Veterinarios nuevos: 12', salida)
        vet = Veterinario.objects.get(matricula='MP-1001')
        self.assertEqual((vet.nombre, vet.apellido, vet.especialidad), ('Laura', 'Benítez', 'Clínica general'))

    def test_la_especialidad_puede_quedar_vacia(self):
        cargar()
        self.assertEqual(Veterinario.objects.get(matricula='MP-1012').especialidad, '')

    def test_crea_la_cuenta_de_cada_veterinario_con_el_dni_como_usuario(self):
        salida = cargar()
        vet = Veterinario.objects.get(matricula='MP-1001')
        self.assertEqual(vet.user.username, vet.dni)
        self.assertTrue(vet.user.is_staff)
        self.assertFalse(vet.user.is_superuser)
        self.assertEqual(Veterinario.objects.exclude(user=None).count(), 12)
        self.assertIn(f'DNI: {vet.dni}', salida)

    def test_correrlo_dos_veces_no_duplica(self):
        cargar()
        salida = cargar()
        self.assertEqual(Veterinario.objects.count(), 12)
        self.assertIn('Veterinarios nuevos: 0', salida)

    def test_no_pisa_a_un_veterinario_existente(self):
        Veterinario.objects.create(nombre='Otro', apellido='Nombre', dni='41999999', matricula='mp-1001', especialidad='Propia')
        cargar()
        self.assertEqual(Veterinario.objects.filter(matricula__iexact='MP-1001').count(), 1)
        self.assertEqual(Veterinario.objects.get(matricula__iexact='MP-1001').apellido, 'Nombre')
        self.assertEqual(Veterinario.objects.count(), 12)

    def test_simular_no_guarda_nada(self):
        salida = cargar(simular=True)
        self.assertEqual(Veterinario.objects.count(), 0)
        self.assertIn('Simulación', salida)

    def test_acepta_punto_y_coma_bom_y_espacios_de_mas(self):
        contenido = '\ufeffnombre;apellido;dni;matricula;especialidad\n  Ana  ; Pérez  Gómez ;30111999;MP-9;  Cirugía \n;;;;\n'
        with CSVTemporal(contenido) as ruta:
            cargar(archivo=ruta)
        vet = Veterinario.objects.get()
        self.assertEqual((vet.nombre, vet.apellido, vet.matricula, vet.especialidad),
                         ('Ana', 'Pérez Gómez', 'MP-9', 'Cirugía'))

    def test_archivo_inexistente(self):
        with self.assertRaisesMessage(CommandError, 'No existe el archivo'):
            cargar(archivo='no-existe.csv')

    def test_faltan_columnas(self):
        with CSVTemporal('nombre,apellido\nAna,Pérez\n') as ruta:
            with self.assertRaisesMessage(CommandError, 'dni, matricula, especialidad'):
                cargar(archivo=ruta)

    def test_falta_un_dato_obligatorio_no_carga_nada(self):
        with CSVTemporal(ENCABEZADO + 'Ana,Pérez,30111001,MP-1,\nLuis,,30111002,MP-2,\n') as ruta:
            with self.assertRaisesMessage(CommandError, 'Línea 3: falta apellido'):
                cargar(archivo=ruta)
        self.assertEqual(Veterinario.objects.count(), 0)

    def test_matricula_repetida_en_el_archivo(self):
        with CSVTemporal(ENCABEZADO + 'Ana,Pérez,30111001,MP-1,\nLuis,Gómez,30111002,mp-1,\n') as ruta:
            with self.assertRaisesMessage(CommandError, 'ya aparece en la línea 2'):
                cargar(archivo=ruta)
        self.assertEqual(Veterinario.objects.count(), 0)

    def test_matricula_demasiado_larga(self):
        with CSVTemporal(ENCABEZADO + 'Ana,Pérez,30111001,' + 'M' * 21 + ',\n') as ruta:
            with self.assertRaisesMessage(CommandError, 'matricula puede tener hasta 20'):
                cargar(archivo=ruta)

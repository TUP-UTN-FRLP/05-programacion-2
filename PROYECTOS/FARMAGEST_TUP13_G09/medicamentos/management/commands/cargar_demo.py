from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from medicamentos.models import Medicamento
from movimientos.models import MovimientoStock
from movimientos.servicios import registrar_entrada, registrar_salida
from proveedores.models import Proveedor


def generar_cuit(base):
    """Genera un CUIT ficticio con dígito verificador válido a partir de 10 dígitos."""

    multiplicadores = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]

    suma = sum(
        int(digito) * multiplicador
        for digito, multiplicador in zip(base, multiplicadores)
    )

    verificador = 11 - (suma % 11)

    if verificador == 11:
        verificador = 0
    elif verificador == 10:
        verificador = 9

    return base + str(verificador)


# ---------------------------------------------------------------------------
# DATOS FICTICIOS
# ---------------------------------------------------------------------------
# Proveedores: (razón social, nombre de fantasía, base del CUIT, activo)
# Los dos últimos se dan de baja DESPUÉS de registrar sus entradas,
# para mostrar que la baja lógica conserva el historial.

PROVEEDORES = [
    ("Demo Droguería del Plata S.A.", "Droguería del Plata", "3071000001", True),
    ("Demo Distribuidora Farma Sur S.R.L.", "Farma Sur", "3071000002", True),
    ("Demo Laboratorios Andinos S.A.", "Andinos", "3071000003", True),
    ("Demo Droguería Río Grande S.R.L.", "", "3071000004", True),
    ("Demo Medisur Distribuciones S.A.", "Medisur", "3071000005", True),
    ("Demo Droguería La Estación S.R.L.", "", "3071000006", True),
    ("Demo Farmadist Norte S.A.", "Farmadist", "3071000007", False),
    ("Demo Distribuidora Ceres S.R.L.", "", "3071000008", False),
]

# Medicamentos:
# (nombre, laboratorio, stock inicial, mínimo, objetivo,
#  índices de proveedores asociados, movimientos)
#
# Movimientos: ("E", cantidad, índice del proveedor) o ("S", cantidad)
#
# Resultado esperado:
#   - 5 por debajo del mínimo (3 de ellos en cero)
#   - 1 justo en el mínimo (Paracetamol: 20 / 20)
#   - varios con más de un proveedor
#   - 25 entradas y 20 salidas

MEDICAMENTOS = [
    ("Paracetamol 500 mg", "Laboratorio Austral", 0, 20, 80, [0, 1],
     [("E", 60, 0), ("S", 25), ("S", 15)]),                        # 20, en el mínimo
    ("Ibuprofeno 400 mg", "Laboratorio Pampa", 0, 15, 60, [0, 2],
     [("E", 50, 2), ("S", 20)]),                                   # 30
    ("Amoxicilina 500 mg", "Química Delta", 0, 10, 40, [1],
     [("E", 30, 1), ("S", 30)]),                                   # 0, bajo mínimo
    ("Omeprazol 20 mg", "Biofarma Litoral", 0, 15, 50, [3, 4],
     [("E", 40, 3), ("E", 20, 4), ("S", 10)]),                     # 50
    ("Loratadina 10 mg", "Laboratorio Sierra", 0, 10, 40, [2],
     [("E", 25, 2), ("S", 18)]),                                   # 7, bajo mínimo
    ("Enalapril 10 mg", "Laboratorio Austral", 0, 12, 48, [0],
     [("E", 40, 0)]),                                              # 40
    ("Metformina 850 mg", "Laboratorio Pampa", 0, 20, 70, [0, 3, 5],
     [("E", 30, 5), ("S", 30)]),                                   # 0, bajo mínimo
    ("Atorvastatina 20 mg", "Química Delta", 0, 10, 40, [4],
     [("E", 35, 4), ("S", 5)]),                                    # 30
    ("Losartán 50 mg", "Biofarma Litoral", 0, 15, 60, [1, 5],
     [("E", 45, 1)]),                                              # 45
    ("Diclofenac 75 mg", "Laboratorio Sierra", 0, 10, 40, [2],
     [("E", 20, 2), ("S", 12)]),                                   # 8, bajo mínimo
    ("Cetirizina 10 mg", "Laboratorio Austral", 0, 8, 30, [3],
     [("E", 24, 3), ("S", 24)]),                                   # 0, bajo mínimo
    ("Salbutamol inhalador", "Laboratorio Pampa", 0, 5, 20, [4],
     [("E", 15, 4), ("S", 3)]),                                    # 12
    ("Levotiroxina 50 mcg", "Química Delta", 0, 10, 40, [5],
     [("E", 30, 5)]),                                              # 30
    ("Famotidina 20 mg", "Biofarma Litoral", 0, 10, 40, [0],
     [("E", 25, 0), ("S", 5)]),                                    # 20
    ("Amlodipina 5 mg", "Laboratorio Sierra", 0, 12, 50, [1],
     [("E", 40, 1)]),                                              # 40
    ("Ácido fólico 1 mg", "Laboratorio Austral", 0, 10, 40, [6],
     [("E", 30, 6), ("S", 8)]),                                    # 22, proveedor que luego se da de baja
    ("Vitamina C 500 mg", "Laboratorio Pampa", 0, 15, 60, [7, 2],
     [("E", 40, 7), ("S", 10)]),                                   # 30, proveedor que luego se da de baja
    ("Dexametasona 4 mg", "Química Delta", 0, 6, 24, [3],
     [("E", 18, 3)]),                                              # 18
    ("Hidroclorotiazida 25 mg", "Biofarma Litoral", 0, 10, 40, [4],
     [("E", 15, 4), ("S", 4)]),                                    # 11
    ("Simvastatina 20 mg", "Laboratorio Sierra", 0, 10, 40, [5],
     [("E", 30, 5), ("S", 6)]),                                    # 24
    ("Ketorolac 10 mg", "Laboratorio Austral", 0, 10, 40, [0],
     [("E", 20, 0)]),                                              # 20
    ("Montelukast 10 mg", "Laboratorio Pampa", 0, 8, 30, [1],
     [("E", 22, 1)]),                                              # 22
    ("Bisoprolol 5 mg", "Química Delta", 0, 10, 40, [2],
     [("E", 25, 2), ("S", 7)]),                                    # 18
    ("Fluconazol 150 mg", "Biofarma Litoral", 0, 5, 20, [3, 6],
     [("E", 12, 3)]),                                              # 12
    # Estos cargan stock inicial al crearse (sin entradas)
    ("Azitromicina 500 mg", "Laboratorio Sierra", 30, 8, 30, [4],
     [("S", 6)]),                                                  # 24
    ("Mupirocina crema", "Laboratorio Austral", 15, 5, 20, [5],
     [("S", 3)]),                                                  # 12
    ("Alcohol en gel 250 ml", "Laboratorio Pampa", 40, 10, 50, [0, 1],
     [("S", 12)]),                                                 # 28
    ("Gasas estériles x10", "Química Delta", 60, 20, 80, [2],
     []),                                                          # 60
    ("Suero fisiológico 500 ml", "Biofarma Litoral", 25, 10, 40, [3],
     []),                                                          # 25
    ("Termómetro digital", "Laboratorio Sierra", 8, 5, 10, [],
     []),                                                          # 8, sin proveedores
]

DIAS_DE_HISTORIAL = 30


class Command(BaseCommand):

    help = (
        "Carga proveedores, medicamentos y movimientos ficticios. "
        "Se puede ejecutar más de una vez: no duplica registros ni cambia saldos."
    )

    @transaction.atomic
    def handle(self, *args, **options):

        self.stdout.write("Cargando datos de demostración...")

        # -------------------------------------------------
        # 1. PROVEEDORES (se identifican por CUIT)
        # -------------------------------------------------
        # Todos se crean activos para poder registrar sus entradas.
        # Los que deben quedar inactivos se dan de baja al final.

        proveedores = []
        proveedores_a_dar_de_baja = []
        proveedores_nuevos = 0

        for razon_social, fantasia, base_cuit, activo in PROVEEDORES:
            cuit = generar_cuit(base_cuit)
            proveedor = Proveedor.objects.filter(cuit=cuit).first()

            if proveedor is None:
                proveedor = Proveedor(
                    razon_social=razon_social,
                    nombre_fantasia=fantasia,
                    cuit=cuit,
                    telefono="2215550000",
                    email="demo@farmagest.test",
                    direccion="La Plata, Buenos Aires",
                    activo=True,
                )
                proveedor.full_clean()
                proveedor.save()
                proveedores_nuevos += 1

                if not activo:
                    proveedores_a_dar_de_baja.append(proveedor)

            proveedores.append(proveedor)

        # -------------------------------------------------
        # 2. MEDICAMENTOS Y MOVIMIENTOS
        # -------------------------------------------------
        # Se identifican por nombre + laboratorio. Si ya existe,
        # no se toca: así una segunda ejecución no cambia saldos.

        total_movimientos = sum(len(fila[6]) for fila in MEDICAMENTOS)
        fecha_inicio = timezone.now() - timedelta(days=DIAS_DE_HISTORIAL)
        paso = timedelta(days=DIAS_DE_HISTORIAL) / (total_movimientos + 1)
        numero_movimiento = 0

        medicamentos_nuevos = 0
        entradas = 0
        salidas = 0

        for (nombre, laboratorio, stock_inicial, minimo, objetivo,
             indices, movimientos) in MEDICAMENTOS:

            if Medicamento.objects.filter(
                nombre=nombre, laboratorio=laboratorio
            ).exists():
                numero_movimiento += len(movimientos)
                continue

            medicamento = Medicamento(
                nombre=nombre,
                laboratorio=laboratorio,
                stock=stock_inicial,
                stock_minimo=minimo,
                stock_objetivo=objetivo,
            )
            medicamento.full_clean()
            medicamento.save()
            medicamento.proveedores.set(proveedores[i] for i in indices)
            medicamentos_nuevos += 1

            for movimiento_demo in movimientos:
                if movimiento_demo[0] == "E":
                    _, cantidad, indice = movimiento_demo
                    movimiento = registrar_entrada(
                        medicamento, cantidad, proveedores[indice]
                    )
                    entradas += 1
                else:
                    _, cantidad = movimiento_demo
                    movimiento, _ = registrar_salida(medicamento, cantidad)
                    salidas += 1

                # Fecha pasada y ordenada, para que el historial se vea real
                numero_movimiento += 1
                MovimientoStock.objects.filter(pk=movimiento.pk).update(
                    fecha=fecha_inicio + paso * numero_movimiento
                )

        # -------------------------------------------------
        # 3. BAJA LÓGICA DE LOS PROVEEDORES INACTIVOS
        # -------------------------------------------------

        for proveedor in proveedores_a_dar_de_baja:
            proveedor.activo = False
            proveedor.save(update_fields=["activo"])

        # -------------------------------------------------
        # 4. RESUMEN
        # -------------------------------------------------

        if proveedores_nuevos == 0 and medicamentos_nuevos == 0:
            self.stdout.write(self.style.WARNING(
                "Los datos de demostración ya estaban cargados. No se modificó nada."
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                "Datos de demostración cargados correctamente."
            ))
            self.stdout.write(f"Proveedores nuevos: {proveedores_nuevos}")
            self.stdout.write(f"Medicamentos nuevos: {medicamentos_nuevos}")
            self.stdout.write(f"Entradas registradas: {entradas}")
            self.stdout.write(f"Salidas registradas: {salidas}")

        bajo_minimo = Medicamento.objects.filter(stock__lt=F("stock_minimo"))
        self.stdout.write(
            f"Medicamentos por debajo del mínimo (toda la base): {bajo_minimo.count()}"
        )
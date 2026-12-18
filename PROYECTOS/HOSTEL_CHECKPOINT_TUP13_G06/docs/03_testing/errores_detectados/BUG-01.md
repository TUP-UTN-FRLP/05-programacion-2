# BUG-01 — Estadía muy larga deja `/reservas/` en 500 permanente

| Campo | Valor |
|---|---|
| ID | BUG-01 (B-01 de `docs/04_auditorias/AUDITORIA_mitad_2026-12-10.md`) |
| Fecha de detección | 2026-12-10 (auditoría de mitad) |
| Severidad | Bloqueante |
| Dueño | Kevin (`reservas`, `servicios.py`) |
| Estado | **CERRADO** (2026-12-10) |

## Pasos para reproducir (antes de la corrección)
1. Habitación con precio por noche $ 35.000 (la 7 de la demo).
2. Iniciar sesión como personal y dar de alta una reserva con ingreso mañana y egreso `3026-12-11` (error de un dígito en el año).
3. El POST a `reservas:crear_reserva` devuelve 302 y la reserva se guarda.
4. Abrir `/reservas/`, el detalle de la reserva o el changelist del admin.

## Esperado
El alta se rechaza con un error en el campo `egreso`, no se guarda nada y las páginas siguen respondiendo 200.

## Obtenido (antes)
La reserva se guardaba con un `total` que no entra en `max_digits=12`. Después, `GET /reservas/` daba 500 (`decimal.InvalidOperation`), igual que el detalle, la confirmación de cancelar y el changelist del admin. Como `/reservas/` es el `LOGIN_REDIRECT_URL`, todo el personal caía en un 500 al iniciar sesión. El admin no permite borrar, así que solo se arreglaba desde el shell.

## Causa
- `servicios.crear_reserva` validaba con `full_clean(exclude=["total"])` antes de calcular el total, por lo que el `max_digits` de `total` nunca se controlaba.
- El modelo no tenía tope de fechas: ni duración máxima ni anticipación máxima.
- La prueba manual original solo miró el status del POST (302) y no leyó después lo que se había creado.

## Corrección aplicada (D-45 / RV-09)
- `reservas/models.py:22-23`: constantes `ESTADIA_MAXIMA_NOCHES = 30` y `ANTICIPACION_MAXIMA_DIAS = 365`.
- `reservas/models.py:54-58`: `clean()` rechaza estadías de más de 30 noches (`errores["egreso"]`).
- `reservas/models.py:63-64`: `clean()` rechaza ingresos a más de 365 días (`errores["ingreso"]`).
- `reservas/servicios.py:57`: después de calcular el total (`servicios.py:56`), `reserva.full_clean()` sin `exclude`, que también valida `max_digits` de `total`. El `full_clean(exclude=["total"])` de `servicios.py:53` se mantiene para fallar antes con los errores de fechas.

## Tests de regresión (`reservas/tests.py`)
- `test_crear_reserva_con_egreso_lejano_no_guarda_y_listado_responde_200` (línea 400): reproduce el caso del POST y **lee** el listado.
- `test_estadia_de_31_noches_es_invalida` (98) y `test_estadia_de_30_noches_es_valida` (94).
- `test_ingreso_a_mas_de_un_anio_es_invalido` (108) y `test_ingreso_a_365_dias_es_valido` (104).
- `test_total_con_precio_con_centavos` (261), por el control del total.

Resultado: `docs/03_testing/resultados/2026-12-10_T3-4_suite_completa.txt` (`Ran 152 tests`, `OK`).

## Evidencia de cierre
- Reproducción propia después de la corrección: `docs/03_testing/pruebas_regresion/2026-12-10_BUG-01_regresion.txt`. POST con egreso 3026 a $ 35.000: 200 con error, 0 reservas guardadas; `GET /reservas/`, admin y detalle de habitación: 200; 31 noches, ~1000 años e ingreso a +400 días: `ValidationError`; 30 noches: `full_clean()` OK.
- Suite completa: 152 tests, 0 fallas.
- Las filas TC-RES correspondientes están en `docs/03_testing/matriz_de_pruebas.csv`.
- Lección: en las pruebas manuales hay que leer siempre después (listado y detalle) lo que se creó, no solo el status del POST.

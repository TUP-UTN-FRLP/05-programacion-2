# Plan de pruebas — CHECKPOINT

Responsable: Kevin (QA). Versión 2, 2026-12-17 (recuento al 2026-12-18). 707 tests: 66 en `huespedes`, 88 en `habitaciones`, 391 en `reservas` y 162 en `oficina`.

## 1. Alcance
- **Dentro:** las 4 apps, las reglas de negocio, las validaciones de los modelos, las pantallas, los permisos, las cuentas de plata, el admin, `cargar_demo` y el uso a 390 y 1366 px.
- **Fuera:** rendimiento con muchos usuarios, accesibilidad automatizada y publicación en internet.

## 2. Tipos de prueba
| Tipo | Cómo |
|---|---|
| Modelo | `full_clean()` y `assertRaises(ValidationError)`, un caso válido y uno inválido |
| Reglas | Se llama directo a las funciones de `reservas/servicios.py` |
| Cuentas | El resultado se compara con un cálculo hecho a mano |
| Pantallas | `self.client` y `reverse`: respuesta, mensaje, redirección y qué quedó en la base |
| Permisos | Se recorren las direcciones como visitante, como Recepción y como Dueño |
| Navegador | Recorridos completos en Edge con Playwright (solo en desarrollo), con capturas |

Estilo de la cátedra: `django.test.TestCase`, `setUp`, `self.client` con `reverse` y nombres `test_<hecho_en_castellano>`.

## 3. Cuándo se aprueba
1. `python manage.py test` termina en `OK`.
2. Cada regla (RN) y cada validación (RV) tiene un caso válido y uno inválido.
3. `check` sin problemas y `makemigrations --check` sin cambios pendientes.
4. Los recorridos pasan en el navegador a 390 y 1366 px.
5. Ningún error abierto que impida trabajar.

## 4. Cómo correrlas
```
python manage.py test                                # todo
python manage.py test reservas                       # una app
python manage.py test reservas.tests.CapacidadTest   # un grupo
python manage.py check
python manage.py makemigrations --check
```

## 5. Dónde se prueba cada regla
| Regla o validación | Grupo | Válido / inválido (ejemplos) |
|---|---|---|
| RN-01 egreso posterior al ingreso | `ReservaModeloTest` | `test_reserva_valida_pasa_full_clean` / `test_egreso_igual_al_ingreso_es_invalido` |
| RN-02 sin cruces | `DisponibilidadTest`, `DisponibilidadFase2Test` | se entra el día en que otra persona se va / fechas que se cruzan |
| RN-03 capacidad | `CapacidadTest` | igual a la capacidad / una persona de más |
| RN-04 total | `TotalTest`, `CotizacionTest`, `PreciosTest` | suma de noches y temporada, contra una cuenta a mano |
| Descuento del Dueño | `DescuentoTest`, `DescuentoVistaTest` | un monto menor que el total / más que el total o menos que lo pagado |
| Promoción | `PromocionTest` | una por fechas / fechas con precios distintos o encima de otra promoción |
| RV-01 a RV-03 | `HuespedModeloTest`, `HuespedSinDocumentoTest` | documento, nombre y país |
| RV-04 a RV-06 | `HabitacionModeloTest`, `PlazasMaximasTest` | número, camas, personas y precio |
| RV-07 a RV-09 | `ReservaModeloTest` | 30 y 31 noches, hoy y ayer, 365 días y más |
| RV-10, RV-11 | `PagoModeloTest`, `ValidarComprobanteTest` | monto; PDF real y archivo disfrazado |
| RV-12 | `PedidoModeloTest`, `PedidoNoOcupaLugarTest` | segundo pedido pasa, tercero no |
| RV-13 a RV-15 | `GastoYCategoriaTest`, `ResenaModeloTest`, `ActividadModeloTest` | montos, fechas, puntaje y textos |
| RV-16 | `EventoModeloTest` | un evento válido / sin nombre, para una sola persona, fechas al revés |
| RV-17 | `AcompananteTest` | nombre y apellido sin documento / sin apellido, más nombres que personas |
| RV-18 | `MiPaginaTest`, `FechaEspecialTest` | hoy / ayer, textos vacíos, salida antes de la llegada |
| RV-19 | `CajaTest` | coincide, o no coincide con aclaración / no coincide sin aclaración, monto negativo |
| Eventos | `OpcionesParaEventoTest`, `CrearEventoTest` | entran todos, de la más barata a la más cara / no entran, o una habitación se ocupó: no se guarda nada |
| Baja automática | `BajaAutomaticaTest` | con otra reserva sigue activo / era la única y queda de baja |
| Formulario sin token CSRF | `ProteccionCsrfTest` | 403 y nada cambia |

La lista completa, grupo por grupo, está en `matriz_de_pruebas.csv` y `.xlsx`.

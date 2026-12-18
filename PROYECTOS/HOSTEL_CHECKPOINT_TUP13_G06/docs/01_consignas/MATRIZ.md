# Matriz de cumplimiento — CHECKPOINT

Una fila por ítem de la rúbrica y de la guía. Versión 2, 2026-12-17.
**APROBADO** = con evidencia para abrir hoy · **PARCIAL** = falta lo que dice la fila · **PENDIENTE** = todavía no se hizo. La columna "Req." remite a [`REQUISITOS.md`](REQUISITOS.md).

## Rúbrica (100 puntos + 5 de bonus)

### R1 · Presentación y documentación (15)
| ID | Requisito | Dueño | Req. | Estado | Evidencia |
|---|---|---|---|---|---|
| R1.1 | README: objetivo, funciones y capturas | Julián | RT-14 | APROBADO | `README.md` §1 a §3 |
| R1.2 | Instalación paso a paso, probada desde cero | Kevin | RT-14 | APROBADO | `README.md` §4 · `docs/03_testing/resultados/2026-12-17_v2_desde_cero.txt` |
| R1.3 | Ejecución y cómo correr los tests | Kevin | RT-08, RT-14 | APROBADO | `README.md` §5 y §6 |
| R1.4 | Roles, dependencias y carpetas | Julián | RT-14, RT-15 | APROBADO | `README.md` §7, §8 y §12 · `requirements.txt` |
| R1.5 | Manual técnico coherente con el código | Lucio | RT-14 | APROBADO | `docs/05_manual/MANUAL_TECNICO.md` |
| R1.6 | Cada integrante explica los objetivos y la estructura | Todos | — | PARCIAL | Se demuestra en los simulacros y en la exposición |

### R2 · Trabajo en equipo y roles (15)
| ID | Requisito | Dueño | Req. | Estado | Evidencia |
|---|---|---|---|---|---|
| R2.1 | Roles por escrito | Julián | RT-15 | APROBADO | `README.md` §12 · `docs/02_planificacion/REPARTO_TAREAS.md` |
| R2.2 | Cada integrante es dueño de una parte y la puede explicar | Todos | RT-15 | PARCIAL | Reparto hecho; falta demostrarlo en los simulacros |
| R2.3 | Guion con unos 5 minutos y medio por integrante | Todos | RT-15 | PARCIAL | Está escrito para la versión anterior: hay que actualizarlo antes de exponer |
| R2.4 | Cada uno responde preguntas fuera de su parte | Todos | RT-15 | PENDIENTE | Ronda cruzada de simulacros |

### R3 · Uso de Model (20)
| ID | Requisito | Dueño | Req. | Estado | Evidencia |
|---|---|---|---|---|---|
| R3.1 | Cada modelo tiene una función real | Julián | RF-01 a RF-06 | APROBADO | Manual §2 · `DECISIONES.md` D-05, D-71, D-84, D-91 |
| R3.2 | Al menos una ForeignKey y una ManyToMany con sentido | Lucio | RF-06 | APROBADO | `Reserva.huesped` y `Reserva.habitacion` · `Habitacion.comodidades`, que usa el filtro de `habitaciones/views.py` (`catalogo`) |
| R3.3 | `on_delete` a conciencia y `related_name` | Julián | RT-13 | APROBADO | `PROTECT` en los datos con historia y `CASCADE` solo en `FotoHabitacion` (D-73) · Manual §2 |
| R3.4 | Tipos correctos | Kevin | RN-04, RT-13 | APROBADO | `DecimalField` en todos los montos, `choices` en los estados y `auto_now_add` en las fechas de carga |
| R3.5 | `__str__`, `Meta.ordering` y `verbose_name` | Julián | RT-13 | APROBADO | Los 4 `models.py` |
| R3.6 | Migraciones al día | Julián | RT-13 | APROBADO | `*/migrations/` · `makemigrations --check` limpio en `resultados/2026-12-17_v2_eventos_desde_cero.txt` |

### R4 · Uso de Views y lógica (20)
| ID | Requisito | Dueño | Req. | Estado | Evidencia |
|---|---|---|---|---|---|
| R4.1 | Elección de vistas justificada | Julián | RT-03 | APROBADO | Todas son funciones: D-11, según `cap18:753` |
| R4.2 | Sin reglas en los templates ni en las vistas | Lucio | RT-06, RT-07 | APROBADO | Reglas en `reservas/servicios.py`; validaciones en `clean()` y `validaciones.py` |
| R4.3 | Sin código repetido | Kevin | RT-03 | APROBADO | Un solo lugar para el precio (`cotizar`), para escribir la plata (`en_pesos`) y para la consulta de cruces (`reservas_que_se_cruzan`) |
| R4.4 | `get_object_or_404`, `redirect` después del POST y mensajes | Julián | RT-03, RF-12 | APROBADO | Los 4 `views.py` · `ReservaVistasTest`, `HuespedVistasTest`, `HabitacionVistasTest` |

### R5 · Funcionalidad general (20)
| ID | Requisito | Dueño | Req. | Estado | Evidencia |
|---|---|---|---|---|---|
| R5.1 | CRUD completo y probado | Kevin | RF-01 a RF-05 | APROBADO | `docs/03_testing/matriz_de_pruebas.csv`: 156 filas, todas PASA |
| R5.2 | Baja con confirmación y por POST | Lucio | RF-04, RF-05 | APROBADO | `templates/confirmar_accion.html` · los `*VistasTest` prueban que el GET no cambia nada |
| R5.3 | URLs legibles, con `app_name` y `name` | Lucio | RT-04 | APROBADO | Los 4 `urls.py` · Manual §4 |
| R5.4 | 404 y 403 propios; ningún botón sin acción | Lucio | RT-12 | APROBADO | `templates/404.html`, `403.html`, `403_csrf.html`, `500.html` · captura `390_recepcion_403.jpg` |
| R5.5 | Datos de ejemplo para la demo | Kevin | RF-11 | APROBADO | `cargar_demo` · `CargarDemoTest` · `resultados/2026-12-17_v2_desde_cero.txt` |

### R6 · Diseño web y usabilidad (10)
| ID | Requisito | Dueño | Req. | Estado | Evidencia |
|---|---|---|---|---|---|
| R6.1 | `base.html` con bloques | Lucio | RT-05 | APROBADO | `templates/base.html` (`titulo` y `contenido`) |
| R6.2 | Partes reutilizables | Lucio | RT-05 | APROBADO | `templates/_*.html` |
| R6.3 | Se adapta al celular | Lucio | RT-10 | APROBADO | `docs/03_testing/evidencia/v2_fase4/`, a 390 y 1366 px |
| R6.4 | Vacío, error y éxito a la vista | Lucio | RF-12 | APROBADO | `_estado_vacio.html`, `_errores_formulario.html`, `_mensajes.html` · captura `390_pago_sin_revisar.jpg` |

### R7 · Bonus (hasta 5)
| ID | Requisito | Dueño | Req. | Estado | Evidencia |
|---|---|---|---|---|---|
| R7.1 | +2 Admin personalizado | Julián | RF-10 | APROBADO | Los 4 `admin.py` · Manual §8 |
| R7.2 | +2 Login y logout | Julián | RF-08 | APROBADO | `AutenticacionTest`, `PermisosDeOficinaTest` · Manual §6 y §7 |
| R7.3 | +1 Identidad visual | Lucio | RT-16 | APROBADO | `static/` · `docs/02_planificacion/DISENO_VISUAL.md` |

## Guía de la cátedra: proyecto 11, Hostel
| ID | Requisito | Dueño | Req. | Estado | Evidencia |
|---|---|---|---|---|---|
| G1 | 3 apps con dependencia en una sola dirección | Julián | RT-01 | APROBADO | `DireccionDeImportsTest`. `oficina` es un agregado que ninguna de las 3 nombra (D-65) |
| G2 | CRUD de `Huesped` y `Habitacion`; alta, listado y detalle de `Reserva` | Kevin | RF-01 a RF-03 | APROBADO | Los `urls.py` y los `*VistasTest` |
| G3 | `base.html` con `extends`, menú y `messages` | Lucio | RT-05 | APROBADO | `templates/base.html`, `_navbar.html`, `_menu_personal.html`, `_mensajes.html` |
| G4 | Validaciones en el modelo | Julián | RT-06, RV-01 a RV-19 | APROBADO | `clean()` y `validaciones.py` · `HuespedModeloTest`, `HabitacionModeloTest`, `ReservaModeloTest` |
| G5 | 2 o 3 reglas en `servicios.py`, ninguna en las vistas | Kevin | RT-07, RN-02 a RN-04 | APROBADO | `validar_disponibilidad`, `validar_capacidad`, `calcular_total` (D-104) |
| G6 | 15 tests o más, válido e inválido | Kevin | RT-08 | APROBADO | 707: `resultados/2026-12-18_entrega_suite_detalle.txt` |
| G7 | `python manage.py cargar_demo` | Kevin | RF-11 | APROBADO | `resultados/2026-12-17_v2_desde_cero.txt` |
| G8 | Admin de las 3 entidades | Julián | RF-09 | APROBADO | `huespedes/admin.py`, `habitaciones/admin.py`, `reservas/admin.py` |
| G9 | README con tema, apps, entidades, reglas y tests | Julián | RT-14 | APROBADO | `README.md` §1, §3 y §6 |
| G10 | Trabajo repartido | Todos | RT-15 | APROBADO | `REPARTO_TAREAS.md`. Sin commits: el equipo no usó git (D-04) |

## Resumen
| Bloque | Ítems | Aprobado | Parcial | Pendiente |
|---|---|---|---|---|
| R1 a R6 | 29 | 25 | 3 | 1 |
| R7 (bonus) | 3 | 3 | 0 | 0 |
| G1 a G10 | 10 | 10 | 0 | 0 |
| **Total** | **42** | **38** | **3** | **1** |

Lo que falta no es código: son los simulacros y el guion de la exposición.

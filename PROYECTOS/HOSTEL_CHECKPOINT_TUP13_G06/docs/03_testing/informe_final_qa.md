# Informe final de QA — CHECKPOINT

Responsable: Kevin (QA). 2026-12-17, con la verificación del zip de entrega del 2026-12-18. Ver también el [plan](plan_de_pruebas.md) y la [matriz](matriz_de_pruebas.csv).

## 1. Resultado
| Control | Resultado | Evidencia |
|---|---|---|
| Suite automática | **707 de 707** en verde (66 + 88 + 391 + 162) | [detalle, test por test](resultados/2026-12-18_entrega_suite_detalle.txt) |
| `check` y `makemigrations --check` | Sin problemas ni cambios pendientes | [salida](resultados/2026-12-18_entrega_desde_cero.txt) |
| Instalación desde cero con el zip de entrega | Bien: entorno nuevo, base nueva, demo cargada dos veces sin duplicar, 707 de 707 | [salida](resultados/2026-12-18_entrega_desde_cero.txt) |
| Recorridos en el navegador | 29 de 29 | [circuito y página](evidencia/v2_fase4/), [mejoras](evidencia/v2_mejoras/), [eventos, Mi página y caja](evidencia/v2_eventos/) |

## 2. Lo que pide la guía
| Mínimo | Resultado |
|---|---|
| 15 tests o más con `TestCase` | 707 |
| Un grupo por app | 4 archivos `tests.py` |
| Cada regla y cada validación con un caso válido y uno inválido | RN-01 a RN-04 y RV-01 a RV-19 |

## 3. Recorridos en el navegador (390 y 1366 px)
| Recorrido | Resultado |
|---|---|
| Pedido del visitante → aceptación → pago sin revisar (rechazado) → pago revisado → confirmada → llegada → salida | Bien |
| Cambiar las fechas encima de otra reserva | Rechazado, con el motivo |
| Recepción entra por la dirección a Números, empleados, gastos e historial | 403 en todas |
| Alta de una persona, acceso, aumento de sueldo y baja | Bien; después de la baja no puede entrar |
| Grupo de 14 personas | Muestra qué habitaciones juntar y arma el mensaje de WhatsApp |
| Opinión con su enlace | No se ve hasta que el Dueño la publica; un enlace cortado da 404 |
| 10 personas mandan la misma reserva a la vez | Se guarda una; las otras 9 vuelven a la búsqueda |
| Reserva para alguien que ya vino | Con un nombre repetido pide elegir; no adivina |
| Marcar como lista una habitación ocupada | Avisa quién la tiene y pide confirmar |
| Hojas del día, ficha para firmar y lista para anotarse | Salen en blanco y sin el menú |
| Descuento del Dueño | Baja el total; Recepción no ve la opción |
| Promoción creada desde un hueco de poca gente | Cambia el precio y deja el mensaje listo por WhatsApp y por mail. Recepción recibe 403 |
| Evento para 26 personas | 5 opciones de precio creciente; la respuesta pegada llena el formulario; una seña confirma las 5 habitaciones |
| Lista con 24 nombres para 23 lugares | Carga 23 y avisa quién no entra |
| Evento para 66 personas sin lugar | Dice cuántas entran y ofrece otras fechas |
| Cancelar el evento | Las habitaciones quedan libres, el titular queda de baja y avisa la plata a devolver |
| Mi página | Al elegir Navidad cambia la portada |
| Cierre de caja que no coincide | Pide la aclaración antes de cerrar |
| Todas las pantallas | Ninguna se corre de costado |

## 4. Errores encontrados y corregidos
| Error | Estado |
|---|---|
| [BUG-01](errores_detectados/BUG-01.md): una estadía muy larga rompía el listado de reservas | Corregido, con tests |
| [BUG-02](errores_detectados/BUG-02.md): el código de una tarjeta de regalo quedaba en el historial | Corregido; después se sacó la función |
| [BUG-03](errores_detectados/BUG-03.md): una actividad guardada se podía mover a un día pasado | Corregido, con tests |
| Un huésped sin documento aparecía como "None" en el listado | Corregido, con test |

No hay errores abiertos.

## 5. Límites
- Dos reservas exactamente simultáneas no se prueban en la suite. Se probó a mano contra el sitio: de 10 envíos a la vez quedó una sola reserva, antes de las últimas mejoras ([salida](resultados/2026-12-17_v2_desde_cero.txt)).
- Solo se probó en Edge. No se probó en Firefox ni Safari.
- `check --deploy` da 4 avisos, todos de HTTPS. No se publica en internet.
- Si se achica la capacidad de una habitación, las reservas ya hechas no cambian (D-47).

## 6. Veredicto
**APROBADO.**

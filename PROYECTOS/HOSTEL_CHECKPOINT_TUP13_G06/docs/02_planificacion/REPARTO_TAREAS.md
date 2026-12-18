# REPARTO DE TAREAS — CHECKPOINT
> Sin git (D-04): este archivo es el registro de quién hizo qué. Cada tarea tiene **un** responsable.
> Base del reparto (CLAUDE.md, Equipo): **Julián** = backend, config, `huespedes`, login, admin · **Lucio** = frontend/UX, `habitaciones`, catálogo · **Kevin** = QA, `reservas`, `servicios.py`, tests, `cargar_demo`.
> Algunos archivos que se nombran (auditorías, informes, material de defensa) son internos del equipo y no van en la entrega (D-106).
> Documentación: cada uno documenta lo suyo; README → Julián, manual técnico → Lucio, testing/QA → Kevin.

| Etapa | Tarea | Responsable | Archivos | Estado |
|---|---|---|---|---|
| E0 | Preparar entorno, estructura de carpetas y `.gitignore` | Julián | `.gitignore`, `docs/` | HECHO |
| E0 | Inventario del material de la cátedra | Kevin | `docs/00_catedra/INVENTARIO.md` | HECHO |
| E0 | Matriz de cumplimiento (rúbrica + guía) | Lucio | `docs/01_consignas/MATRIZ.md` | HECHO |
| E1 | Análisis del BANCO Django y apuntes → DIGEST, trazabilidad, faltantes | Julián | `docs/00_catedra/{ANALISIS_REPOS,DIGEST,TRAZABILIDAD,FALTANTES}.md` | HECHO |
| E1 | Análisis de proyectos de alumnos (referencia secundaria) | Lucio | `docs/00_catedra/ANALISIS_REPOS_ALUMNOS.md` | HECHO |
| E1 | Requisitos (RF/RN/RV/RT) con fuente y vínculo con la matriz | Kevin | `docs/01_consignas/REQUISITOS.md`, `MATRIZ.md` | HECHO |
| E1 | Convenciones de la cátedra en CLAUDE.md | Lucio | `CLAUDE.md` | HECHO |
| E2 | Arquitectura: modelos, servicios, contrato de URLs, plan de construcción | Julián | `docs/02_planificacion/ARQUITECTURA.md`, `DECISIONES.md` | HECHO |
| E2 | Sistema de diseño: marca, logo SVG, paleta AA, componentes, wireframes | Lucio | `docs/02_planificacion/DISENO_VISUAL.md` | HECHO |
| E2 | Contrato de tests (94 casos, válido/inválido por regla y validación) y revisión de reglas RN-01 a RN-04 | Kevin | `ARQUITECTURA.md` §4 y §11 | HECHO |
| E2 | Trazabilidad de técnicas `[EXTERNO]` de E2 | Julián | `docs/00_catedra/TRAZABILIDAD.md` | HECHO |
| E2 | Correcciones de la auditoría de arquitectura en el diseño visual | Lucio | `DISENO_VISUAL.md` | HECHO |
| E3 T0 | Proyecto Django, settings por `.env`, URLs raíz, esqueleto de apps, rutas provisorias de reservas | Julián | `config/*`, `requirements.txt`, `.env.example`, `*/urls.py` | HECHO (`check` 0 issues) |
| E3 T1.A | App `huespedes` (modelo, validaciones, forms, vistas, URLs, admin) | Julián | `huespedes/*.py` | HECHO (check OK, 0 dependencias; vistas esperan templates) |
| E3 T1.B | Tests de `huespedes` | Julián | `huespedes/tests.py` | HECHO (20/22 verdes; 2 esperan login.html de T2.E) |
| E3 T1.C | Templates de `huespedes` | Julián | `templates/huespedes/*` | HECHO |
| E3 T1.D | App `habitaciones` (portada, catálogo, gestión, comodidades) | Lucio | `habitaciones/*.py` | HECHO |
| E3 T1.E | Base visual, includes, páginas generales y templates de `habitaciones` | Lucio | `static/**`, `templates/*.html`, `templates/habitaciones/*` | HECHO (18 templates compilan; responsive pendiente T3) |
| E3 T1.F | Tests de `habitaciones` | Lucio | `habitaciones/tests.py` | HECHO (33/33 verdes) |
| E3 T1.G | Tests de `reservas` desde el contrato (TDD, en rojo hasta T2) | Kevin | `reservas/tests.py` | HECHO (69 tests escritos antes del código; verdes desde T2) |
| E3 T1 cierre | Migraciones huespedes/habitaciones, tests (53/55 verdes), dependencias = 0 | Julián | `*/migrations/0001_initial.py`, `docs/03_testing/resultados/2026-12-10_T1_huespedes_habitaciones.txt` | HECHO |
| E3 T2.A | App `reservas` + `servicios.py` | Kevin | `reservas/{models,servicios,forms,views,urls,apps}.py` | HECHO |
| E3 T2.B | `cargar_demo` + `CargarDemoTest` | Kevin | `reservas/management/**`, `reservas/tests.py` (al final) | HECHO (3/3 verdes; idempotente) |
| E3 T2.C | Templates de `reservas` | Kevin | `templates/reservas/*` | HECHO (render 200 con datos demo) |
| E3 T2.D | Admin de `habitaciones` | Julián | `habitaciones/admin.py` | HECHO (check OK) |
| E3 T2.E | Login y marca del admin | Julián | `templates/registration/login.html`, `templates/admin/base_site.html` | HECHO (HuespedLoginTest verde) |
| E3 T2.F | Admin de `reservas` | Julián | `reservas/admin.py` | HECHO (check OK) |
| E3 T2 cierre | Migración de reservas, suite completa (127/127 verdes), `cargar_demo` 2 veces sin duplicar, recorrido de 32 URLs con datos demo | Kevin | `reservas/migrations/0001_initial.py`, `docs/03_testing/resultados/2026-12-10_T2_*.txt` | HECHO |
| E3 T3.1 | Auditoría de mitad (agente independiente) | — | `docs/04_auditorias/AUDITORIA_mitad_2026-12-10.md` | HECHO (APROBADO CON CORRECCIONES: B-01, M-01, M-02, 12 m; 74+5 hoy) |
| E3 T3.2 | Pulido responsive, 500 propio, estados vacío/error/éxito, capturas | Lucio | `templates/**`, `static/**`, `docs/03_testing/evidencia/*` | HECHO (71 capturas reales, 0 px de desborde, 403/500 propios, m-08/09/11) |
| E3 T3.3 | Regresión completa y cobertura RN/RV | Kevin | `docs/03_testing/resultados/*`, `docs/03_testing/matriz_de_pruebas.csv` | HECHO (127/127; 0 bugs; 5 huecos de cobertura para T3.4) |
| E3 T3.4-K | B-01 (RV-09: 30 noches, 365 días; full_clean tras el total), formato del total, tests de bordes y admin de reservas | Kevin | `reservas/{models,servicios,views,tests}.py` | HECHO (suite 152/152) |
| E3 T3.4-J | m-02 errores de huésped, bordes RV-01, admin sin borrado (D-46) y tests del admin | Julián | `huespedes/*.py`, `habitaciones/admin.py` | HECHO |
| E3 T3.4-L | m-01 comodidad vacía, bordes RV-05/06, aviso de baja (D-47), tests del admin de habitaciones | Lucio | `habitaciones/{models,views,tests}.py` | HECHO |
| E3 T3.4-T | m-07 trazabilidad de técnicas nuevas | Lucio | `docs/00_catedra/TRAZABILIDAD.md` | HECHO (14 filas; recuento: 59 filas, 39 [EXTERNO]) |
| E3 T3.4-D | RV-09 en REQUISITOS y ARQ, D-45 a D-48, conteos de tests (m-06) | Julián | `REQUISITOS.md`, `DECISIONES.md` | HECHO |
| E3 T3.4-Q | M-01: BUG-01 cerrado, informe de regresión corregido, matriz de pruebas en 152 filas | Kevin | `errores_detectados/BUG-01.md`, `pruebas_regresion/2026-12-10_BUG-01_regresion.txt`, `INFORME_REGRESION_E3.md`, `matriz_de_pruebas.csv` | HECHO |
| E3 cierre-M | M-02: MATRIZ con estado y evidencia real | Julián | `docs/01_consignas/MATRIZ.md` | HECHO (31 APROBADO, 4 PARCIAL, 7 PENDIENTE tras R4.3; recontado por el Director) |
| E3 tutor-J | Explicación para defender `huespedes`, config, login y admin | Julián | `docs/07_defensa/explicaciones/huespedes.md` | HECHO |
| E3 tutor-L | Explicación para defender `habitaciones` e identidad visual | Lucio | `docs/07_defensa/explicaciones/habitaciones.md` | HECHO (refs verificadas por el Director) |
| E3 tutor-K | Explicación para defender `reservas`, servicios y testing | Kevin | `docs/07_defensa/explicaciones/reservas.md` | HECHO (refs verificadas por el Director) |
| E3 R4.3 | Helper `mostrar_errores` para el bloque de mensajes repetido | Kevin | `reservas/views.py` | HECHO (83/83) |
| E3 informe | Informe de etapa, ESTADO, MATRIZ recontada | Julián | `ETAPA_3_construccion.md`, `ESTADO.md`, `MATRIZ.md` | HECHO |
| E4 QA | Suite, regresión de bugs, flujos críticos (escritorio y móvil), plan de pruebas, informe final, matriz .xlsx | Kevin | `docs/03_testing/**` | HECHO (152/152; 34/34 pasos de flujo en 1280 y 375; 0 bugs nuevos; db restaurada) |
| E4 auditoría | Auditoría de preentrega (rúbrica completa, G1-G10) | — (auditor independiente) | `docs/04_auditorias/AUDITORIA_preentrega_2026-12-10.md` | HECHO (APROBADO CON CORRECCIONES, 84+5; M-P1 + 8 m) |
| E4 fix-L | m-P1 tope 999 del número, m-P2 título de edición, m-P7 templates | Lucio | `habitaciones/{models,views,tests}.py`, `migrations/0002`, `portada.html`, `listar_comodidades.html`, `checkpoint.css` | HECHO (42/42) |
| E4 fix-J | m-P2 título de edición, m-P8 páginas de contraseña propias, D-24/D-50, conteos | Julián | `huespedes/{views,tests}.py`, `templates/registration/*` (6 + login), `DECISIONES.md`, `REQUISITOS.md` | HECHO (31/31; suite 156/156) |
| E4 fix-K | m-P7 PEP 8 en views | Kevin | `reservas/views.py` | HECHO |
| E4 M-P1 | Barrido de referencias `ruta:línea` en MATRIZ, explicaciones, TRAZABILIDAD, BUG-01 e informe E3; m-P3 | Julián (coordina) | ver archivo de barrido | HECHO (~64 referencias corregidas; muestra verificada por el Director) |
| E4 m-R | m-R1 enlace de contraseña quitado (D-50), m-R2 referencia de `Paginator` | Julián | `templates/registration/login.html`, `TRAZABILIDAD.md`, `DECISIONES.md` | HECHO (157/157) |
| E4 informe | Informe de etapa y ESTADO | Julián | `ETAPA_4_qa_auditoria_final.md`, `ESTADO.md` | HECHO |
| E4 QA-2 | Matriz de pruebas e informes con 157 tests | Kevin | `docs/03_testing/*` | HECHO (157 tests; matriz 174 filas, nombres verificados por el Director) |
| E5 docs | README + MANUAL_TECNICO | Julián | `README.md`, `docs/05_manual/MANUAL_TECNICO.md` | HECHO (instalación probada en copia; 157 tests; --insecure verificado por el Director) |
| E5 PPT | `CHECKPOINT.pptx` con capturas reales y guion en notas | Lucio | `docs/06_presentacion/**` | HECHO (16 diapositivas, 16,5 min; revisión visual por COM, 6 diapositivas re-revisadas por el Director) |
| E5 defensa | Guiones, guías por integrante, DEMO con plan B, banco de preguntas, simulacros | Kevin | `docs/07_defensa/*.md` | HECHO (8 archivos, 66 preguntas; mensaje "1 cama" corregido en código por el Director) |
| E5 auditoría | Auditoría de la documentación contra el código | — (auditor independiente) | `docs/04_auditorias/AUDITORIA_documentacion_2026-12-10.md` | HECHO (APROBADO CON CORRECCIONES, 95+5; M-01 y M-02 + 10 m) |
| E5 fix capacidad | Mensaje de capacidad en singular ("1 cama") sin correr líneas | Kevin | `reservas/servicios.py`, `DEMO.md`, `GUIA_KEVIN.md` | HECHO (157/157) |
| E5 m-10 | Tests del mensaje de capacidad (singular y plural) al final del archivo, suite archivada | Kevin | `reservas/tests.py`, `resultados/2026-12-10_E5_suite_final.txt` | HECHO (159/159) |
| E5 fix docs | m-01..m-05: README y manual a 159, sin "repositorio", importaciones, filtros, roles de documentación | Julián | `README.md`, `MANUAL_TECNICO.md` | HECHO |
| E5 fix PPT | 159 tests, propiedades, sin "repositorio", captura de la diapositiva 12 con datos demo | Lucio | `docs/06_presentacion/**` | HECHO (159; propiedades; captura demo revisada por el Director) |
| E5 fix guion | M-01 y M-02: guion, guías y DEMO alineados a la PPT; m-04, m-07..m-09 | Kevin | `docs/07_defensa/**` | HECHO (16 diapositivas coinciden en orden, título y tiempos; 5:30 c/u) |
| E5 fix QA | Matriz de pruebas, informes de QA y MATRIZ a 159 | Kevin | `docs/03_testing/*`, `MATRIZ.md` | HECHO (176 casos, 159 = 159 por clase) |
| E7 zip | Script de entrega y armado del zip limpio (D-50, D-52) | Lucio | `docs/08_informes/armar_entrega.py` | HECHO (325 archivos, 0 prohibidos, 4 migraciones) |
| E7 instalación | README §5-§7 al pie de la letra sobre el zip: venv, requirements, `.env`, migrate, `cargar_demo` ×2, superusuario, check, 159 tests | Kevin | `docs/08_informes/VERIFICACION_FINAL.md`, `resultados/2026-12-10_E7_desde_cero.txt` | HECHO (todos los pasos PASA) |
| E7 recorrido HTTP | Paso 9: rutas públicas, privadas (302), 404 y login real con CSRF sobre el zip | Lucio | `VERIFICACION_FINAL.md` §Paso 9 | HECHO (19/19 respuestas esperadas) |
| E7 matriz e informe | Revisión completa de la MATRIZ (rutas citadas existen; R1.2 APROBADO) e informe final con puntaje | Julián | `MATRIZ.md`, `informes_etapa/ETAPA_7_verificacion_final.md` | HECHO (39/2/1) |
| E7 rediseño | Rediseño visual moderno (D-53) y arreglo de "habitaciónes" en el catálogo | Lucio | `templates/**`, `static/**`, `DISENO_VISUAL.md` | HECHO (159/159; capturas 1280 y 390 revisadas por el Director; tarjetas parejas en el catálogo) |
| E7 ubicación | Sección "Dónde estamos" con mapa embebido de la UTN FRLP, dirección en el pie y sello "La Plata" (D-54) | Lucio | `portada.html`, `_footer.html`, `checkpoint.css` | HECHO (159/159; mapa verificado en 1280 y 390 px) |
| E7 estilo azul noche | Rediseño con foto, buscador superpuesto y tarjetas con foto según la referencia del equipo (D-55); fotos de Unsplash con créditos | Lucio | `templates/**`, `static/**`, `DISENO_VISUAL.md`, `static/img/fotos/CREDITOS.md` | HECHO (159/159; capturas 1280 y 390 revisadas por el Director; mapa verificado) |
| E7 buscador portada | `FiltroCatalogoForm` en el contexto de `portada` y corrimiento de referencias `habitaciones/views.py` en 10 docs | Julián | `habitaciones/views.py:23`, docs | HECHO (159/159) |
| E8 capacidad | `Habitacion.capacidad` aparte de camas, `clean()`/`save()`, R2 con capacidad y migración `0003` con `RunPython` (D-58) | Julián | `habitaciones/models.py`, `habitaciones/migrations/0003_capacidad_foto_icono.py`, `reservas/servicios.py:29` | HECHO (204/204; `makemigrations --check` sin cambios) |
| E8 foto propia | `ImageField` con validador de 3 MB, Pillow, `MEDIA_*` y `static()` en desarrollo (D-57) | Julián | `habitaciones/models.py:96`, `habitaciones/validaciones.py`, `config/settings.py`, `config/urls.py`, `requirements.txt` | HECHO (204/204; `FotoHabitacionTest` con MEDIA temporal) |
| E8 recepción rápida | Alta de huésped con `?next=` seguro (`url_has_allowed_host_and_scheme`) y nueva reserva precargada (D-62) | Julián | `huespedes/views.py`, `reservas/views.py`, `reservas/forms.py` | HECHO (204/204; test de `next` externo) |
| E8 documentación | D-56 a D-63, trazabilidad (+10 filas), README y resultado de la suite | Julián | `DECISIONES.md`, `TRAZABILIDAD.md`, `README.md`, `resultados/2026-12-14_producto_y_ux_suite.txt` | HECHO |
| E8 íconos | `Comodidad.icono` con 18 choices de Bootstrap Icons, chips con ícono en tarjetas, detalle y listados (D-59) | Lucio | `habitaciones/models.py:38`, `habitaciones/forms.py`, `templates/habitaciones/*` | HECHO (204/204) |
| E8 duplicar | Vista `duplicar_habitacion` (reutiliza la foto si no se sube otra) y botón en la gestión y el detalle (D-63) | Lucio | `habitaciones/views.py`, `habitaciones/urls.py`, `listar_habitaciones.html`, `detalle_habitacion.html` | HECHO (204/204; `DuplicarHabitacionTest`) |
| E8 vista del comprador | Portada nueva en `reservas` (buscador de fechas, más reservadas, datos útiles), tarjeta con título y precio por persona, caja de reserva en el detalle, botón coral de reservar, pie fijo al fondo (D-56, D-60) | Lucio | `templates/reservas/portada.html`, `templates/habitaciones/_tarjeta_habitacion.html`, `detalle_habitacion.html`, `static/css/checkpoint.css` | HECHO (capturas 1366 y 390 px revisadas por el Director; contraste del coral 8,2:1) |
| E8 fotos | 14 fotos de Unsplash para las habitaciones de la demo y la recepción, achicadas a 1200 px, con créditos | Lucio | `static/img/fotos/habitaciones/`, `static/img/fotos/recepcion.jpg`, `CREDITOS.md` | HECHO |
| E8 servicios | `reservas_que_se_cruzan`, `habitaciones_disponibles`, `habitaciones_mas_reservadas` y `resumen_de_hoy` (D-60, D-61) | Kevin | `reservas/servicios.py:19-132` | HECHO (204/204) |
| E8 disponibilidad y panel | Vista pública `disponibilidad` y panel "Hoy" del personal, destino del login (D-60, D-61) | Kevin | `reservas/views.py`, `reservas/urls.py`, `templates/reservas/disponibilidad.html`, `templates/reservas/panel.html`, `config/settings.py` (`LOGIN_REDIRECT_URL`) | HECHO (204/204; capturas revisadas) |
| E8 demo | `cargar_demo` con 18 comodidades, 14 habitaciones con foto, 16 huéspedes y 26 reservas (historial validado con las reglas) (D-63) | Kevin | `reservas/management/commands/cargar_demo.py` | HECHO (idempotente: segunda corrida 0 nuevas) |
| E8 tests | +45 tests: capacidad, íconos, foto, duplicar, `next`, disponibilidad, portada, panel, recepción rápida; mensajes de R2 actualizados | Kevin | `habitaciones/tests.py`, `huespedes/tests.py`, `reservas/tests.py` | HECHO (159 → 204, todos OK) |
| E8b contacto | `CONTACTO_EMAIL` y `CONTACTO_WHATSAPP` en settings y `.env.example`, context processor `contacto`, login "Acceso del personal" con aviso al huésped (D-64) | Julián | `config/settings.py`, `config/context_processors.py`, `.env.example`, `templates/registration/login.html` | HECHO (212/212) |
| E8b consulta | Include `_consulta_contacto.html` + `_mensaje_consulta.txt`; menú sin "Ingresar" y con sello "Personal"; pasos "Reservar es simple"; botón verde de WhatsApp (contraste 9:1); menú desplegable hasta xl (D-64) | Lucio | `templates/_navbar.html`, `_footer.html`, `reservas/portada.html`, `reservas/disponibilidad.html`, `habitaciones/detalle_habitacion.html`, `static/css/checkpoint.css` | HECHO (capturas en `docs/03_testing/evidencia/capturas/e8b_consulta/`; sin desborde de 390 a 1920 px, `resultados/2026-12-14_menu_anchos.txt`) |
| E8b tests | `ConsultaContactoTest` (8 tests) y test de disponibilidad actualizado (D-64) | Kevin | `reservas/tests.py` | HECHO (204 → 212, todos OK) |
| E8b QA | Revisión de QA de D-64: +5 tests (título con caracteres especiales, personal en el detalle, habitación inactiva, login desde el pie, sin contacto fijo) y recorrido HTTP como visitante y personal | Kevin | `reservas/tests.py`, `docs/03_testing/resultados/2026-12-14_qa_consulta_contacto.md` | HECHO (212 → 217, sin bugs) |
| E8b correcciones | Correcciones de la auditoría D-64: botón de WhatsApp visible en el celular, comentario de template partido, `or` en `CONTACTO_*`, estado `:active`, test de comentarios (+1), citas y cifras de la documentación | Julián | `templates/_navbar.html`, `config/settings.py`, `static/css/checkpoint.css`, `reservas/tests.py`, `README.md`, `MANUAL_TECNICO.md`, `MATRIZ.md` | HECHO (218/218) |
| V2-F1 configuración | App `oficina` en settings y urls, `DJANGO_DATOS`, horarios, carpeta `privado/`, migraciones e integración | Julián | `config/`, migraciones | HECHO (378/378) |
| V2-F1 huéspedes | Teléfono, alergias, documento y país que se completan al llegar | Julián | `huespedes/` | HECHO (378/378) |
| V2-F1 personal y roles | `Empleado`, grupos Dueño y Recepción, foto privada | Julián | `oficina/` | HECHO (378/378) |
| V2-F1 habitaciones | Tope de 6 plazas, `Temporada`, `FotoHabitacion`, marca de limpieza o mantenimiento | Lucio | `habitaciones/` | HECHO (378/378) |
| V2-F1 identidad | Estilo claro de montaña, menú lateral, portada de Bariloche | Lucio | `templates/`, `static/css/` | HECHO (capturas `evidencia/v2_fase1/`) |
| V2-F1 fotos | 31 fotos optimizadas con créditos | Lucio | `static/img/fotos/` | HECHO |
| V2-F1 demo | `cargar_demo` con 22 habitaciones y 68 plazas | Kevin | `oficina/management/commands/cargar_demo.py` | HECHO (idempotente) |
| V2-F1 panel | El panel "Hoy" deja de mostrar plata | Kevin | `reservas/servicios.py`, `templates/reservas/panel.html` | HECHO (378/378) |
| V2-F1 tests | +160 tests, con dirección de imports (RT-01) | Kevin | `*/tests.py` | HECHO (218 → 378, todos OK) |
| V2-F2 configuración | Datos para transferir, migración con los totales anteriores, integración y Modo Jefe | Julián | `config/`, `reservas/migrations/0002_*` | HECHO (723/723) |
| V2-F2 huésped rápido | Carga con nombre, WhatsApp y alergias dentro de la reserva | Julián | `reservas/forms.py`, `reservas/servicios.py` | HECHO (723/723) |
| V2-F2 permisos y fuentes | Comprobantes solo para el personal, trazabilidad y requisitos | Julián | `oficina/permisos.py`, `docs/00_catedra/`, `docs/01_consignas/` | HECHO (723/723) |
| V2-F2 precios por fechas | Temporadas, precio de cada noche y pantalla "Precios" | Lucio | `habitaciones/precios.py`, `habitaciones/views.py` | HECHO (723/723) |
| V2-F2 panel y ficha | "Hoy" con 4 estados, ficha con la plata en grande, listado | Lucio | `templates/reservas/`, `static/css/` | HECHO (capturas `evidencia/v2_fase2/`) |
| V2-F2 nueva reserva | Alta en 3 pasos, sin JavaScript | Lucio | `templates/reservas/nueva_reserva.html` | HECHO (capturas `evidencia/v2_fase2/`) |
| V2-F2 reglas | Plazos, pagos, devoluciones, regalos y estado de las habitaciones | Kevin | `reservas/models.py`, `reservas/servicios.py` | HECHO (723/723) |
| V2-F2 demo | Pagos con comprobante de ejemplo, plazos y regalo | Kevin | `oficina/management/commands/cargar_demo.py` | HECHO (idempotente) |
| V2-F2 tests | +345 tests | Kevin | `*/tests.py` | HECHO (378 → 723, todos OK) |
| V2-F3 Números y sueldos | Ingresos, gastos, sueldos por día trabajado y aumentos | Julián | `oficina/numeros.py`, `oficina/servicios.py` | HECHO (873/873) |
| V2-F3 historial y accesos | Quién cambió cada cosa; alta y corte del acceso de cada empleado | Julián | `oficina/auditoria.py`, `oficina/signals.py`, `oficina/middleware.py` | HECHO (873/873) |
| V2-F3 integración y fuentes | `config/`, migraciones, requisitos y trazabilidad | Julián | `config/`, `docs/00_catedra/`, `docs/01_consignas/` | HECHO (873/873) |
| V2-F3 pantallas del Dueño | Números con la resta y 2 gráficos, empleados, gastos e historial | Lucio | `templates/oficina/`, `static/css/` | HECHO (capturas `evidencia/v2_fase3/`) |
| V2-F3 página del pedido | Pedir una habitación y seguir el estado, sin JavaScript | Lucio | `templates/reservas/pedir.html`, `templates/reservas/estado_pedido.html` | HECHO (capturas `evidencia/v2_fase3/`) |
| V2-F3 pantallas del circuito | Responder pedidos, llegadas y salidas en "Hoy" | Lucio | `templates/reservas/panel.html`, `templates/reservas/responder_pedido.html` | HECHO (capturas `evidencia/v2_fase3/`) |
| V2-F3 circuito | Pedido, aceptación, pago revisado, llegada, salida y cambio de fechas | Kevin | `reservas/models.py`, `reservas/servicios.py` | HECHO (873/873) |
| V2-F3 demo | Gastos, aumento, pedidos y estadías anteriores | Kevin | `oficina/management/commands/cargar_demo.py` | HECHO (idempotente) |
| V2-F3 tests | +150 tests y BUG-02 | Kevin | `*/tests.py`, `docs/03_testing/` | HECHO (723 → 873, todos OK) |
| V2-F4 actividades e historial | Actividades del hostel; historial corto en un solo archivo | Julián | `oficina/` | HECHO (542/542) |
| V2-F4 simplificación | Sacar lo que sobra, migraciones y decisiones D-100 a D-107 | Julián | `*/migrations/`, `docs/02_planificacion/` | HECHO (542/542) |
| V2-F4 requisitos | Requisitos y trazabilidad al día | Julián | `docs/00_catedra/`, `docs/01_consignas/` | HECHO |
| V2-F4 página del visitante | Catálogo, portada, disponibilidad, opiniones y actividades | Lucio | `templates/`, `static/css/` | HECHO (capturas `evidencia/v2_fase4/`) |
| V2-F4 menú y pestañas | Menú corto y pestañas compartidas | Lucio | `templates/_menu_personal.html`, `templates/_solapas.html` | HECHO |
| V2-F4 pantalla de plata | Cobrar, devolver y cambiar la forma de pago en un solo lugar | Lucio | `templates/reservas/plata.html` | HECHO |
| V2-F4 búsqueda | Otras fechas y combinación para grupos | Kevin | `reservas/servicios.py` | HECHO (542/542) |
| V2-F4 opiniones | Opiniones verificadas con enlace firmado | Kevin | `reservas/` | HECHO (542/542) |
| V2-F4 tests | Sacar los tests repetidos y BUG-03 | Kevin | `*/tests.py`, `docs/03_testing/` | HECHO (1053 → 542) |
| V2-F5 README y manual | Reescritos para la versión final | Julián | `README.md`, `docs/05_manual/MANUAL_TECNICO.md` | HECHO |
| V2-F5 diseño y entrega | Diseño visual, capturas y zip solo con lo que va | Lucio | `docs/02_planificacion/DISENO_VISUAL.md`, `docs/08_informes/armar_entrega.py` | HECHO |
| V2-F5 QA final | Plan, informe, matriz de 114 filas e instalación desde cero | Kevin | `docs/03_testing/` | HECHO |
| V2-M huésped conocido | "¿Es la primera vez?" y búsqueda escribiendo | Julián | `huespedes/`, `reservas/forms.py` | HECHO (600/600) |
| V2-M promociones | Modelo, días con poca gente, WhatsApp y mail | Julián | `oficina/` | HECHO (600/600) |
| V2-M guía del código | Explicación completa de cómo funciona | Julián | `docs/05_manual/COMO_FUNCIONA_EL_CODIGO.md` | HECHO |
| V2-M modo oscuro | Pantallas del personal en azul, blanco y gris | Lucio | `static/css/checkpoint.css`, `templates/base.html` | HECHO (capturas `evidencia/v2_mejoras/`) |
| V2-M resultados | Números con formato de estado de resultados | Lucio | `templates/oficina/numeros.html` | HECHO (capturas `evidencia/v2_mejoras/`) |
| V2-M hojas para imprimir | Día, ficha para firmar y lista para anotarse | Lucio | `templates/reservas/`, `templates/oficina/` | HECHO (capturas `evidencia/v2_mejoras/`) |
| V2-M precio y descuento | Un solo precio, dos formas de pago y descuento del Dueño | Kevin | `reservas/`, `habitaciones/precios.py` | HECHO (600/600) |
| V2-M estado de la habitación | Confirmación y aviso de ocupada | Kevin | `reservas/servicios.py` | HECHO (600/600) |
| V2-M tests y demo | +58 tests, actividades y promoción de ejemplo | Kevin | `*/tests.py`, `cargar_demo.py`, `docs/03_testing/` | HECHO (542 → 600) |
| V2-E nombres por WhatsApp | Leer la respuesta pegada y reconocer por documento | Julián | `huespedes/mensajes.py`, `huespedes/models.py` | HECHO (698/698) |
| V2-E caja y Mi página | Modelos, servicios y vistas | Julián | `oficina/` | HECHO (698/698) |
| V2-E guías 03 a 09 | Comparación con la entrega y trazabilidad corregida | Julián | `docs/00_catedra/` | HECHO |
| V2-E pantallas de eventos | Alta en 3 pasos, ficha, plata y lista para imprimir | Lucio | `templates/reservas/` | HECHO (capturas `evidencia/v2_eventos/`) |
| V2-E temáticas | 7 temáticas de la portada y fechas especiales | Lucio | `oficina/tematicas.py`, `templates/reservas/portada.html`, `static/css/checkpoint.css` | HECHO (capturas `evidencia/v2_eventos/`) |
| V2-E pantallas de caja y Mi página | Cierre del día y elección de la temática con foto | Lucio | `templates/oficina/` | HECHO (capturas `evidencia/v2_eventos/`) |
| V2-E manuales | Eventos, nombres, Mi página y caja en los dos manuales y el README | Lucio | `docs/05_manual/`, `README.md` | HECHO |
| V2-E eventos | Opciones por precio, alta, pago repartido y cancelación | Kevin | `reservas/eventos.py`, `reservas/models.py` | HECHO (698/698) |
| V2-E baja automática | Quien no pagó queda de baja y se reactiva si vuelve | Kevin | `reservas/servicios.py` | HECHO (698/698) |
| V2-E tests y demo | +98 tests, evento de ejemplo y matriz | Kevin | `*/tests.py`, `cargar_demo.py`, `docs/03_testing/` | HECHO (600 → 698) |
| E6 simulacro | Simulacro individual (10 preguntas) | Julián | `docs/07_defensa/simulacros/julian.md` | PENDIENTE (en vivo) |
| E6 simulacro | Simulacro individual (10 preguntas) | Lucio | `docs/07_defensa/simulacros/lucio.md` | PENDIENTE (en vivo) |
| E6 simulacro | Simulacro individual (10 preguntas) | Kevin | `docs/07_defensa/simulacros/kevin.md` | PENDIENTE (en vivo) |
| E6 ronda cruzada | Ronda cruzada y tiempos reales en `SIMULACROS.md` §7 | Todos | `docs/07_defensa/SIMULACROS.md` | PENDIENTE (en vivo) |

## Balance por integrante
Recuento de las filas de este archivo al cierre de E8b (2026-12-14). Las auditorías no tienen responsable (auditor independiente). La fila "Todos" (ronda cruzada de E6) no se cuenta.

| Integrante | Tareas | Hechas | Pendientes | Qué defiende |
|---|---|---|---|---|
| Julián | 32 (incluye 1 "coordina") | 31 | 1 (simulacro E6) | Configuración, `huespedes`, login y contraseñas, admin, capacidad y foto (E8), recepción rápida, decisiones, matriz de cumplimiento, informe final |
| Kevin | 29 | 28 | 1 (simulacro E6) | `reservas`, `servicios.py` (con disponibilidad y panel "Hoy"), `cargar_demo`, tests, regresión, BUG-01, QA final, instalación desde cero |
| Lucio | 26 | 25 | 1 (simulacro E6) | `habitaciones`, catálogo, íconos y duplicar (E8), vista del comprador, identidad visual, templates, responsive, capturas, PPT, demo, zip de entrega |

**Versión 2, Fase 1 (2026-12-16):** 3 tareas por integrante, todas hechas; se suman a la tabla de arriba (Julián 35, Kevin 32, Lucio 29).
**Versión 2, Fase 2 (2026-12-16):** otras 3 por integrante, todas hechas (Julián 38, Kevin 35, Lucio 32).
**Versión 2, Fase 3 (2026-12-16):** otras 3 por integrante, todas hechas (Julián 41, Kevin 38, Lucio 35).
**Versión 2, Fases 4 y 5 (2026-12-17):** otras 4 por integrante, todas hechas (Julián 45, Kevin 42, Lucio 39).
**Versión 2, mejoras (2026-12-17):** otras 3 por integrante, todas hechas (Julián 48, Kevin 45, Lucio 42).
**Versión 2, eventos, Mi página y caja (2026-12-17):** 3 de Julián, 3 de Kevin y 4 de Lucio, todas hechas (Julián 51, Kevin 48, Lucio 46).

Julián suma más filas por las tareas de integración del Director: T0, los cierres, los informes y las decisiones quedan a su nombre como dueño de la configuración. Para equilibrar, Lucio tomó en E5 la presentación y la demo con plan B, y en E7 el zip de entrega, el recorrido HTTP, el rediseño visual y el mapa. Así la diferencia bajó de 21/16/13 (cierre de E4) a 26/23/21 (con los rediseños y el mapa). Con E8 y E8b quedó en 32/29/26: Julián suma las correcciones de las auditorías y Kevin la QA. La exposición queda pareja: 5:30 por integrante (`GUION_COMPLETO.md`).

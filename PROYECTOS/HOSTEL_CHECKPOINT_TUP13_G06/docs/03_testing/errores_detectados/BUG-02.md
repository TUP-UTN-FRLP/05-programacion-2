# BUG-02 — El código de una tarjeta de regalo quedaba en el historial

- **Detectado:** 2026-12-16, QA de la Fase 3 (Kevin). **Severidad:** media. **Estado:** CORREGIDO.
- **Cómo se reproduce:** con sesión de personal, vender una tarjeta de regalo y borrarla.
- **Esperado:** el historial dice qué se borró, sin el código (quien lo lee podría usar la tarjeta).
- **Obtenido:** el detalle guardaba `str(regalo)`, que incluye el código.
- **Causa:** `despues_de_borrar` (`oficina/signals.py`) usaba el texto del objeto y no el resumen seguro del alta.
- **Corrección:** usa `auditoria.resumen_de_alta`, que muestra la forma de pago y el monto.
- **Test:** `oficina.tests.HistorialTest.test_borrar_una_tarjeta_de_regalo_no_deja_su_codigo_en_el_historial`.
- **Evidencia:** falla en `resultados/2026-12-16_fase3_duenio_y_circuito.txt`; pasa en `resultados/2026-12-16_v2_fase3_suite.txt`.

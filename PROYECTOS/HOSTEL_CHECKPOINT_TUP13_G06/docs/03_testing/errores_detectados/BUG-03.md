# BUG-03 — Una actividad guardada se podía mover a un día pasado

- **Detectado:** 2026-12-17, revisión de la Fase 4 (Kevin). **Severidad:** baja. **Estado:** CORREGIDO.
- **Cómo se reproduce:** editar una actividad de un solo día y ponerle una fecha anterior a hoy.
- **Esperado:** el formulario la rechaza, igual que en el alta.
- **Obtenido:** se guardaba y desaparecía de la página sin aviso.
- **Causa:** `Actividad.clean()` controlaba la fecha solo al crear.
- **Corrección:** también la controla al editar. Si la actividad ya era de ese día, se pueden corregir sus otros datos.
- **Tests:** `oficina.tests.ActividadesVistasTest`: `test_al_editar_no_se_puede_mover_una_futura_a_un_dia_pasado` y `test_al_editar_una_pasada_se_pueden_corregir_otros_datos`.

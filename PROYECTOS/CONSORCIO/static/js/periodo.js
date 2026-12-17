/*
 * Navegador de período (includes/navegador_periodo.html): al elegir un mes o un
 * año en los selects (data-autoenviar), se envía su formulario GET solo.
 * Sin JS sigue andando: el template muestra un botón "Ver" dentro de <noscript>.
 */
(function () {
  'use strict';

  document.querySelectorAll('select[data-autoenviar]').forEach(function (select) {
    select.addEventListener('change', function () {
      if (select.form.requestSubmit) {
        select.form.requestSubmit();
      } else {
        select.form.submit();
      }
    });
  });
})();

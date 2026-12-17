/*
 * Gráficos de anillo (includes/grafico_anillo.html) con Chart.js 4.
 *
 * Cada <canvas data-grafico="datos-x"> toma sus datos del <script type="application/json"
 * id="datos-x"> que arma json_script en el servidor (expensas/servicios.py: los
 * montos y porcentajes ya vienen calculados; acá solo se dibuja).
 * La leyenda (categoría, monto y %) está escrita en el HTML: si Chart.js no carga,
 * la información sigue estando.
 */
(function () {
  'use strict';

  if (typeof window.Chart === 'undefined') {
    return;
  }

  var pesos = new Intl.NumberFormat('es-AR', { style: 'currency', currency: 'ARS' });
  var sinAnimacion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  document.querySelectorAll('canvas[data-grafico]').forEach(function (lienzo) {
    var nodo = document.getElementById(lienzo.dataset.grafico);
    if (!nodo) {
      return;
    }
    var datos = JSON.parse(nodo.textContent);

    new window.Chart(lienzo, {
      type: 'doughnut',
      data: {
        labels: datos.etiquetas,
        datasets: [{
          data: datos.montos.map(Number),
          backgroundColor: datos.colores,
          borderColor: '#fff',
          borderWidth: 2,
          hoverOffset: 4
        }]
      },
      options: {
        cutout: '68%',
        responsive: true,
        maintainAspectRatio: false,
        animation: sinAnimacion ? false : { duration: 500 },
        plugins: {
          legend: { display: false },          // la leyenda está en el HTML, al costado
          tooltip: {
            callbacks: {
              label: function (contexto) {
                var porcentaje = datos.porcentajes[contexto.dataIndex].replace('.', ',');
                return ' ' + pesos.format(contexto.parsed) + ' (' + porcentaje + ' %)';
              }
            }
          }
        }
      }
    });
  });
})();

(function () {
  let html = document.documentElement;
  let boton = document.getElementById('toggle-paleta');
  let activa = localStorage.getItem('paleta') === 'daltonismo';

  function aplicar() {
    if (activa) {
      html.setAttribute('data-paleta', 'daltonismo');
    } else {
      html.removeAttribute('data-paleta');
    }
    boton.setAttribute('aria-pressed', String(activa));
  }

  boton.addEventListener('click', function () {
    activa = !activa;
    localStorage.setItem('paleta', activa ? 'daltonismo' : 'original');
    aplicar();
  });

  aplicar();
})();

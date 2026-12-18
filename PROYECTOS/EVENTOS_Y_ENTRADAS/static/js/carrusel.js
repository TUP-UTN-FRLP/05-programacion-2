(function () {
  const raiz = document.querySelector('[data-carrusel]');
  if (!raiz) return;

  const pista = raiz.querySelector('.carrusel__pista');
  const slides = Array.from(pista.children);
  const anterior = raiz.querySelector('[data-anterior]');
  const siguiente = raiz.querySelector('[data-siguiente]');
  const reducirMovimiento = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const INTERVALO_MS = 6000;

  if (slides.length < 2) {
    anterior.hidden = true;
    siguiente.hidden = true;
    return;
  }

  function indiceActual() {
    const centro = pista.scrollLeft + pista.clientWidth / 2;
    let mejor = 0;
    let menorDistancia = Infinity;
    slides.forEach(function (slide, i) {
      const distancia = Math.abs(slide.offsetLeft + slide.offsetWidth / 2 - centro);
      if (distancia < menorDistancia) {
        menorDistancia = distancia;
        mejor = i;
      }
    });
    return mejor;
  }

  function irA(indice) {
    const slide = slides[indice];
    pista.scrollTo({
      left: slide.offsetLeft + slide.offsetWidth / 2 - pista.clientWidth / 2,
      behavior: reducirMovimiento ? 'auto' : 'smooth',
    });
  }

  function mover(delta) {
    const n = slides.length;
    irA((indiceActual() + delta + n) % n);
  }

  function marcarActiva() {
    const activa = indiceActual();
    slides.forEach(function (slide, i) {
      slide.classList.toggle('slide--activa', i === activa);
    });
  }

  let pendiente = false;
  pista.addEventListener('scroll', function () {
    if (pendiente) return;
    pendiente = true;
    requestAnimationFrame(function () {
      marcarActiva();
      pendiente = false;
    });
  });

  anterior.addEventListener('click', function () { mover(-1); });
  siguiente.addEventListener('click', function () { mover(1); });

  pista.addEventListener('keydown', function (ev) {
    if (ev.key === 'ArrowLeft') { ev.preventDefault(); mover(-1); }
    if (ev.key === 'ArrowRight') { ev.preventDefault(); mover(1); }
  });

  // Avance automático: se frena si la persona está usando el carrusel.
  if (!reducirMovimiento) {
    let pausado = false;
    ['mouseenter', 'focusin', 'touchstart'].forEach(function (nombre) {
      raiz.addEventListener(nombre, function () { pausado = true; }, { passive: true });
    });
    ['mouseleave', 'focusout'].forEach(function (nombre) {
      raiz.addEventListener(nombre, function () { pausado = false; });
    });
    setInterval(function () {
      if (!pausado && !document.hidden) mover(1);
    }, INTERVALO_MS);
  }

  raiz.classList.add('carrusel--listo');
  marcarActiva();
})();

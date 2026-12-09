// Tour de cada pantalla, con driver.js (https://driverjs.com).
// Los pasos salen del HTML: cada elemento con data-tour es un paso.
let tour;

function iniciarTour(zona, alTerminar) {
    const pasosTour = [...zona.querySelectorAll('[data-tour]')]
        .filter((elemento) => elemento.checkVisibility())
        .map((elemento) => ({
            element: elemento,
            popover: { description: elemento.dataset.tour },
        }));
    if (!pasosTour.length) {
        return;
    }
    tour = window.driver.js.driver({
        steps: pasosTour,
        showProgress: pasosTour.length > 1,
        progressText: '{{current}} de {{total}}',
        nextBtnText: 'Siguiente',
        prevBtnText: 'Anterior',
        doneBtnText: 'Listo',
        overlayColor: '#0c0e0e',
        stageRadius: 0,
        stagePadding: 6,
        disableActiveInteraction: true,
        animate: !matchMedia('(prefers-reduced-motion: reduce)').matches,
        popoverClass: 'globo-tour',
        onDestroyed: () => {
            tour = null;
            alTerminar?.();
        },
    });
    tour.drive();
}

document.addEventListener('click', (evento) => {
    const boton = evento.target.closest('[data-iniciar-tour]');
    if (boton) {
        iniciarTour(boton.closest('dialog') ?? document.body);
    }
});

// Con el tour abierto, Escape cierra el tour y no la ventana
document.querySelector('#modal').addEventListener('cancel', (evento) => {
    if (tour) {
        evento.preventDefault();
        tour.destroy();
    }
});

// La primera vez que una persona entra, el tour empieza solo
const bienvenida = document.querySelector('[data-tour-inicial]');
if (bienvenida) {
    const clave = `tour-${document.body.dataset.usuario}`;
    try {
        if (!localStorage.getItem(clave)) {
            iniciarTour(document.body, () => localStorage.setItem(clave, 'visto'));
        }
    } catch {
        // Sin almacenamiento, queda disponible con el boton "?"
    }
}

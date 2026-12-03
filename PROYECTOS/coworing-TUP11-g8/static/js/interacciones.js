/* =========================================================================
   NexoWork Hub — Interacciones de interfaz
   - Halo de luz que sigue al cursor en botones y tarjetas (--mx / --my)
   - Onda (ripple) al hacer clic en los botones
   - Inclinación 3D suave en las tarjetas de espacios
   No contiene lógica de negocio: solo efectos visuales.
   ========================================================================= */

(function () {
    'use strict';

    const reducirMovimiento = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    /** Actualiza las variables CSS con la posición del cursor dentro del elemento. */
    function seguirCursor(evento) {
        const elemento = evento.currentTarget;
        const caja = elemento.getBoundingClientRect();
        elemento.style.setProperty('--mx', `${evento.clientX - caja.left}px`);
        elemento.style.setProperty('--my', `${evento.clientY - caja.top}px`);
    }

    /** Crea una onda expansiva en el punto donde se hizo clic. */
    function crearOnda(evento) {
        const boton = evento.currentTarget;
        const caja = boton.getBoundingClientRect();
        const tamanio = Math.max(caja.width, caja.height);
        const onda = document.createElement('span');
        onda.className = 'nx-onda';
        onda.style.width = onda.style.height = `${tamanio}px`;
        onda.style.left = `${evento.clientX - caja.left - tamanio / 2}px`;
        onda.style.top = `${evento.clientY - caja.top - tamanio / 2}px`;
        boton.appendChild(onda);
        onda.addEventListener('animationend', () => onda.remove());
    }

    /** Inclina la tarjeta según la posición del cursor. */
    function inclinarTarjeta(evento) {
        const tarjeta = evento.currentTarget;
        const caja = tarjeta.getBoundingClientRect();
        const x = (evento.clientX - caja.left) / caja.width - 0.5;
        const y = (evento.clientY - caja.top) / caja.height - 0.5;
        tarjeta.style.transform =
            `perspective(900px) rotateX(${(-y * 6).toFixed(2)}deg) rotateY(${(x * 6).toFixed(2)}deg) translateY(-4px)`;
    }

    function restaurarTarjeta(evento) {
        evento.currentTarget.style.transform = '';
    }

    document.addEventListener('DOMContentLoaded', () => {
        document.querySelectorAll('.btn, .btn-acceso-principal').forEach((boton) => {
            boton.addEventListener('pointermove', seguirCursor);
            if (!reducirMovimiento) {
                boton.addEventListener('click', crearOnda);
            }
        });

        document.querySelectorAll('.card-institucional').forEach((tarjeta) => {
            tarjeta.addEventListener('pointermove', seguirCursor);
        });

        if (!reducirMovimiento) {
            document.querySelectorAll('.tarjeta-espacio').forEach((tarjeta) => {
                tarjeta.addEventListener('pointermove', inclinarTarjeta);
                tarjeta.addEventListener('pointerleave', restaurarTarjeta);
            });
        }
    });
})();

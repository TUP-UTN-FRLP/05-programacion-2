/* =========================================================================
   NexoWork Hub — Mostrar u ocultar contraseña
   Cualquier botón con [data-toggle-password] dentro de un .input-group
   alterna el campo de contraseña de su grupo entre oculto y visible.
   Solo afecta la interfaz: no envía ni guarda nada.
   ========================================================================= */

(function () {
    'use strict';

    function alternar(boton) {
        const grupo = boton.closest('.input-group');
        const campo = grupo ? grupo.querySelector('input') : null;
        if (!campo) {
            return;
        }
        const mostrar = campo.getAttribute('type') === 'password';
        campo.setAttribute('type', mostrar ? 'text' : 'password');
        boton.classList.toggle('is-visible', mostrar);
        boton.setAttribute('aria-pressed', mostrar ? 'true' : 'false');
        const etiqueta = mostrar ? 'Ocultar contraseña' : 'Mostrar contraseña';
        boton.setAttribute('aria-label', etiqueta);
        boton.setAttribute('title', etiqueta);
    }

    document.addEventListener('DOMContentLoaded', function () {
        document.querySelectorAll('[data-toggle-password]').forEach(function (boton) {
            boton.addEventListener('click', function () {
                alternar(boton);
            });
        });
    });
})();

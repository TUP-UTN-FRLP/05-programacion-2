// Botón de ojo de los campos de contraseña: alterna entre ocultar y mostrar.
// Uso: <button type="button" data-mostrar-clave="id_del_input"><i class="bi bi-eye"></i></button>
document.addEventListener('click', function (evento) {
    var boton = evento.target.closest('[data-mostrar-clave]');
    if (!boton) {
        return;
    }
    var campo = document.getElementById(boton.dataset.mostrarClave);
    if (!campo) {
        return;
    }
    var seMuestra = campo.type === 'password';
    campo.type = seMuestra ? 'text' : 'password';

    var icono = boton.querySelector('i');
    icono.classList.toggle('bi-eye', !seMuestra);
    icono.classList.toggle('bi-eye-slash', seMuestra);
    boton.setAttribute('aria-pressed', seMuestra ? 'true' : 'false');
    boton.setAttribute('aria-label', seMuestra ? 'Ocultar contraseña' : 'Mostrar contraseña');
});
